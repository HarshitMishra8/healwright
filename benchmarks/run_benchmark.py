"""Healing accuracy benchmark (BUILD_LOG Session 7, DECISIONS D-026).

How it works, for every element step of every scenario:
  1. Run the spec once on the original page, so each step has a selector and a
     fingerprint, exactly as after a real `healwright run --update`.
  2. Run it again and, just before each step, save a copy of the page with the
     step's real element secretly marked (the "truth").
  3. For each redesign level and seed: load the copy, change the page at random
     (ids, test ids, classes, names, wording, wrappers, order, look-alike decoys),
     then ask the heuristic healer which element the step means.
  4. Count: correct pick, WRONG pick, or refused (no confident winner).

The truth mark is a JavaScript property on the element (not an attribute), so the
healer cannot see it. Everything is seeded: the same command gives the same numbers.

Usage:
  python benchmarks/run_benchmark.py                   # 20 seeds, all levels, writes RESULTS.md
  python benchmarks/run_benchmark.py --seeds 3 --no-write
  python benchmarks/run_benchmark.py --llm             # also ask the LLM on refused cases (costs API calls)
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # run from a checkout without installing

from healwright import dom  # noqa: E402
from healwright.healer import HeuristicHealer, LLMHealer  # noqa: E402
from healwright.runner import Runner  # noqa: E402
from healwright.spec import ELEMENT_ACTIONS, TestSpec  # noqa: E402

SHOP = (ROOT / "tests" / "fixtures" / "shop" / "shop.html").as_uri()

# (name, spec file, start URL that replaces the spec's first goto)
SCENARIOS = [
    ("login demo", ROOT / "examples" / "login_test.yaml",
     (ROOT / "examples" / "demo_site" / "v1" / "login.html").as_uri()),
    ("saucedemo checkout", ROOT / "examples" / "saucedemo" / "checkout.yaml", SHOP),
    ("saucedemo locked out", ROOT / "examples" / "saucedemo" / "locked_out.yaml", SHOP),
    ("signup form", ROOT / "benchmarks" / "specs" / "signup.yaml",
     (ROOT / "benchmarks" / "pages" / "signup.html").as_uri()),
]

# How much each redesign level changes. Probabilities are per element.
LEVELS = {
    # A refactor: some ids and classes renamed in a readable way, nothing users see changes.
    "small": dict(id=0.5, id_random=0.0, cls=0.5, name_drop=0.2, name_rename=0.0,
                  tid_rename=0.0, tid_drop=0.0, text=0.0, attr_text=0.0,
                  wrap=0.1, shuffle=0.0, decoys=0),
    # A new front-end: every id renamed, half the test ids too, some wording changes,
    # and one look-alike element added.
    "medium": dict(id=1.0, id_random=0.5, cls=1.0, name_drop=0.5, name_rename=0.5,
                   tid_rename=0.5, tid_drop=0.2, text=0.4, attr_text=0.3,
                   wrap=0.3, shuffle=0.2, decoys=1),
    # A full redesign: ids become random, most names and test ids gone or renamed,
    # most wording changes, three look-alike elements.
    "big": dict(id=1.0, id_random=0.9, cls=1.0, name_drop=0.8, name_rename=1.0,
                tid_rename=0.6, tid_drop=0.4, text=0.8, attr_text=0.6,
                wrap=0.5, shuffle=0.4, decoys=3),
}

# The redesign's new wording. Keys are compared case-insensitively with an element's
# whole text, placeholder or aria-label.
REWORD = {
    "log in": "Sign in", "login": "Sign in", "sign in": "Log in", "log in to acme": "Sign in",
    "username": "Email or username", "password": "Your password",
    "create account": "Sign up", "forgot password?": "Reset your password",
    "add to cart": "Add to basket", "remove": "Delete", "checkout": "Proceed to checkout",
    "continue shopping": "Keep shopping", "continue": "Next", "cancel": "Go back",
    "finish": "Place order", "back home": "Return to store", "open menu": "Menu",
    "first name": "Given name", "last name": "Family name", "zip/postal code": "Postcode",
    "email": "Email address", "you@example.com": "name@company.com",
    "confirm password": "Repeat password", "type it again": "Repeat it",
    "at least 8 characters": "8+ characters", "send me product news": "Subscribe to updates",
    "i agree to the terms of service": "I accept the terms", "pricing": "Plans", "help": "Support",
    "home": "Start",
}

# Marks the step's element in the saved copy (removed again before the healer looks).
_SNAPSHOT_JS = """(el) => {
  el.setAttribute('data-hwb-truth', '1');
  const doc = document.documentElement.cloneNode(true);
  el.removeAttribute('data-hwb-truth');
  doc.querySelectorAll('script').forEach(s => s.remove());
  const base = document.createElement('base');
  base.href = location.href;
  doc.querySelector('head')?.prepend(base);
  return '<!DOCTYPE html>' + doc.outerHTML;
}"""

_MUTATE_JS = r"""([seed, P, reword, keep]) => {
  let s = seed >>> 0;  // mulberry32: small seeded random numbers
  const rnd = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const pick = a => a[Math.floor(rnd() * a.length)];
  const token = () => Math.floor(rnd() * 1679616).toString(36).padStart(4, '0');
  const words = v => v.replace(/([a-z])([A-Z])/g, '$1 $2').split(/[^A-Za-z0-9]+/).filter(Boolean).map(w => w.toLowerCase());
  const readable = v => {  // the kind of rename a developer makes
    const w = words(v); if (!w.length) return 'x-' + token();
    switch (Math.floor(rnd() * 4)) {
      case 0: return pick(['app', 'auth', 'main', 'form', 'page']) + '-' + w.join('-');
      case 1: return w[0] + w.slice(1).map(x => x[0].toUpperCase() + x.slice(1)).join('');
      case 2: return w.join('_') + pick(['_input', '_field', '_el', '_ctl']);
      default: return w.slice().reverse().join('-');
    }
  };
  const rename = v => rnd() < P.id_random ? pick(['el', 'c', 'f', 'x']) + '-' + token() : readable(v);

  const truth = document.querySelector('[data-hwb-truth]');
  truth.removeAttribute('data-hwb-truth');
  window.__hwbTruth = truth;  // a JS property: invisible to the healer
  const kept = el => keep.some(k => (el.textContent || '').includes(k));
  const TIDS = ['data-testid', 'data-test', 'data-cy', 'data-qa'];
  const all = Array.from(document.body.querySelectorAll('*'));

  // Look-alike decoys first, so the renames below change them too.
  const pool = all.filter(e => e.matches('button, a, input:not([type=hidden])') && !kept(e));
  for (let i = 0; i < P.decoys && pool.length; i++) {
    const src = pick(pool), d = src.cloneNode(true);
    if (d.id) d.id = d.id + '-' + pick(['alt', 'secondary', '2', 'copy']);
    if (d.getAttribute('name')) d.setAttribute('name', d.getAttribute('name') + 'Alt');
    for (const a of TIDS) if (d.getAttribute(a)) d.setAttribute(a, d.getAttribute(a) + '-alt');
    if (d.tagName === 'INPUT' && !['submit', 'button', 'checkbox', 'radio'].includes(d.type)) {
      const ph = pick(['Search', 'Promo code', 'Nickname', 'Company']);
      d.setAttribute('placeholder', ph); d.setAttribute('aria-label', ph);
    } else if (d.tagName === 'INPUT' && ['submit', 'button'].includes(d.type)) {
      d.value = pick(['Cancel', 'Help', 'Back', 'More options']);
    } else if (d.tagName !== 'INPUT') {
      d.textContent = pick(['Cancel', 'Help', 'Back', 'More options', 'Learn more']);
      d.removeAttribute('aria-label');
    }
    src.after(d);
    all.push(d);
  }

  for (const el of all) {
    if (el.id && rnd() < P.id) {
      const old = el.id, nu = rename(old);
      el.id = nu;
      document.querySelectorAll('label[for]').forEach(l => { if (l.htmlFor === old) l.htmlFor = nu; });
    }
    if (el.getAttribute('name')) {
      if (rnd() < P.name_drop) el.removeAttribute('name');
      else if (rnd() < P.name_rename) el.setAttribute('name', rename(el.getAttribute('name')));
    }
    for (const a of TIDS) {
      const v = el.getAttribute(a);
      if (!v) continue;
      if (rnd() < P.tid_drop) el.removeAttribute(a);
      else if (rnd() < P.tid_rename) { el.removeAttribute(a); el.setAttribute(pick(TIDS), rename(v)); }
    }
    if (el.getAttribute('class') && rnd() < P.cls)
      el.setAttribute('class', Array.from({length: 1 + Math.floor(rnd() * 2)}, () => pick(['css', 'sc', 'tw', 'mui']) + '-' + token()).join(' '));
    for (const a of ['placeholder', 'aria-label']) {
      const v = el.getAttribute(a);
      if (v && rnd() < P.attr_text) {
        const nu = reword[v.toLowerCase().trim()];
        if (nu) el.setAttribute(a, nu); else if (rnd() < 0.5) el.removeAttribute(a);
      }
    }
    if (rnd() < P.text && !kept(el)) {
      if (el.tagName === 'INPUT' && ['submit', 'button'].includes(el.type)) {
        const nu = reword[(el.value || '').toLowerCase().trim()]; if (nu) el.value = nu;
      } else {  // only the element's own text, never its child elements
        for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim()) {
          const nu = reword[n.textContent.toLowerCase().trim()];
          if (nu) n.textContent = n.textContent.replace(n.textContent.trim(), nu);
        }
      }
    }
  }
  // Wrappers and reordering change every structural path (nth-of-type selectors).
  for (const el of all) if (el.parentElement && !['OPTION', 'TR', 'TD', 'TH', 'LI'].includes(el.tagName) && rnd() < P.wrap * 0.3) {
    const w = document.createElement(pick(['div', 'span', 'section'])); w.className = 'wrap-' + token();
    el.replaceWith(w); w.appendChild(el);
  }
  for (const box of document.body.querySelectorAll('*')) if (box.children.length >= 2 && rnd() < P.shuffle * 0.3) {
    const kids = Array.from(box.children); for (let i = kids.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [kids[i], kids[j]] = [kids[j], kids[i]]; }
    kids.forEach(k => box.appendChild(k));
  }
}"""

_TRUTH_INDEX_JS = """(paths) => paths.findIndex(p => { try { return document.querySelector(p) === window.__hwbTruth; } catch (e) { return false; } })"""
_SEL_IS_TRUTH_JS = """(el) => el === window.__hwbTruth"""


@dataclass
class Case:
    scenario: str
    step_no: int          # 1-based, like the CLI
    action: str
    intent: str
    level: str
    seed: int
    outcome: str          # selector_ok | correct | wrong | refused | truth_hidden
    confidence: float | None = None
    picked: str | None = None
    truth: str | None = None
    llm: str | None = None  # with --llm, on refused cases: correct | wrong | refused | error


@dataclass
class Target:
    scenario: str
    step_no: int
    step: object          # healwright.spec.Step, with selector and fingerprint
    html: str


def learn(name: str, path: Path, start_url: str) -> TestSpec:
    """Step 1 above: one normal first run, which fills in every selector and fingerprint."""
    spec = TestSpec.load(path)
    spec.steps[0].value = start_url
    report = Runner().run(spec)
    if not report.passed:
        raise SystemExit(f"{name}: the first run failed, fix the scenario first: "
                         + str([s.error for s in report.steps if s.error]))
    return spec


def collect_targets(page: Page, name: str, spec: TestSpec) -> list[Target]:
    """Step 2 above: run the learned spec again, saving the page before each element step."""
    runner, out = Runner(), []
    for i, step in enumerate(spec.steps):
        if step.action in ELEMENT_ACTIONS:
            loc = page.locator(step.selector)
            loc.wait_for(state="attached", timeout=5000)
            if step.action == "expect_text":
                page.get_by_text(step.value).first.wait_for(timeout=5000)
            out.append(Target(name, i + 1, step.model_copy(deep=True), loc.evaluate(_SNAPSHOT_JS)))
        res = runner._run_step(page, i, step.model_copy(deep=True), "")
        if res.status == "failed":
            raise SystemExit(f"{name}: step {i + 1} failed while taking snapshots: {res.error}")
    return out


def run_case(page: Page, t: Target, level: str, seed: int, keep: list[str], llm=None) -> Case:
    step = t.step
    case = Case(t.scenario, t.step_no, step.action, step.intent, level, seed, "refused")
    page.set_content(t.html)
    page.evaluate(_MUTATE_JS, [seed, LEVELS[level], REWORD, keep])

    # A selector that still finds the same element needs no healing.
    try:
        loc = page.locator(step.selector)
        if loc.count() == 1 and loc.evaluate(_SEL_IS_TRUTH_JS):
            case.outcome = "selector_ok"
            return case
    except Exception:
        pass

    must = step.value if step.action == "expect_text" else None
    cands = dom.candidates(page, step.action, must_contain=must)
    truth_i = page.evaluate(_TRUTH_INDEX_JS, [c["path"] for c in cands])
    if truth_i < 0:
        case.outcome = "truth_hidden"  # the redesign hid or removed it: not a fair question
        return case
    case.truth = _describe(cands[truth_i])
    res = HeuristicHealer().heal(step, cands)
    if res is not None:
        case.confidence = res.confidence
        case.picked = _describe(res.candidate)
        case.outcome = "correct" if res.candidate["path"] == cands[truth_i]["path"] else "wrong"
    elif llm is not None and llm.budget_left():
        lr = llm.heal(step, cands)
        if lr is None:
            case.llm = "error" if llm.last_error else "refused"
        else:
            case.llm = "correct" if lr.candidate["path"] == cands[truth_i]["path"] else "wrong"
    return case


class PacedLLM(LLMHealer):
    """The real LLM healer, with a pause between calls and a maximum number of calls.

    Free tiers allow only a few requests per minute. Stops the whole run after 3 errors
    in a row (wrong key, no quota): every later case would fail the same way.
    """

    def __init__(self, provider, max_calls: int = 100, delay_s: float = 4.0):
        super().__init__(provider)
        self.max_calls, self.delay_s = max_calls, delay_s
        self.calls = self.errors_in_row = 0
        self._last = 0.0

    def budget_left(self) -> bool:
        return self.calls < self.max_calls

    def heal(self, step, cands):
        wait = self._last + self.delay_s - time.time()
        if wait > 0:
            time.sleep(wait)
        self.calls += 1
        res = super().heal(step, cands)
        self._last = time.time()
        self.errors_in_row = self.errors_in_row + 1 if self.last_error else 0
        if self.errors_in_row >= 3:
            raise SystemExit(f"Stopped: 3 LLM errors in a row. Last one: {self.last_error}")
        return res


def _describe(c: dict) -> str:
    bits = [c["tag"]] + [f'{k}="{c[k]}"' for k in ("testid", "id", "text", "placeholder") if c.get(k)]
    return " ".join(bits)[:90]


def run(seeds: int, levels: list[str], scenarios=SCENARIOS, llm_provider=None,
        progress: bool = True, first_seed: int = 1, llm_max: int = 100,
        llm_delay: float = 4.0) -> list[Case]:
    llm = PacedLLM(llm_provider, llm_max, llm_delay) if llm_provider else None
    cases: list[Case] = []
    learned = [(name, learn(name, path, url)) for name, path, url in scenarios]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, spec in learned:
            page = browser.new_page()
            targets = collect_targets(page, name, spec)
            keep = [t.step.value for t in targets if t.step.action == "expect_text" and t.step.value]
            for level in levels:
                for seed in range(first_seed, first_seed + seeds):
                    for t in targets:
                        cases.append(run_case(page, t, level, seed * 1000 + t.step_no, keep, llm))
            page.close()
            if progress:
                print(f"  {name}: {len(targets)} steps done", file=sys.stderr)
        browser.close()
    return cases


# ---- summary ---------------------------------------------------------------

def tally(cases: list[Case]) -> dict:
    c = Counter(x.outcome for x in cases)
    healed = c["correct"] + c["wrong"] + c["refused"]  # cases where the selector broke
    picked = c["correct"] + c["wrong"]
    llm = Counter(x.llm for x in cases if x.llm)
    return {
        "cases": len(cases), "selector_ok": c["selector_ok"], "truth_hidden": c["truth_hidden"],
        "needed_heal": healed, "correct": c["correct"], "wrong": c["wrong"], "refused": c["refused"],
        "precision": c["correct"] / picked if picked else None,   # when it picks, how often right
        "healed_rate": c["correct"] / healed if healed else None,  # broken selectors fixed correctly
        "wrong_rate": c["wrong"] / healed if healed else None,
        "llm_correct": llm["correct"], "llm_wrong": llm["wrong"], "llm_refused": llm["refused"],
        "llm_error": llm["error"], "llm_asked": sum(llm.values()),
    }


def _pct(x) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def markdown(cases: list[Case], seeds: int, levels: list[str], secs: float, first_seed: int = 1,
             llm_name: str | None = None) -> str:
    cmd = f"--seeds {seeds}" + (f" --first-seed {first_seed}" if first_seed != 1 else "")
    cmd += " --llm" if llm_name else ""
    who = (f"Heuristic first, then {llm_name} on the cases the heuristic refused."
           if llm_name else "Heuristic only: no LLM, no internet.")
    lines = [
        "# Healing benchmark results",
        "",
        f"Made by `python benchmarks/run_benchmark.py {cmd}` on {time.strftime('%Y-%m-%d')} "
        f"(Python {platform.python_version()}, {secs:.0f}s). {who}",
        "How the pages are changed and what the columns mean: see [README.md](README.md).",
        "",
        "## By redesign level",
        "",
        "| Level | Cases | Selector still fine | Needed healing | Healed correctly | **Wrong element** | Refused | Precision |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for lv in levels:
        t = tally([c for c in cases if c.level == lv])
        lines.append(f"| {lv} | {t['cases']} | {t['selector_ok']} | {t['needed_heal']} | "
                     f"{t['correct']} ({_pct(t['healed_rate'])}) | **{t['wrong']} ({_pct(t['wrong_rate'])})** | "
                     f"{t['refused']} | {_pct(t['precision'])} |")
    t = tally(cases)
    lines.append(f"| **all** | {t['cases']} | {t['selector_ok']} | {t['needed_heal']} | "
                 f"{t['correct']} ({_pct(t['healed_rate'])}) | **{t['wrong']} ({_pct(t['wrong_rate'])})** | "
                 f"{t['refused']} | {_pct(t['precision'])} |")
    if t["truth_hidden"]:
        lines += ["", f"{t['truth_hidden']} more cases were left out: the random changes hid the element."]
    if t["llm_asked"]:
        both = t["correct"] + t["llm_correct"]
        lines += ["", "## With the LLM", "",
                  f"The LLM was asked on {t['llm_asked']} of the {t['refused']} refused cases "
                  f"(`--llm-max` caps the calls).", "",
                  "| LLM result | Cases |", "|---|---|",
                  f"| Correct | {t['llm_correct']} |", f"| **Wrong** | **{t['llm_wrong']}** |",
                  f"| Refused (no candidate fits) | {t['llm_refused']} |",
                  f"| Error (rate limit, network) | {t['llm_error']} |", "",
                  f"Heuristic + LLM together: **{both} of {t['needed_heal']}** broken selectors healed "
                  f"correctly, {t['wrong'] + t['llm_wrong']} wrong."]

    lines += ["", "## By scenario (all levels)", "",
              "| Scenario | Steps | Needed healing | Healed correctly | Wrong | Refused |", "|---|---|---|---|---|---|"]
    by_sc = defaultdict(list)
    for c in cases:
        by_sc[c.scenario].append(c)
    for name, cs in by_sc.items():
        t = tally(cs)
        steps = len({c.step_no for c in cs})
        lines.append(f"| {name} | {steps} | {t['needed_heal']} | {t['correct']} ({_pct(t['healed_rate'])}) | "
                     f"{t['wrong']} | {t['refused']} |")

    lines += ["", "## By step (big redesign)", "",
              "| Scenario | Step | Intent | Healed / needed | Wrong |", "|---|---|---|---|---|"]
    by_step = defaultdict(list)
    for c in cases:
        if c.level == "big":
            by_step[(c.scenario, c.step_no, c.intent)].append(c)
    for (sc, no, intent), cs in by_step.items():
        t = tally(cs)
        lines.append(f"| {sc} | {no} | {intent} | {t['correct']} / {t['needed_heal']} | {t['wrong']} |")

    wrong = [c for c in cases if c.outcome == "wrong"]
    lines += ["", f"## Every wrong pick ({len(wrong)})", ""]
    if not wrong:
        lines.append("None.")
    else:
        lines += ["| Level | Seed | Scenario | Step | Confidence | Picked | Should have been |", "|---|---|---|---|---|---|---|"]
        for c in wrong:
            lines.append(f"| {c.level} | {c.seed} | {c.scenario} | {c.step_no}. {c.intent} | {c.confidence} | "
                         f"`{c.picked}` | `{c.truth}` |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=20, help="random redesigns per level and step (default 20)")
    ap.add_argument("--first-seed", type=int, default=1,
                    help="start from another seed, to check a change on redesigns it wasn't tuned on")
    ap.add_argument("--levels", default="small,medium,big")
    ap.add_argument("--out", help="where to write the summary (default RESULTS.md, or RESULTS_LLM.md with --llm)")
    ap.add_argument("--json", help="also write every case as JSON here")
    ap.add_argument("--no-write", action="store_true", help="print the summary, don't write RESULTS.md")
    ap.add_argument("--llm", action="store_true", help="ask the configured LLM on refused cases (costs API calls)")
    ap.add_argument("--llm-max", type=int, default=100, help="at most this many LLM calls (default 100)")
    ap.add_argument("--llm-delay", type=float, default=4.0,
                    help="seconds between LLM calls; free tiers allow ~15 a minute (default 4)")
    a = ap.parse_args(argv)
    levels = [x.strip() for x in a.levels.split(",") if x.strip()]
    for lv in levels:
        if lv not in LEVELS:
            ap.error(f"unknown level {lv!r}: choose from {', '.join(LEVELS)}")
    provider = None
    if a.llm:
        from healwright.llm import default_provider
        provider = default_provider()
        if provider is None:
            ap.error("--llm: no LLM is configured (see README, 'LLM providers')")

    t0 = time.time()
    cases = run(a.seeds, levels, llm_provider=provider, first_seed=a.first_seed,
                llm_max=a.llm_max, llm_delay=a.llm_delay)
    llm_name = f"{provider.name} ({getattr(provider, 'model', '?')})" if provider else None
    md = markdown(cases, a.seeds, levels, time.time() - t0, a.first_seed, llm_name)
    print(md)
    if not a.no_write:
        out = a.out or str(ROOT / "benchmarks" / ("RESULTS_LLM.md" if provider else "RESULTS.md"))
        Path(out).write_text(md)
        print(f"Wrote {out}", file=sys.stderr)
    if a.json:
        Path(a.json).write_text(json.dumps([asdict(c) for c in cases], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
