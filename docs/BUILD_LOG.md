# Build Log

A diary of every work session: what we did, how, what broke, and what's next.
Newest session at the bottom. Decisions are in [DECISIONS.md](DECISIONS.md) and
are referenced here as D-0xx.

## How to pick this project up again

1. Read the **latest session** below, especially "Next steps".
2. Skim [DECISIONS.md](DECISIONS.md) so you don't re-argue settled choices.
3. Set up and check everything still works:
   ```bash
   cd healwright
   python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   playwright install chromium
   pytest -q                 # expect: all tests pass
   ```
4. At the end of every session, add a new "Session N" entry using the same headings.

---

## Session 1: 2026-11-19, from idea to working v0.1

**Goal:** Build version 1 of a self-healing Playwright test tool. It writes tests from
plain English and fixes broken selectors. It's meant as a resume project with a path
to selling later.

### What we built
| File | What it does |
|---|---|
| `healwright/spec.py` | The YAML test format: steps with `action`, `intent`, `value`, plus auto-managed `selector` and `fingerprint` (D-003) |
| `healwright/dom.py` | JavaScript run inside the page: takes an element's *fingerprint*, lists candidate elements, and builds the most stable unique selector (D-005) |
| `healwright/healer.py` | `HeuristicHealer` (scoring) and `LLMHealer` (picks a candidate by index) (D-004, D-008) |
| `healwright/llm.py` | `AnthropicProvider` (stdlib HTTP), `FakeProvider` for tests, JSON extraction (D-006) |
| `healwright/runner.py` | Runs a spec in Chromium: tries the saved selector, heals if broken, records results, refreshes fingerprints (D-007, D-009) |
| `healwright/planner.py` | `plan()`: plain English to spec via LLM. `export_pytest()`: spec to plain Playwright code |
| `healwright/cli.py` | `healwright run / plan / export` |
| `examples/demo_site/v1`, `v2` | Login page, and a "redesigned" version that breaks every selector (D-010) |
| `examples/login_test.yaml` | Example test written only as intents |
| `tests/` | 15 tests: scoring units, real-browser end-to-end, LLM features with a fake provider |

### How it works (the core idea)
1. **First run** (`--update`): steps have no selectors, so the healer *resolves* each one
   from the intent words. It saves the selector plus a fingerprint of the element: its tag,
   id, name, text, label, placeholder and classes.
2. **Normal runs:** use the saved selector, which is as fast as plain Playwright.
3. **After a UI change:** the saved selector fails, so we list every visible candidate,
   score each against the old fingerprint and the intent, and accept only a confident,
   clear winner. If the heuristic is unsure, an LLM picks from the list. The new selector
   is reported and saved only with `--update` on a passing run.

### Steps we took, in order
1. Checked the environment: Python 3.13, Playwright 1.63 with Chromium, pydantic, PyYAML,
   click and pytest were available. No network, so no new packages.
2. Chose Python (D-001), then wrote spec, dom, llm, healer, runner, planner and cli.
3. Built demo v1 and v2 and ran the example.
   - Result: v1 learned 4 selectors, and v2 healed all 4. It worked first time.
4. Found and fixed three bugs (below).
5. Wrote the test suite. Result: 15 passed in about 14s.
6. Wrote the README, this log and the decision log.

### Bugs found and how we fixed them
1. **Slow healing (12.5s on v2).** Each broken selector waited the full 3s timeout.
   Fix: wait for page load, then probe for 1.5s (D-009). Now about 6.6s.
2. **Assertion located by its own text.** The healed selector for the welcome message
   was `section:text-is("Welcome, asha!")`. That's circular, and it breaks if the name
   changes. Fix: never use text selectors for `expect_text`, and add a `role` option.
   Now `section[role="status"]`.
3. **False match (serious).** "the Delete account button" matched "Create account" on a
   first run, so a test that should fail passed. Fix: stricter threshold for intent-only
   matches (D-008), locked in by a regression test.

### Commands to see it work
```bash
V1="file://$PWD/examples/demo_site/v1/"
V2="file://$PWD/examples/demo_site/v2/"
cp examples/login_test.yaml /tmp/t.yaml
healwright run /tmp/t.yaml --base-url "$V1" --update   # learn selectors
healwright run /tmp/t.yaml --base-url "$V2"            # watch it heal
```

### Not done / known gaps
- The **real Anthropic API call has never run.** There was no network or key in the
  session. `plan` and LLM healing are only tested with `FakeProvider`.
- The name is not checked on PyPI or GitHub (D-002).
- No git commits yet.
- Tested only on two small local pages, not on real websites.

### Next steps (in priority order)
1. Put it on GitHub. Push and add a GitHub Actions workflow that runs `pytest`.
2. Test the LLM path for real: set `ANTHROPIC_API_KEY` and try `healwright plan "..." --url ... -o t.yaml`,
   then a heal where the heuristic gives up. Log the results here.
