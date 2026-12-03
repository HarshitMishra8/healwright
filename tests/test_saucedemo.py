"""Session 6: real-site support, tested offline against a saucedemo look-alike.

tests/fixtures/shop/shop.html copies what the live www.saucedemo.com does (data-test
attributes, single-page-app screens drawn a moment after a click). shop.html?v=2 is a
"redesign" of it. The specs are the real examples/saucedemo/*.yaml files, with only the
start URL pointed at the local copy.
"""

import importlib.util
import json
import re

import pytest
from click.testing import CliRunner

from healwright import dom
from healwright.cli import main
from healwright.healer import HeuristicHealer
from healwright.llm import FakeProvider
from healwright.runner import Runner, run_file
from healwright.spec import Step, TestSpec

from conftest import ROOT
from test_heuristic import cand

SHOP = (ROOT / "tests" / "fixtures" / "shop" / "shop.html").as_uri()
EXAMPLES = ROOT / "examples" / "saucedemo"


def shop_spec(tmp_path, name: str, url: str = SHOP):
    """Copy examples/saucedemo/<name> with its start URL pointed at the local shop."""
    spec = TestSpec.load(EXAMPLES / name)
    spec.steps[0].value = url
    out = tmp_path / name
    spec.save(out)
    return out


def point_at(path, url: str) -> None:
    spec = TestSpec.load(path)
    spec.steps[0].value = url
    spec.save(path)


def run_fast(path, provider=None):
    """Like run_file, with a short probe so tests on the redesign stay quick."""
    return Runner(provider=provider, probe_ms=400).run(TestSpec.load(path))


@pytest.fixture
def learned_checkout(tmp_path):
    """checkout.yaml after one passing --update run on the original shop."""
    path = shop_spec(tmp_path, "checkout.yaml")
    report = run_file(path, update=True)
    assert report.passed, [s.error for s in report.steps]
    return path, report


# ---- first run on the "live-like" site ------------------------------------

def test_first_run_finds_every_step_by_data_test(learned_checkout):
    path, report = learned_checkout
    assert [s.status for s in report.steps[1:]] == ["resolved"] * 15
    saved = TestSpec.load(path)
    assert all(s.selector.startswith("[data-test=") for s in saved.steps[1:])
    # the add-to-cart step picked the backpack, not one of the 5 other "Add to cart" buttons
    assert saved.steps[5].selector == '[data-test="add-to-cart-sauce-labs-backpack"]'


def test_click_that_changes_screen_still_saves_fingerprint(learned_checkout):
    # Bug found on the live site: the fingerprint was read AFTER the click, when the
    # Login button was already gone, and the run hung for 30s (D-023).
    path, report = learned_checkout
    login = TestSpec.load(path).steps[3]
    assert login.fingerprint["testid"] == "login-button"
    assert login.fingerprint["testid_attr"] == "data-test"
    assert report.duration_s < 20


def test_waits_for_the_next_screen_before_looking(tmp_path):
    # The cart screen has "Continue Shopping"; the next screen has "Continue". Looking
    # too early (old screen still showing) would click the wrong one (D-023).
    path = tmp_path / "race.yaml"
    path.write_text(
        f"name: race\nsteps:\n- {{action: goto, intent: open, value: '{SHOP}'}}\n"
        "- {action: fill, intent: the username field, value: standard_user}\n"
        "- {action: fill, intent: the password field, value: secret_sauce}\n"
        "- {action: click, intent: the Login button}\n"
        "- {action: click, intent: the shopping cart}\n"
        "- {action: click, intent: the Checkout button}\n"
        "- {action: click, intent: the Continue button}\n"
    )
    report = run_file(path)
    assert report.passed, [s.error for s in report.steps]
    assert report.steps[-1].selector == '[data-test="continue"]'


def test_locked_out_user_sees_error_and_it_heals_after_redesign(tmp_path):
    path = shop_spec(tmp_path, "locked_out.yaml")
    assert run_file(path, update=True).passed
    point_at(path, SHOP + "?v=2")
    report = run_fast(path)
    assert report.passed
    assert [s.status for s in report.steps[1:]] == ["healed"] * 4
    assert report.steps[-1].selector == '[data-qa="login-error"]'  # not found by its own text


# ---- the redesign: heuristic first, LLM only for the hard ones -------------

def test_redesign_heuristic_refuses_to_guess_between_lookalike_buttons(learned_checkout):
    path, _ = learned_checkout
    point_at(path, SHOP + "?v=2")
    report = run_fast(path)
    assert not report.passed
    assert [s.status for s in report.steps[1:5]] == ["healed"] * 4
    assert all(s.method == "heuristic" for s in report.steps[1:5])
    # Six "Add to basket" buttons, ids all renamed: no clear winner, so it fails (D-008).
    assert report.steps[5].status == "failed"


