# Demo video script (2 minutes)

**Story:** a test passes → the site is redesigned → a normal Playwright test breaks →
Healwright heals the same test, for free, and shows what it did in a report.
**Audience:** recruiters and engineers watching on LinkedIn, GitHub or a portfolio page.
Speak in English, slowly. Every command and output below was run and checked on 2026-12-03.

---

## Before you record (one time)

```bash
cd ~/Desktop/healwright_
source .venv/bin/activate && hash -r
pip install ".[dev]"
pip install pytest-playwright      # only to run the exported "plain Playwright" test (shot 5)
```
`pytest-playwright` doesn't change any project file. The project's 44 tests still pass with it installed.

**Make a clean demo folder** (outside the project, so the example spec stays clean):
```bash
rm -rf /tmp/hw-demo && mkdir /tmp/hw-demo && cd /tmp/hw-demo
cp ~/Desktop/healwright_/examples/login_test.yaml .
V1="file://$HOME/Desktop/healwright_/examples/demo_site/v1/"
V2="file://$HOME/Desktop/healwright_/examples/demo_site/v2/"
clear
```
Run the whole flow once as a practice run, then do the `rm -rf` block again before the real take
(the first shot needs a spec with no selectors in it).

**Screen setup**
- Terminal: font size 18-20 (`Cmd +`), dark theme, window about 110 columns wide. Hide other tabs.
- Browser: two tabs ready, `examples/demo_site/v1/login.html` and `v2/login.html`, zoom 175% (`Cmd +`).
- Do Not Disturb on. Record with `Cmd + Shift + 5` (whole screen or the window), or OBS.
- `unset GEMINI_API_KEY` and use `--no-llm` everywhere. The demo shows the free heuristic,
  and nothing depends on the internet except the optional last shot.

---

## Shot list

| # | Time | On screen | What happens |
|---|---|---|---|
| 1 | 0:00-0:10 | Title card or README top | Hook |
| 2 | 0:10-0:25 | `login_test.yaml` in the editor | A test written in plain English |
| 3 | 0:25-0:40 | Terminal | First run on v1: Healwright finds every element |
| 4 | 0:40-0:55 | Browser, v1 tab → v2 tab | The "redesign" |
| 5 | 0:55-1:12 | Terminal | Plain Playwright test breaks on v2 |
| 6 | 1:12-1:30 | Terminal | Healwright heals the same test on v2 |
| 7 | 1:30-1:50 | Browser, HTML report | What changed, how sure, where |
| 8 | 1:50-2:00 | saucedemo README / GitHub page | Real site + close |

### Shot 1: hook (0:00-0:10)
**Screen:** the README title on GitHub (`github.com/HarshitMishra8/healwright_`), with the green tests badge.
**Say:** "UI tests break every time someone renames a button or a CSS class. I built
Healwright: Playwright tests written in plain English, that fix themselves."

### Shot 2: the test (0:10-0:25)
**Screen:** open `/tmp/hw-demo/login_test.yaml` in VS Code (`code login_test.yaml`), zoomed in.
```yaml
name: login shows welcome message
steps:
- {action: goto,        intent: open the login page, value: login.html}
- {action: fill,        intent: the username field,  value: asha}
- {action: fill,        intent: the password field,  value: s3cret}
- {action: click,       intent: the Log in button}
- {action: expect_text, intent: the welcome message, value: "Welcome, asha!"}
```
**Say:** "This is the whole test. No selectors, no XPath: just what a person would say."

### Shot 3: first run on v1 (0:25-0:40)
```bash
healwright run login_test.yaml --base-url "$V1" --update --no-llm
```
**Expected** (1-4s, the first run of the day is slower):
```
[FOUND] 2. fill           the username field
           -> input[id="username"]  (heuristic, confidence 1.0)
...
[FOUND] 5. expect_text    the welcome message
           -> div[id="welcome"]  (heuristic, confidence 0.69)

PASSED in 0.93s, 4 step(s) found/healed
```
**Say:** "On the first run Healwright finds each element itself, and saves a selector plus
a fingerprint of the element into the test file."