3. Try it on 2 or 3 real public demo sites (e.g. saucedemo.com, the-internet.herokuapp.com).
   Write down where healing fails, because that's the data for tuning.
4. Add an HTML heal report with a before/after table. It's great for the demo video.
5. Add `select` and `hover` actions.
6. Record the 2-minute demo video: v1 passes, the redesign breaks plain Playwright, and Healwright heals.

---

## Session 2: 2026-11-19, getting ready for GitHub

**Goal:** Put the project under version control, with tests running automatically on GitHub.

### What we did
1. Added `.github/workflows/tests.yml`. It installs the package and Chromium and runs
   `pytest` on Python 3.10 and 3.13, on every push to `main` and every pull request (D-013).
2. Checked that all code parses under Python 3.10, the oldest version CI tests.
3. Ran `git init` with `main` as the branch and made the first commit of everything (D-014).
4. Tried to push and got blocked: this workspace has no working GitHub login, and no
   GitHub account is linked to the Claude session. **Nothing has been pushed yet.**

### How to finish the push
**Option A, let Claude do it:**
1. Connect GitHub in claude.ai Settings → Connectors (GitHub).
2. Create an **empty** public repo named `healwright` on github.com, with no README,
   licence or .gitignore, because we already have them.
3. Tell Claude "push it". Claude attaches the repo and pushes `main`.

**Option B, do it yourself** (unzip the project and open a terminal in the folder):
```bash
git remote add origin https://github.com/<your-username>/healwright.git
git push -u origin main
```
Then open the repo's **Actions** tab and check the `tests` run goes green.

### Next steps
1. Finish the push (above), and confirm CI passes on GitHub.
2. Put your name in `LICENSE`, and add the CI badge to the top of the README:
   `![tests](https://github.com/<your-username>/healwright/actions/workflows/tests.yml/badge.svg)`
3. Then continue with Session 1's next steps, from step 2 on (live LLM test).

---

## Session 3: 2026-11-19, live on GitHub and free LLM support

**Goal:** Publish the repo, then test the AI features without paying.

### What we did
1. **Published:** the owner pushed to **github.com/HarshitMishra8/Healwright**, added their
   name to `LICENSE` and the CI badge to the README, and deleted the duplicate copies of
   the logs that had been put at the repo root. `docs/` is the only home for the logs.
   - Lesson: the first `git push` failed with "no upstream branch". That happens once per
     new branch, and `git push --set-upstream origin main` fixes it.
   - Lesson: the badge URL must match the repo name exactly, capital letters included
     (`Healwright`).
2. **Blocked on cost:** Anthropic API credits start at $5, too much for testing.
3. **Fix:** added free LLM options (D-015).
   - `healwright/llm.py`: added `OpenAICompatibleProvider`, `PRESETS` (gemini, ollama), and
     a new `default_provider()` that reads env vars and gives clear error messages.
   - `healwright/cli.py`: shows which provider and model are in use, and turns setup
     mistakes into one-line errors instead of crashes.
   - `tests/test_providers.py`: 7 new tests. One runs a tiny fake HTTP server on
     127.0.0.1 that pretends to be Gemini or Ollama, so the real HTTP code is tested with
     no internet. One runs a full LLM heal over HTTP.
   - README: new "Choosing an LLM" section.
4. Result: **22 tests pass.**

### How we checked Gemini details
We read Google's pricing page and OpenAI-compatibility page on 2026-11-19. The free models
include `gemini-3.8-flash`. The endpoint is
`https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`, with the key
sent as `Authorization: Bearer`.

### Next steps
1. Apply this session's changes to your repo and push (`git am`, see chat). Check CI goes green.
2. **Live test with Gemini (free):**
   ```bash
   export GEMINI_API_KEY="..."       # from aistudio.google.com, never commit it
   healwright plan "Log in as asha with password s3cret, then check the welcome message says Welcome, asha!" --url login.html -o /tmp/ai_test.yaml
   healwright run /tmp/ai_test.yaml --base-url "file://$PWD/examples/demo_site/v1/" --update
   ```
   Then an LLM heal (intent "the primary action" on v2). Record the results here.
3. Optional: try Ollama locally and compare its quality with Gemini.

---

## Session 4: 2026-11-21, cleaning up authorship, first live AI call

**Goal:** Make Harshit the only contributor, then run the AI features for real with free Gemini.

### What happened, in order
1. **Contributors fix (D-016).** GitHub showed Claude as a contributor, because early
   commits used an AI git identity and "Co-Authored-By" lines. We rewrote history with
   `git filter-branch` (author, committer and message), checked with
   `git log --format='%h %an'`, and ran `git push --force`. Then we re-made the free-LLM
   patch under Harshit's name and applied it with `git am -3` and
   `git commit --amend --reset-author`.
2. **API key leaked in a screenshot.** The key was pasted *inside* the `read -s "..."`
   command instead of at its prompt. We deleted the key in AI Studio and created a new one.
   - Lesson: type the command, press Enter, and paste the key **only** when it asks. Never
     screenshot a terminal that shows a key. Clear the screen with `Cmd + K`.
