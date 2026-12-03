"""Session 11: the select and hover actions (D-031), on tests/fixtures/settings/settings.html."""

import shutil

from healwright.healer import HeuristicHealer
from healwright.planner import PLAN_SYSTEM, export_pytest
from healwright.runner import Runner, run_file
from healwright.spec import Step, TestSpec

from conftest import ROOT
from test_heuristic import cand

SETTINGS = ROOT / "tests" / "fixtures" / "settings"
BASE = SETTINGS.as_uri() + "/"


def learned(tmp_path):
    path = tmp_path / "settings.yaml"
    shutil.copy(SETTINGS / "settings.yaml", path)
    report = run_file(path, base_url=BASE, update=True)
    assert report.passed, [s.error for s in report.steps]
    return path, report


def test_first_run_selects_options_and_opens_hover_menu(tmp_path):
    path, report = learned(tmp_path)
    assert [s.status for s in report.steps[1:]] == ["resolved"] * 7
    steps = TestSpec.load(path).steps
    assert steps[1].selector == 'select[id="country"]' and steps[2].selector == 'select[id="language"]'
    assert "India" in steps[1].fingerprint["options"]
    assert steps[5].selector == 'button[id="account-btn"]' and steps[5].fingerprint["popup"] == "true"


def test_redesign_heals_select_and_hover_steps(tmp_path):
    path, _ = learned(tmp_path)
    spec = TestSpec.load(path)
    spec.steps[0].value = "settings.html?v=2"   # "Country" -> "Region", "Account" -> "My account"
    report = Runner(probe_ms=0).run(spec, base_url=BASE)
    assert report.passed, [s.error for s in report.steps]
    healed = {s.index + 1: s.selector for s in report.steps if s.status == "healed"}
    assert set(healed) == {2, 3, 4, 6, 7}
    assert healed[2] == 'select[id="s-reg"]' and healed[3] == 'select[id="s-lang"]'
    assert all(s.method == "heuristic" for s in report.steps if s.status == "healed")


def test_sign_out_link_is_only_reachable_after_hover(tmp_path):
    path = tmp_path / "no_hover.yaml"
    path.write_text(
        "name: no hover\nsteps:\n- {action: goto, intent: open, value: settings.html}\n"
        "- {action: click, intent: the Sign out link}\n")
    report = Runner(probe_ms=0).run(TestSpec.load(path), base_url=BASE)
    assert not report.passed  # the link is hidden until the menu is hovered


def test_select_prefers_the_dropdown_that_has_the_option():
    step = Step(action="select", intent="the dropdown", value="Hindi")
    country = cand(tag="select", label="Country", options="Choose... | India | Japan | Brazil")
    language = cand(tag="select", label="Language", options="English | Hindi | Japanese")
    res = HeuristicHealer().heal(step, [country, language, cand(text="Save")])
    assert res and res.candidate is language


def test_select_only_considers_dropdowns():
    step = Step(action="select", intent="the country", value="India")
    assert HeuristicHealer().heal(step, [cand(tag="input", label="Country")]) is None


def test_export_and_planner_know_select_and_hover(tmp_path):
    path, _ = learned(tmp_path)
    code = export_pytest(TestSpec.load(path), BASE)
    assert "page.locator('select[id=\"country\"]').select_option('India')" in code
    assert "page.locator('button[id=\"account-btn\"]').hover()" in code
    compile(code, "exported.py", "exec")
    assert "select (value" in PLAN_SYSTEM and "hover" in PLAN_SYSTEM