def test_redesign_with_llm_heals_every_step(learned_checkout):
    path, _ = learned_checkout
    point_at(path, SHOP + "?v=2")

    def responder(system, user):  # a stand-in LLM that understands the two hard steps
        intent = re.search(r"Step intent: (.*)", user).group(1).lower()
        want = {"backpack": "add-sauce-labs-backpack", "finish": "Place order"}
        for word, mark in want.items():
            if word in intent:
                for m in re.finditer(r"^(\d+): (.*)$", user, re.M):
                    if mark in m.group(2):
                        return json.dumps({"index": int(m.group(1)), "confidence": 0.9, "reason": word})
        return '{"index": null, "confidence": 0}'

    fake = FakeProvider(responder)
    report = run_fast(path, provider=fake)
    assert report.passed, [s.error for s in report.steps]
    by_llm = [s.index + 1 for s in report.steps if s.method == "llm"]
    assert by_llm == [6, 15]                     # "Add ... Backpack" and Finish -> "Place order"
    assert len(fake.calls) == 2                  # every other step healed for free
    assert sum(s.method == "heuristic" for s in report.steps) == 13


# ---- engine pieces ---------------------------------------------------------

def test_selectors_use_any_known_test_id_attribute():
    for attr in ("data-test", "data-cy", "data-qa"):
        opts = dom.selector_options(cand(testid="buy", testid_attr=attr), "click")
        assert opts[0] == f'[{attr}="buy"]'
    assert dom.selector_options(cand(testid="buy"), "click")[0] == '[data-testid="buy"]'
    # an unexpected attribute name is never turned into a selector
    assert not dom.selector_options(cand(testid="x", testid_attr="onclick"), "click")[0].startswith("[onclick")


def test_expect_text_first_run_trusts_unique_text_but_not_a_tie():
    step = Step(action="expect_text", intent="the confirmation message", value="Thank you")
    one = [cand(tag="h2", text="Thank you for your order!", testid="complete-header")]
    assert HeuristicHealer().heal(step, one)
    two = [cand(tag="h2", text="Thank you!"), cand(tag="p", text="Thank you for shopping")]
    assert HeuristicHealer().heal(step, two) is None  # text in two places: fail, don't guess


def test_rare_intent_word_picks_the_right_lookalike_button():
    items = ["backpack", "bike-light", "onesie", "fleece-jacket", "bolt-t-shirt", "red-t-shirt"]
    cands = [cand(text="Add to cart", testid=f"add-to-cart-sauce-labs-{i}") for i in items]
    res = HeuristicHealer().heal(Step(action="click", intent="Add Sauce Labs Onesie to cart"), cands)
    assert res and res.candidate["testid"] == "add-to-cart-sauce-labs-onesie"


# ---- tools: inspect command and break_selectors.py -------------------------

def test_inspect_shows_scores_and_decision(learned_checkout):
    path, _ = learned_checkout
    out = CliRunner().invoke(main, ["inspect", str(path), "--step", "6", "--top", "3"])
    assert out.exit_code == 0, out.output
    assert "works (matches 1 element(s))" in out.output
    assert '1. 1.00  [data-test="add-to-cart-sauce-labs-backpack"]' in out.output
    assert "Heuristic decision: picks" in out.output
    assert CliRunner().invoke(main, ["inspect", str(path), "--step", "99"]).exit_code != 0


def test_break_selectors_then_heal(learned_checkout):
    path, _ = learned_checkout
    mod_spec = importlib.util.spec_from_file_location("break_selectors", EXAMPLES / "break_selectors.py")
    mod = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(mod)

    before = TestSpec.load(path)
    assert mod.break_file(path) == 15
    after = TestSpec.load(path)
    assert all(s.selector.endswith('-old"]') for s in after.steps[1:])
    assert [s.fingerprint for s in after.steps] == [s.fingerprint for s in before.steps]

    report = run_fast(path)
    assert report.passed
    assert all(s.status == "healed" and s.method == "heuristic" for s in report.steps[1:])


def test_candidates_carry_card_text_but_form_fields_dont_share_labels(tmp_path):
    from playwright.sync_api import sync_playwright
    signup = (ROOT / "benchmarks" / "pages" / "signup.html").as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(SHOP)
        page.fill('[data-test="username"]', "standard_user")
        page.fill('[data-test="password"]', "secret_sauce")
        page.click('[data-test="login-button"]')
        page.wait_for_selector('[data-test="add-to-cart-sauce-labs-backpack"]')
        by_id = {c["testid"]: c for c in dom.candidates(page, "click")}
        assert "Sauce Labs Backpack" in by_id["add-to-cart-sauce-labs-backpack"]["context"]
        assert "Onesie" not in by_id["add-to-cart-sauce-labs-backpack"]["context"]
        page.goto(signup)
        fields = {c["id"]: c for c in dom.candidates(page, "fill")}
        assert "Confirm" not in fields["password"]["context"]  # one form, many fields: no shared text
        browser.close()