3. **`dquote>` in zsh.** A `!` inside double quotes confuses zsh. Use single quotes:
   `healwright plan '... Welcome, asha!' ...`.
4. **Old code kept running** (`Set ANTHROPIC_API_KEY to use plan`). The tool had been
   installed as a *copy*, so the patch didn't reach it.
5. **`pip install -e .` broke on this Mac** (`ModuleNotFoundError: No module named 'healwright'`).
   macOS put the `hidden` flag on `.venv/.../__editable__...pth`, and Python 3.13+ ignores
   hidden `.pth` files. `chflags nohidden` didn't stick, probably because the project is on an
   iCloud-synced Desktop.
   - **Fix used:** a normal install, `pip install ".[dev]"`. **Re-run it after every code change
     or patch.** Fallback: `python -m healwright.cli ...` from the project folder.
   - Better long-term fix: move the project out of Desktop, e.g. to `~/code/healwright`.
6. **First live Gemini call reached Google, which returned HTTP 503 (busy).** The tool crashed
   with a traceback, so we added retries and readable errors (D-017). Tests: 27 passed.

7. **LIVE AI TEST PASSED ✅** (Gemini free tier, `gemini-3.5-flash-lite`, because 3.8-flash kept returning 503):
   | Test | Result |
   |---|---|
   | `plan`: one English sentence to a test | 5 correct steps (goto, fill username, fill password, click Log in, expect "Welcome, asha!"), intents only with no selectors, as D-003 requires |
   | `run` the AI-written test on v1 | **PASSED in 2.66s**. All 4 elements found by the free heuristic (confidence 1.0, 1.0, 1.0, 0.75). No LLM call needed |
   | LLM heal: "the primary action" on v2 | Heuristic gave up as intended. Gemini picked `button "Log in to Acme"` with **confidence 0.95**. **PASSED in 3.59s** |
   - This proves D-004 in real life: the cheap heuristic handles normal cases, and the LLM is only called for the hard one.

### Next steps
1. Apply the session 4 patch and run `pip install ".[dev]"` again.
2. README: add the tests badge on line 2, and change `<Harshit Mishra>` to `Harshit Mishra` in LICENSE.
3. Next feature: an HTML heal report (before/after), useful for the demo video.
4. Try it on a real public site (e.g. saucedemo.com).

### Housekeeping (2026-11-21)
- Added the tests badge to the README. Removed LICENSE: all rights reserved (D-018).
- Lesson: never `--amend` a pushed commit. It makes your copy and GitHub disagree, and
  `git push` is rejected. Fix used: `git fetch` + `git reset --hard origin/main`, then redo
  the change as a new commit.
- Lesson: patch files from chat must be downloaded first. These edits were applied with a
  pasted script instead.

---

## Session 5: 2026-11-22, visual HTML heal report

**Goal:** A shareable page that *shows* healing (for the README, recruiters and the demo video).

### What we built
| File | Change |
|---|---|
| `healwright/report.py` | **New.** `render_html()` / `write_html()`: one self-contained HTML page (D-020) |
| `healwright/runner.py` | `capture=True` takes screenshots: an outlined cutout of each found/healed element, and a cropped page shot on failure. The report also records base URL, AI provider and start time |
| `healwright/cli.py` | New `--html report.html` option. The "re-run with --update" tip now only shows on passing runs |
| `tests/test_report.py` | **New.** 6 tests: healed report, failed report, HTML escaping, no screenshots without capture, no images in JSON, CLI flag |
| `docs/report-example.png` | Screenshot of a real v1→v2 report, shown in the README |

### How we checked the design
We opened the generated reports in a real browser and looked at them (desktop and phone width),
then fixed what looked wrong:
1. A wide element (the full-width welcome banner) became a thin unreadable strip. Fix: the
   cutout is at least 360×180 and at most 600 wide, anchored left for wide elements.
2. The failure screenshot was tiny in the side slot. Fix: on failure it's shown full width
   under the error, cropped where the page content ends.
3. The confidence bar was green even at 58%. Fix: amber below 70%.

### Result
**33 tests pass.** Try it:
```bash
cp examples/login_test.yaml /tmp/t.yaml
healwright run /tmp/t.yaml --base-url "file://$PWD/examples/demo_site/v1/" --update
healwright run /tmp/t.yaml --base-url "file://$PWD/examples/demo_site/v2/" --html report.html
open report.html
```

### Next steps
1. Try Healwright on a real public site (e.g. saucedemo.com) and write down where healing
   struggles. That's the data for tuning.
2. Record the 2-minute demo video: v1 passes → redesign → plain Playwright breaks → Healwright
   heals → open the HTML report.

