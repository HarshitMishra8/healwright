# Healwright

![tests](https://github.com/HarshitMishra8/healwright/actions/workflows/tests.yml/badge.svg)

**Self-healing Playwright tests, written in plain English.**

UI tests break every time someone renames a CSS class. Healwright tests describe *what*
you mean ("the Log in button"), not *where* it is (`#login-btn`). When the page changes,
Healwright finds the element again, tells you what it changed, and, if you say so,
saves the fix.

```
[PASS ] 1. goto           open the login page
[HEAL ] 2. fill           the username field
           -> input[id="user-field"]  (heuristic, confidence 0.58)
           was input[id="username"]
[HEAL ] 4. click          the Log in button
           -> button:text-is("Log in to Acme")  (heuristic, confidence 0.58)
           was button[id="login-btn"]
PASSED in 6.6s, 4 step(s) found/healed
```

## Why it's different
- **Heuristics first, AI second.** Most heals are free, offline and deterministic. An
  LLM is asked only when the scoring isn't confident, and it can only *pick* from real
  elements on the page, never invent a selector.
- **Refuses to guess.** If no element is a clear match, the step fails. A test tool that
  passes broken tests is worse than none.
- **You stay in control.** Heals are reported. The test file changes only with `--update`
  on a fully passing run.
- **No lock-in.** `healwright export` turns any test into plain pytest-playwright code.

## Quick start
```bash
pip install -e ".[dev]"
playwright install chromium

cp examples/login_test.yaml my_test.yaml
healwright run my_test.yaml --base-url "file://$PWD/examples/demo_site/v1/" --update  # learn
healwright run my_test.yaml --base-url "file://$PWD/examples/demo_site/v2/"           # heal
```
`v2` is a "redesign" of `v1` in which every id, name, class and button label has changed.

Not on PyPI yet. When it is, the package will be **`healwright-cli`**; the command stays
`healwright`. (The PyPI package called `healwright` is a different, unrelated project.)

## Writing a test
```yaml
name: login shows welcome message
steps:
- {action: goto,        intent: open the login page, value: login.html}
- {action: fill,        intent: the username field,  value: asha}
- {action: fill,        intent: the password field,  value: s3cret}
- {action: click,       intent: the Log in button}
- {action: expect_text, intent: the welcome message, value: "Welcome, asha!"}
```
| Action | `value` | Example |
|---|---|---|
| `goto` | URL or path | `{action: goto, intent: open the shop, value: /}` |
| `click` | - | `{action: click, intent: the Checkout button}` |
| `fill` | text to type | `{action: fill, intent: the email field, value: a@b.com}` |
| `select` | option to choose (its label or value) | `{action: select, intent: the country dropdown, value: India}` |
| `hover` | - | `{action: hover, intent: the Account menu}` (opens hover menus) |
| `expect_text` | text that must appear | `{action: expect_text, intent: the total, value: "$32.39"}` |
| `expect_visible` | - | `{action: expect_visible, intent: the cart badge}` |

`selector` and `fingerprint` are added automatically, so don't write them yourself.

Or generate one from a sentence (needs an LLM; see "Choosing an LLM"):
```bash
healwright plan "Log in as asha with password s3cret and check the welcome message" \
  --url login.html -o login.yaml
```

## Commands
| Command | What it does |
|---|---|
| `healwright run SPEC [--base-url URL] [--update] [--no-llm] [--headed] [--report out.json] [--html report.html] [--probe-ms 1500]` | Run, heal, report |
| `healwright plan "DESCRIPTION" --url URL -o SPEC` | Plain English to test spec |
| `healwright export SPEC -o test_x.py` | Spec to plain Playwright test |
| `healwright inspect SPEC --step N` | Debug one step: the candidates it sees, their scores, and its decision |

## On a real website
`examples/saucedemo/` runs Healwright live against [saucedemo.com](https://www.saucedemo.com),
a public demo shop: a 16-step checkout and a locked-out-user test, written only as intents.
On the first run every element was found by the free heuristic (3.9s). After all 15 saved
selectors were made stale, all 15 healed without an LLM (26s). See
[examples/saucedemo/README.md](examples/saucedemo/README.md).

## Choosing an LLM (optional, and free options exist)
Healwright works with **no LLM at all**, because heuristic healing is free and offline. An LLM
only adds `plan` and a fallback for hard heals. Pick one by setting environment variables:

| Option | Cost | Setup |
|---|---|---|
| **Google Gemini** | Free tier, no card | Get a key at aistudio.google.com, then `export GEMINI_API_KEY=...` |
| **Ollama** (runs on your machine) | Free, offline | Install Ollama, `ollama pull llama3.2`, then `export HEALWRIGHT_PROVIDER=ollama` |
| **Anthropic Claude** | Paid credits | `export ANTHROPIC_API_KEY=...` |
| **Any OpenAI-compatible API** (Groq, OpenRouter, OpenAI ...) | Varies | `HEALWRIGHT_PROVIDER=openai-compatible`, `HEALWRIGHT_BASE_URL`, `HEALWRIGHT_MODEL`, `HEALWRIGHT_API_KEY` |

If no provider is named, Healwright looks for `ANTHROPIC_API_KEY`, then `GEMINI_API_KEY`.
`HEALWRIGHT_MODEL` overrides the model for any provider. Never commit keys.

**Use a capable model for healing.** The LLM only gets the hard cases, the ones the heuristic
refused. On those, a small local model (llama3.2, 3B) picked the right element 197 times and
the **wrong** one 85 times ([benchmark](benchmarks/RESULTS_LLM.md)). If a wrong click is
worse for you than a failed step, use `--no-llm` or a larger model.

## Visual HTML report
Add `--html report.html` to any run to get a single, self-contained page. Open it in any
browser, no internet needed. It shows every step, the old and new selector for each heal,
whether the free heuristic or the AI found it, how confident it was, and a screenshot of the
element it picked:

```bash
healwright run my_test.yaml --base-url "file://$PWD/examples/demo_site/v2/" --html report.html
open report.html        # macOS; on Windows: start report.html
```

![Example Healwright report](docs/report-example.png)

## How it works
1. **Fingerprint:** on each successful step, store the element's tag, id, name, text,
   label, placeholder, test id and classes.
2. **Detect:** on the next run, if the saved selector doesn't appear within 1.5s, start healing
   (`--probe-ms`: lower it for fast or local sites, raise it for slow apps).
   After every click it first waits for the page to stop changing, so single-page apps
   (React, Vue) have drawn the next screen before it looks.
3. **Score:** compare every visible candidate with the fingerprint and the intent words.
   Rare intent words count more ("Backpack" tells six "Add to cart" buttons apart; "add"
   doesn't). A word found only in a hidden id counts half when the element's visible text
   says something else ("Go back" is not "the Login button", whatever its id). Text around
   the element counts too, at half weight: the product name on the card of an "Add to cart"
   button.
   Accept only a confident winner with a clear lead.
4. **Fallback:** if unsure, ask the LLM to choose a candidate by number.
5. **Rewrite:** build the most stable unique selector (test id > `id` > `name` > ... > CSS path).
   Test ids can be `data-testid`, `data-test`, `data-cy` or `data-qa`.

## How accurate is it?
A seeded benchmark takes 4 test flows (31 steps, 3 pages) and redesigns the page at every
step 60 times at random: renamed ids and test ids, new wording, wrappers, look-alike decoys.
Then it checks what the free heuristic picks (no LLM). Out of **912 broken selectors**:

| Redesign | Needed healing | Healed correctly | Wrong element | Refused (fails or asks the LLM) |
|---|---|---|---|---|
| small | 32 | 30 (94%) | 0 | 2 |
| medium | 380 | 315 (83%) | 0 | 65 |
| big | 500 | 279 (56%) | 2 (0.4%) | 219 |

When it does pick, it's right **99.7% of the time** (2 wrong out of 626 picks). On a second
set of redesigns it was never tuned on (seeds 101-120): 1 wrong out of 606 picks. On a big
redesign it refuses often, by design: a refused step can go to the LLM, but a wrong click
can't be undone. With a small local LLM (llama3.2) as the fallback, 821 of 912 heal
correctly, but 87 go to the wrong element: [RESULTS_LLM.md](benchmarks/RESULTS_LLM.md).
Method, limits and every wrong pick:
[benchmarks/](benchmarks/README.md), [RESULTS.md](benchmarks/RESULTS.md).

## Project layout
```
healwright/   spec.py  dom.py  healer.py  llm.py  runner.py  planner.py  report.py  cli.py
examples/     demo_site/v1, demo_site/v2, login_test.yaml, saucedemo/ (live site)
tests/        unit + real-browser end-to-end + LLM (fake provider)
              fixtures/shop/shop.html: offline saucedemo look-alike (+ ?v=2 redesign)
benchmarks/   run_benchmark.py (healing accuracy), RESULTS.md, signup test page
docs/         DECISIONS.md (why), BUILD_LOG.md (what & how, per session)
```

## Roadmap
- [x] GitHub Actions CI
- [x] Live-test the LLM planner and healer
- [x] HTML heal report (before/after)
- [x] Run on a real site (saucedemo.com)
- [x] `select` and `hover` actions
- [ ] iframes, shadow DOM, custom (non-`<select>`) dropdowns
- [x] Healing accuracy benchmark (generated redesigns)
- [ ] Benchmark on real before/after redesigns of public sites
- [ ] TypeScript export
- [ ] Hosted dashboard (paid tier)

## Development
```bash
pytest -q
python benchmarks/run_benchmark.py   # before and after any change to healer.py
```
Read `docs/BUILD_LOG.md` before starting a session, and add to it when you finish.
Log every real choice in `docs/DECISIONS.md`.

## Ownership
© 2026 Harshit Mishra. All rights reserved.
You're welcome to read the code. Please ask before copying, reusing or redistributing it.
