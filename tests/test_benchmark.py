"""Session 7: the healing benchmark (benchmarks/run_benchmark.py) measures what it says."""

import importlib.util
import sys

import pytest

from conftest import ROOT

_spec = importlib.util.spec_from_file_location("run_benchmark", ROOT / "benchmarks" / "run_benchmark.py")
rb = importlib.util.module_from_spec(_spec)
sys.modules["run_benchmark"] = rb  # dataclasses need the module registered
_spec.loader.exec_module(rb)

LOGIN, SIGNUP = rb.SCENARIOS[0], rb.SCENARIOS[3]
NO_CHANGE = {k: 0 for k in rb.LEVELS["small"]}


@pytest.fixture(scope="module")
def targets():
    from playwright.sync_api import sync_playwright
    learned = [(n, rb.learn(n, p, u)) for n, p, u in (LOGIN, SIGNUP)]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        ts = [t for name, spec in learned for t in rb.collect_targets(page, name, spec)]
        yield page, ts
        browser.close()


def test_unchanged_page_with_broken_selector_heals_every_step_correctly(targets, monkeypatch):
    # If this fails, the benchmark's "truth" bookkeeping is wrong, not the healer.
    page, ts = targets
    monkeypatch.setitem(rb.LEVELS, "none", NO_CHANGE)
    for t in ts:
        t = rb.Target(t.scenario, t.step_no, t.step.model_copy(update={"selector": "#hw-gone"}), t.html)
        case = rb.run_case(page, t, "none", 1, [])
        assert case.outcome == "correct", case


def test_unchanged_page_needs_no_healing(targets, monkeypatch):
    page, ts = targets
    monkeypatch.setitem(rb.LEVELS, "none", NO_CHANGE)
    assert {rb.run_case(page, t, "none", 1, []).outcome for t in ts} == {"selector_ok"}


def test_same_seed_same_result(targets):
    page, ts = targets
    a = [rb.run_case(page, t, "big", 7, []) for t in ts]
    b = [rb.run_case(page, t, "big", 7, []) for t in ts]
    assert a == b
    assert any(c.outcome != "selector_ok" for c in a)  # "big" really breaks selectors


def test_llm_is_only_asked_when_the_heuristic_refuses(targets):
    from healwright.llm import FakeProvider
    page, ts = targets
    fake = FakeProvider(lambda system, user: '{"index": 0, "confidence": 0.9, "reason": "first"}')
    llm = rb.PacedLLM(fake, max_calls=10_000, delay_s=0)
    cases = [rb.run_case(page, t, "big", s, [], llm) for s in range(1, 6) for t in ts]
    assert len(fake.calls) == sum(c.outcome == "refused" for c in cases) > 0
    assert all(c.llm for c in cases if c.outcome == "refused")
    assert not any(c.llm for c in cases if c.outcome != "refused")


def test_summary_table():
    cases = [rb.Case("s", 2, "click", "x", "big", 1, o) for o in ("correct", "correct", "wrong", "refused", "selector_ok")]
    t = rb.tally(cases)
    assert (t["needed_heal"], t["correct"], t["wrong"], t["refused"]) == (4, 2, 1, 1)
    assert t["precision"] == pytest.approx(2 / 3)
    md = rb.markdown(cases, 1, ["big"], 1.0)
    assert "| big | 5 | 1 | 4 | 2 (50.0%) | **1 (25.0%)** | 1 | 66.7% |" in md


def test_llm_errors_are_counted_apart_and_capped(targets):
    from healwright.llm import FakeProvider
    page, ts = targets

    def broken(system, user):
        raise RuntimeError("HTTP 429 rate limit")
    llm = rb.PacedLLM(FakeProvider(broken), max_calls=2, delay_s=0)
    cases = [rb.run_case(page, t, "big", s, [], llm) for s in range(1, 4) for t in ts]
    asked = [c for c in cases if c.llm]
    assert [c.llm for c in asked] == ["error", "error"]          # not "refused"
    assert llm.calls == 2                                        # --llm-max
    t = rb.tally(cases)
    assert (t["llm_asked"], t["llm_error"]) == (2, 2)


def test_three_llm_errors_in_a_row_stop_the_run(targets):
    from healwright.llm import FakeProvider
    page, ts = targets

    def broken(system, user):
        raise RuntimeError("HTTP 401 key rejected")
    llm = rb.PacedLLM(FakeProvider(broken), max_calls=100, delay_s=0)
    with pytest.raises(SystemExit, match="3 LLM errors in a row"):
        for s in range(1, 20):
            for t in ts:
                rb.run_case(page, t, "big", s, [], llm)


def test_llm_section_in_summary():
    cases = [rb.Case("s", 2, "click", "x", "big", 1, "refused", llm=r) for r in ("correct", "correct", "wrong", "error")]
    cases.append(rb.Case("s", 2, "click", "x", "big", 1, "correct"))
    md = rb.markdown(cases, 1, ["big"], 1.0, llm_name="gemini (test)")
    assert "then gemini (test) on the cases the heuristic refused" in md
    assert "| **Wrong** | **1** |" in md and "| Error (rate limit, network) | 1 |" in md
    assert "**3 of 5** broken selectors healed correctly, 1 wrong" in md