### Moving to the new repo `healwright_` (D-021)
The project now lives in `~/Desktop/healwright_` and on GitHub at `HarshitMishra8/healwright_`.
Things fixed after the move:
- Re-added `.github/workflows/tests.yml` (CI) and `.gitignore` (now also ignores `.DS_Store`).
- Removed `build/`, `healwright.egg-info/` and `.DS_Store` from git (`git rm -r --cached ...`).
- Created a fresh `.venv` in the new folder. Without it, `pip install` went into conda `(base)`.
- README badge now points to `healwright_`.
- Lesson: when a new zip arrives, unzip it **into the existing project folder**
  (`unzip -o file.zip -d .`). Don't make a new folder, or hidden files like `.github/` and
  `.gitignore` get lost.

---

## Session 6: 2026-12-03, real website (saucedemo.com), rebuilt from scratch

**Goal:** Run Healwright on a real public site, fix whatever breaks in the engine (not in
the specs), and lock each fix in with an offline test.

### Why "rebuilt"
A Session 6 (saucedemo support) was planned or done in an earlier chat, but its files never
reached this folder or GitHub. At the start of this session: 2 commits, working tree clean,
**33 tests** (not 41), no `examples/saucedemo/`, no `tests/fixtures/shop/`, and DECISIONS
ended at D-021. `~/Downloads/healwright-fix.zip` held only Session 5 files. So Session 6 was
rebuilt, this time with internet, against the live site. Decision numbers continue from
D-021, so D-022 to D-025 below are new and don't match anything from the lost session.
- Lesson: after every session, check the files are really in the project folder
  (`git status` shows them) before closing the chat.

### What we built
| File | Change |
|---|---|
| `healwright/dom.py` | Reads `data-testid`, `data-test`, `data-cy`, `data-qa` as test ids (D-022). Fingerprint has a timeout |
| `healwright/runner.py` | Fingerprint before click/fill; settle after clicks; re-look for late elements on first runs (D-023). New `Runner.inspect()` |
| `healwright/healer.py` | `rank()` and `threshold_for()` split out; first-run `expect_text` uses the normal bar (D-024); rare intent words weigh more, ids compared word by word (D-025) |
| `healwright/cli.py` | New `healwright inspect SPEC --step N [--top K]` |
| `examples/saucedemo/` | **New.** `checkout.yaml` (16 steps), `locked_out.yaml`, `break_selectors.py`, `README.md` |
| `tests/fixtures/shop/shop.html` | **New.** Offline saucedemo look-alike: same `data-test` names and texts, screens drawn 100ms after a click (like React). `?v=2` = redesign |
| `tests/test_saucedemo.py` | **New.** 11 tests |
| `README.md` | `inspect`, "On a real website" section, test-id list, roadmap ticks |

### How: live-first debugging
1. Read the live markup with a small Playwright script (login, inventory, cart, checkout,
   locked-out error) and wrote `checkout.yaml` with intents only.
2. Ran the **unchanged** engine on the live site, and fixed one failure at a time:

| # | Symptom on saucedemo.com | Root cause | Fix |
|---|---|---|---|
| 1 | Step 4 (Login) failed: `Locator.evaluate: Timeout 30000ms` | Fingerprint read after the click; the button was gone | Fingerprint before acting (D-023) |
| 2 | "the page title" (`Products`) not found | Engine ignored `data-test` | Test-id attributes (D-022) |
| 3 | "the Checkout button" not found right after clicking the cart | React draws the next screen after the click; we looked too early | Settle after clicks + re-look (D-023) |
| 4 | "the confirmation message" scored 0.5 < 0.67 | First-run bar meant for clicks | D-024 |

3. Built `shop.html` to copy each of these behaviours, so the bugs are tested offline. Checked
   that the race test **fails** when the settle fix is switched off: it clicked
   "Continue Shopping" instead of "Continue".
4. Ran the same specs on the look-alike's redesign (`?v=2`). Step 6 (six look-alike "Add to
   basket" buttons, all ids renamed) failed: `healwright inspect` showed 0.50 vs 0.43. Tried
   intent weight 3/4/5/6 with a scratch benchmark over 3 redesigns (no help, 6 broke a first
   run), then added rare-word weighting and word-based id comparison (D-025). The heuristic
   still (correctly) declines that step: margin 0.08 < 0.15. An LLM resolves it.
5. A wrong turn: the first-run re-look waited the full 3s timeout, which made every LLM heal
   3s slower (suite 30s → 54s). Changed it to probe_ms on first runs only.

### Results (live, www.saucedemo.com, 2026-12-03, heuristic only, `--no-llm`)
| Run | Result |
|---|---|
| `checkout.yaml` first run `--update --html` | **PASSED in 3.89s.** 15/15 elements found, all `[data-test=...]`. Confidence 1.0 for 13; "order total" 0.69, "confirmation message" 0.50 |
| Same spec, second run | PASSED in 2.24s, nothing healed |
| After `break_selectors.py` (15 selectors made stale) `--html` | **PASSED in 26.0s. 15/15 healed by the free heuristic**, 13 at 1.0, "order total" 0.87, "confirmation message" 0.80 |
| `locked_out.yaml` first run / second run | PASSED in 1.7s / 1.17s; error found as `[data-test="error"]` (0.69) |