### Shot 4: the redesign (0:40-0:55)
**Screen:** browser, v1 tab ("Acme Portal", "Log in" button), then switch to the v2 tab
("Welcome back to Acme", "Email or username", "Log in to Acme").
**Say:** "Now the front-end team ships a redesign. New labels, new layout, and every id,
name and class is different."

### Shot 5: plain Playwright breaks (0:55-1:12)
Export the test as normal Playwright code (with the selectors it just learned), pointed at v2:
```bash
healwright export login_test.yaml -o test_plain.py --base-url "$V2"
pytest -q test_plain.py
```
**Expected:** after **30 seconds**, a red failure:
```
E   playwright._impl._errors.TimeoutError: Locator.fill: Timeout 30000ms exceeded.
E     - waiting for locator("input[id=\"username\"]")
1 failed
```
**Editing:** cut the 30s wait down to about 2s (jump cut), or speed it up 10x.
**Say:** "Here's the same test as ordinary Playwright code. On the new design it times out
at the very first field. Someone now has to fix it by hand."

### Shot 6: Healwright heals (1:12-1:30)
```bash
healwright run login_test.yaml --base-url "$V2" --no-llm --probe-ms 0 --html report.html
```
`--probe-ms 0` heals at once instead of giving each old selector 1.5s first (D-030).
**Expected** (about 1s):
```
[HEAL ] 2. fill           the username field
           -> input[id="user-field"]  (heuristic, confidence 0.58)
           was input[id="username"]
[HEAL ] 3. fill           the password field
           -> input[id="pass-field"]  (heuristic, confidence 0.72)
           was input[id="password"]
[HEAL ] 4. click          the Log in button
           -> button:text-is("Log in to Acme")  (heuristic, confidence 0.58)
           was button[id="login-btn"]
[HEAL ] 5. expect_text    the welcome message
           -> section[role="status"]  (heuristic, confidence 0.55)
           was div[id="welcome"]

PASSED in 1.01s, 4 step(s) found/healed
```
**Say:** "Healwright notices each selector is broken and finds the element again from the
fingerprint and the intent. All four steps healed in about a second, free and offline: no AI call needed. If
it isn't sure, it fails instead of guessing, or asks an LLM to pick from the real elements."

### Shot 7: the report (1:30-1:50)
```bash
open report.html
```
**Screen:** scroll slowly from the summary (5 steps, 4 healed, 0 failed) through the cards.
Pause on step 4 (the button with the orange outline).
**Say:** "Every heal is reported: old selector, new selector, how confident it was, and a
screenshot of the element it picked. The test file only changes if I re-run with `--update`."

### Shot 8: real site and close (1:50-2:00)
**Screen:** `examples/saucedemo/README.md` on GitHub, or the live-run report `sd-heal.html`
(make it beforehand with the steps in that README; it needs internet and takes ~30s, so
don't run it on camera).
**Say:** "It also runs on real sites: on saucedemo.com, 15 of 15 broken selectors healed
without AI. Code and decision log are on GitHub. Thanks for watching."

---

## Checklist after recording
- [ ] Total length 1:50-2:10. Cut pauses and the 30s timeout.
- [ ] Text is readable on a phone (zoom in during editing if not).
- [ ] No API key, email or other private tab is visible anywhere in the video.
- [ ] Captions on (LinkedIn autoplays videos with the sound off).
- [ ] Upload, then link it at the top of the README.

## If something looks different
- `LLM healing: on (...)` at the top: you forgot `--no-llm` (or `unset GEMINI_API_KEY`).
- Shot 3 shows `[PASS ]` instead of `[FOUND]`: the spec already has selectors. Copy it again
  from `examples/login_test.yaml`.
- `fixture 'page' not found` in shot 5: `pip install pytest-playwright` (in the venv).
- Times differ by a second or two from run to run. That's normal.