The 26s is mostly D-009: each broken selector gets 1.5s before healing (15 × 1.5s).
HTML report checked in Chromium at desktop and phone width: summary 16 / 1 / 0 / 15 / 0,
outlined cutouts for every step, no layout problems.

**Offline redesign (`shop.html?v=2`, test-ids → `data-qa` with new names, new ids and
classes, "Add to cart" → "Add to basket", "Finish" → "Place order"):** the heuristic healed
**13 of 15** element steps for free (confidence 0.47-0.59). It refused to guess on the other 2
(six look-alike buttons; "Finish" → "Place order" has no shared words), and a stand-in LLM
picked those. Exactly 2 LLM calls.

**Tests: 44 passed** (33 old + 11 new) in ~80s. All code parses as Python 3.10 (no 3.10
interpreter on this Mac; CI checks it for real).

### Bugs / oddities
- One scratch run took 109s instead of ~8s and couldn't be reproduced afterwards (every
  phase timed at normal speed on re-runs). Probably the Mac was busy. Watch for it.
- Live site markup differs from older tutorials: it now has `aria-label`s on inputs and
  `role="button"` on product links. The cart link has no `href` and an aria-label that
  changes ("Cart, 1 items"); the test id is picked first, so that's fine.

### Next steps
1. Commit and push this session (commands in chat); check CI is green on 3.10 and 3.13.
2. Demo video plan → `docs/DEMO_SCRIPT.md`.
3. Resume bullets + GitHub "About" text from these numbers.
4. Roadmap (ask first): `select`/`hover` actions; `--probe-ms` flag (healing 15 steps spends
   ~22s just probing); accuracy benchmark (the scratch harness from step 4 is a start);
   rename repo; PyPI name check.
5. Idea: when two candidates tie on intent words ("Continue" vs "Continue Shopping"),
   prefer the one whose text matches the intent most exactly.

### Later the same day: CI and demo script
- Harshit committed and pushed (`420305e`). **CI green** on Python 3.10 and 3.13 (2m 7s), so
  the code works on 3.10 for real, not just "parses".
- Wrote `docs/DEMO_SCRIPT.md`: 8 shots in 2 minutes, with exact commands and expected output.
  Every command was run in a scratch venv first. Findings:
  - The "plain Playwright breaks" shot uses `healwright export ... --base-url "$V2"` and
    needs `pip install pytest-playwright` (demo only, not a project dependency). It fails after
    Playwright's default **30s** timeout, so the script says to jump-cut that wait.
  - The full test suite still passes with `pytest-playwright` installed (checked).
  - Demo numbers: v1 first run 0.9-4.1s (4 found); v2 heal 7.2s, 4/4 healed by the heuristic
    (confidence 0.58, 0.72, 0.58, 0.55).

## Session 7: 2026-12-03, healing accuracy benchmark

**Goal:** a real, repeatable "how accurate is the healing" number for the README and resume
(roadmap item; Harshit chose it from the list).

### What was built
| File | What |
|---|---|
| `benchmarks/run_benchmark.py` | The benchmark: learn → snapshot → seeded redesign → ask the heuristic → tally (D-026) |
| `benchmarks/README.md` | Method, levels, columns, limits |
| `benchmarks/RESULTS.md` | Generated results (`--seeds 20`) |
| `benchmarks/pages/signup.html`, `benchmarks/specs/signup.yaml` | A third page: look-alike password fields, checkbox with a clickable label, `data-cy` ids |
| `tests/test_benchmark.py` | 5 tests: truth bookkeeping (unchanged page + broken selector → 100% correct), determinism, LLM only on refusals, table maths |

No engine code changed (D-027).

### Results (heuristic only, 20 seeds x 3 levels x 31 steps = 1,860 cases, ~25s)
| Level | Needed healing | Correct | Wrong | Refused |
|---|---|---|---|---|
| small | 32 | 30 (93.8%) | 0 | 2 |
| medium | 380 | 309 (81.3%) | 1 (0.3%) | 70 |
| big | 500 | 273 (54.6%) | 11 (2.2%) | 216 |
| all | 912 | 612 (67.1%) | 12 (1.3%) | 288 |
Precision (right when it picks): **98.1%**.

### What it taught us
- **11 of 12 wrong picks are the same pattern:** a decoy copy of the real button keeps a test id
  close to the old one (`login-button-alt`), while the real button lost its test id and was
  reworded ("Login" → "Sign in"). Test-id similarity (weight 4) outweighs the intent words.
  The 12th: "Add ... Backpack" picked the Onesie button when ids were all random.
- All wrong picks have confidence 0.36-0.45. A bar of 0.46 would remove them but cost 54 correct
  heals; not changed, see D-027.
- Hardest steps on a big redesign: buttons whose only label changes to a synonym
  ("Create account" → "Sign up", "Finish" → "Place order"). The heuristic has no synonyms,
  so it refuses. That's exactly where the LLM fallback helps (D-004).
- Checked by eye: a big-level redesign of the signup page in Chromium looks like a plausible
  new design (new labels, decoy "Back" buttons, moved nav links).

### Bugs / oddities
- Two Playwright sessions can't be open in one thread: learning (Runner.run) now happens
  before the benchmark opens its own browser.
- A module loaded with `importlib` must be put in `sys.modules` before `@dataclass` works on
  Python 3.14 (test file).

### Next steps
1. (Ask first) Penalise a candidate whose text contradicts the intent ("Go back" for "the Login
   button") before trusting a near-match test id. Then re-run the benchmark and compare.
2. (Ask first) `--llm` run of the benchmark with Gemini's free tier, to publish "heuristic + LLM".
3. Remaining roadmap: `--probe-ms` flag, `select`/`hover`, repo rename, PyPI name check.

## Session 8: 2026-12-03, fewer wrong picks (D-028)

**Goal:** fix the benchmark's main wrong-pick pattern (Session 7, next step 1), without
fitting the healer to the benchmark.

### What changed
| File | Change |
|---|---|
| `healwright/healer.py` | `_visible_words`, `HIDDEN_WORD_FACTOR`, `VISIBLE_KEYS`; intent score halves hidden-only matches when the visible text disagrees (D-028) |
| `benchmarks/run_benchmark.py` | `--first-seed`, to test a change on redesigns it was never tuned on |
| `tests/test_heuristic.py` | 3 tests: the decoy case from the benchmark (fails on the old code, checked), "Backpack" still found through the test id, cart badge still matched |
| `README.md`, `benchmarks/README.md`, `benchmarks/RESULTS.md` | New numbers, how to check on fresh seeds |

### How the fix was chosen
Looked inside one wrong case first (`login-button-alt` / "Go back" scored 0.43, the real "Sign in"
0.25: the word "login" matched only the decoy's hidden test id). Then measured variants on the
benchmark, each with a first run of every scenario as a gate:

| Variant | Result |
|---|---|
| Halve hidden matches always | Broke saucedemo first run ("Backpack" is only in the test id) |
| Zero when visible text disagrees | Broke "the cart badge" first run (shows only "1") |
| **Half when visible text disagrees** | **Seeds 1-20: wrong 12 → 3, correct 612 → 624** |
| Same with 0.4 / 0.6 | 3 wrong, 623 / 622 correct (not sensitive) |

**Fresh seeds 101-120 (never looked at):** old 607 correct / 6 wrong, new 605 / **2**.
The honest summary: wrong picks drop by about two thirds, correct heals stay about the same.

### Results (RESULTS.md, seeds 1-20)
| Level | Needed healing | Correct | Wrong | Refused |
|---|---|---|---|---|
| small | 32 | 30 | 0 | 2 |
| medium | 380 | 315 | 0 | 65 |
| big | 500 | 279 | 3 | 218 |
| all | 912 | 624 (68.4%) | 3 (0.3%) | 285 |
Precision **99.5%** (was 98.1%). Tests: **52 passed**.

### Left over
- 2 of the 3 remaining wrong picks: "Add ... Backpack to cart" when the real button lost every
  id and only says "Add to basket". Nothing on the button itself says "backpack"; a person
  would read the product name next to it. Idea: score nearby text (row/card) too.
- 1: "Continue" decoy whose id still contains "continue" while the real one says "Next".

### Next steps
1. (Ask first) Nearby text for look-alike buttons in lists (the Backpack case).
2. (Ask first) `--llm` benchmark run with Gemini's free tier.
3. Remaining roadmap: `--probe-ms`, `select`/`hover`, repo rename, PyPI name check.

## Session 9: 2026-12-03, text around the element (D-029)

**Goal:** Session 8's left-over Backpack case: look-alike "Add to basket" buttons whose only
difference is the product name next to them.

### What changed
| File | Change |
|---|---|
| `healwright/dom.py` | `__hw_context`: text of the largest ancestor box with no other candidate in it; every candidate gets `context` |
| `healwright/healer.py` | `CONTEXT_FACTOR = 0.5`, `_context_words`; context counts in intent score and rare-word weights |
| `tests/test_heuristic.py` | 2 tests: card text puts the right button first (fails without context, checked); own text beats nearby text |
| `tests/test_saucedemo.py` | 1 test in a real browser: product card text is picked up; signup form fields don't get each other's labels |
| `README.md`, `benchmarks/RESULTS.md` | New numbers |

### Measured (benchmark, both seed sets, first runs as a gate)
| CONTEXT_FACTOR | Seeds 1-20 correct / wrong | Seeds 101-120 correct / wrong |
|---|---|---|
| 0 (= Session 8) | 624 / 3 | 605 / 2 |
| **0.5 (chosen)** | **624 / 2** | **605 / 1** |
| 1.0 | 624 / 1 | 605 / 1 |

### What it taught us
- It works as a **safety** feature, not a healing one: no new correct heals. Looking inside the
  Backpack case, the right button rose from 3rd to near the top, but the Onesie button's ids
  (`addToCartSauceLabsOnesie`) still share 4 words with the old id, and the fingerprint
  (about 16 points) outweighs the intent (3 points). With six identical-looking buttons,
  refusing and asking the LLM is right; the LLM now sees the product name too.
- A unit test first expected a confident heal and failed: margin 0.05 < 0.15. Rewrote it
  to test what is true: the right button ranks first and is never passed over.
- Live saucedemo.com: first run 2.42s, 15/15 found; after `break_selectors.py`, 15/15 healed,
  PASSED in 24.9s. Same as before.
- Benchmark time unchanged (21s). Tests: **55 passed**.

### Remaining wrong picks (2 of 912)
- "Continue" decoy whose id still says `main-continue-secondary`, real button says "Next".
- Backpack with seed 18006: Onesie's readable ids (`add_to_cart_sauce_labs_onesie_field`) win.
  Idea for later: an id word that contradicts the intent ("onesie" when the intent says
  "backpack") could count against a candidate. Not done: measure first, and ask.

### Next steps
1. (Ask first) `--llm` benchmark run with Gemini's free tier, to publish "heuristic + LLM".
2. Remaining roadmap: `--probe-ms`, `select`/`hover`, repo rename, PyPI name check.

## Session 10: 2026-12-03, `--probe-ms` flag (D-030)

**Goal:** make healing runs fast when you want (roadmap; Harshit chose it). The saucedemo heal
run spent ~22 of its 25s just waiting 1.5s for each broken selector.

### What changed
| File | Change |
|---|---|
| `healwright/runner.py` | `DEFAULT_PROBE_MS`, `run_file(probe_ms=...)`; probe 0 looks once (no hang); `StepResult.duration_s`; `SLOW_STEP_S` |
| `healwright/cli.py` | `--probe-ms` on `run` and `inspect` (0-60000); "slow: this step took Xs" note |
| `tests/test_runner.py` | 3 tests: probe 0 heals and is faster, working selectors aren't healed; CLI accepts 0, rejects -1; per-step times |
| `README.md`, `examples/saucedemo/README.md`, `docs/DEMO_SCRIPT.md` | Flag documented; demo shot 6 uses `--probe-ms 0` |

### Measured
| Probe | Shop heal (15 broken) | Shop, working selectors | Demo v2 heal (4 broken) |
|---|---|---|---|
| 1500 (default) | 24.9s | 16 ok, 2.3s | 6.8s |
| 500 | 9.9s | 16 ok | 2.8s |
| 250 | 6.1s | 16 ok | 1.8s |
| 100 | 3.8s | 16 ok | 1.2s |
| 0 | 2.3s | 16 ok | 0.8s |
Live saucedemo.com at probe 0, 3 runs: working selectors 16 ok in 2.1s; broken 15/15 healed in 2.1-2.2s.

Demo shot 6 with `--probe-ms 0 --html`: PASSED in 1.01s, same confidences (0.58, 0.72, 0.58, 0.55);
report checked in Chromium.

### Bugs / oddities
- **Playwright `timeout=0` = wait forever.** A first version passed probe 0 straight through;
  a test script proved a missing selector then hangs (killed after 12s). Now 0 uses `is_visible()`.
- **Slow live runs came back:** during one 2-minute window, runs took 53s, 70s and 96s, one of
  them with working selectors and probe 250, so not caused by this change. Then 30 timed runs
  (each slow helper logged) were all 2.0-3.7s. Same as Session 6's 109s run: most likely
  saucedemo.com or the network. Added per-step `duration_s` and the CLI "slow" note so the
  next one shows which step it was.

Tests: **58 passed**.

### Next steps
1. If a slow run shows up again, read the per-step times and see if it's `goto`, a click's
   settle (load event) or the probe.
2. Remaining roadmap (ask first): `select`/`hover`, `--llm` benchmark, repo rename, PyPI name check.


## Session 11: 2026-12-03, select/hover, LLM benchmark, name check

**Goal:** Harshit asked for all remaining options: repo rename, PyPI name check, `select`/`hover`,
LLM benchmark.

### Name check (D-002, D-021): the name is taken
- **PyPI:** `healwright` exists. Version 0.1.0, uploaded 2026-09-04 by awarse-labs:
  "Autonomous self-healing Playwright test automation agent and MCP server." Same name,
  same idea. (`heal-wright`, `healwright-cli`, `healwright-ai`, `intentwright`,
  `selfheal-playwright` are free on PyPI today; PyPI may still refuse names too close to an
  existing one.)
- **GitHub:** `HarshitMishra8/Healwright` (the old repo) doesn't show publicly: private or
  deleted. If it still exists, `healwright_` can't be renamed to `healwright`, because GitHub
  names ignore case. `awarse-labs/healwright` isn't public either.
- So the rename is now a naming decision (keep "Healwright" or pick a new name), which is
  Harshit's. Asked in chat; nothing renamed yet.

### select and hover (D-031)
| File | Change |
|---|---|
| `healwright/spec.py` | `select`, `hover` actions |
| `healwright/dom.py` | `options` (select) and `popup` (aria-haspopup) in fingerprints; candidate lists for both |
| `healwright/healer.py` | `options` scored; +3 for the dropdown with the wanted option; "menu" kind word; new stopwords |
| `healwright/runner.py` | `select_option` / `hover`, then settle; fingerprint before acting |
| `healwright/planner.py` | Prompt and `export` know both |
| `tests/fixtures/settings/` | Page with two dropdowns and a CSS hover menu, `?v=2` redesign; spec |
| `tests/test_select_hover.py` | 6 tests |

Results on the fixture: first run 7/7 found (2.9s); re-run 0 heals; v2 redesign 5/5 healed by
the heuristic, including "Country" → "Region" (0.40, found through its options) and
"Sign out" inside the hover menu.
Bugs found on the way: "the Account menu" failed at first ("menu" is nowhere on the button,
fixed with `aria-haspopup`); `nav li` candidates tied with their own buttons (removed); the
fixture's v2 ids collided (fixed). Benchmark re-run: identical numbers.

### LLM benchmark (D-032)
`--llm-delay`, `--llm-max`, errors counted apart, stop after 3 errors in a row,
`RESULTS_LLM.md`. 3 new tests with a fake LLM; the real CLI path was checked with an Ollama
provider that isn't running: it stopped cleanly after 3 errors. **Not run against a real LLM**:
it needs Harshit's key (commands in `benchmarks/README.md`).

Tests: **67 passed**.

### Next steps
1. Harshit: decide the name (see chat), then rename the repo on GitHub.
2. Harshit: run the LLM benchmark with their Gemini key; commit `RESULTS_LLM.md`; add the
   "heuristic + LLM" number to the README.

## Session 12: 2026-12-03, keep the name (D-033)

Harshit chose option A: keep "Healwright".
| File | Change |
|---|---|
| `pyproject.toml` | Distribution name `healwright-cli`; `Repository` URL (renamed repo) |
| `README.md` | Badge URL → `HarshitMishra8/healwright`; note about the PyPI name |
| `docs/DEMO_SCRIPT.md` | GitHub URL → `HarshitMishra8/healwright` |
| `docs/DECISIONS.md` | D-033; D-002 superseded; D-021 note |

Reinstalled the venv as `healwright-cli` (uninstalled the old `healwright` dist first, so two
dists don't own the same files). Command and imports unchanged.

**Order matters:** rename the repo on GitHub *before* pushing this, or the README badge points
to a repo that doesn't exist yet. Steps are in chat.

## Session 13: 2026-12-03, first real LLM benchmark (D-034)

Harshit asked to finish what was left. No Gemini key in this shell (and keys are never written
here), but Ollama was installed: started `ollama serve`, pulled `llama3.2` (about 2 GB; remove
with `ollama rm llama3.2`), and ran
`HEALWRIGHT_PROVIDER=ollama python benchmarks/run_benchmark.py --llm --llm-delay 0 --llm-max 1000`
(20 seeds, 1,181s).

| | Correct | Wrong | Refused | Errors |
|---|---|---|---|---|
| Heuristic | 624 | 2 | 286 | - |
| llama3.2 on those 286 | 197 | **85** | 2 | 2 |
| Together (of 912) | **821 (90%)** | **87** | | |

By level, the LLM's wrong picks: small 0, medium 11 (51 correct), big 74 (144 correct).
By scenario: login demo 21/21 correct; saucedemo checkout 72 correct / 51 wrong (six look-alike
product buttons, "Finish" → "Place order"); signup form 88 / 24.

**Lesson:** "LLM as a fallback" is only as safe as the model. A 3B local model fixes many
refusals but turns the heuristic's 2 wrong picks into 87. Written into README and D-034; possible
guards listed there, not implemented (ask first).

### Not done, and why
- **Gemini numbers:** need Harshit's key in their own terminal (commands in benchmarks/README.md).
- **Repo rename:** `HarshitMishra8/healwright_` still exists and `healwright` doesn't; the local
  commit `21ba788` is not pushed (`git push` can't reach a repo that doesn't exist yet). Harshit
  needs to rename on GitHub (and first move the old private `Healwright` repo, if it exists).
- **Demo video:** recording and voice are Harshit's; the script (`docs/DEMO_SCRIPT.md`) is ready.

Tests: 67 passed (no code changed this session).

### Later the same day: repo renamed
- There was no old `Healwright` repo. Harshit first created an empty `healwright` repo, then
  deleted it and renamed `healwright_` → `healwright` (so old links redirect and the CI history
  stays). `HarshitMishra8/healwright_` now answers "Moved Permanently".
- Pushed; CI **green** on the renamed repo (Python 3.10 and 3.13). README badge: passing.
- Still to do on GitHub: the About description and topics are empty on the renamed repo.
