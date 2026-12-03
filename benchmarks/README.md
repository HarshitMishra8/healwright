# Healing benchmark

How often does Healwright's free heuristic pick the **right** element after a redesign,
how often does it pick a **wrong** one, and how often does it refuse? Latest numbers:
[RESULTS.md](RESULTS.md).

```bash
python benchmarks/run_benchmark.py              # 20 seeds x 3 levels, about 30s, rewrites RESULTS.md
python benchmarks/run_benchmark.py --seeds 3 --no-write
python benchmarks/run_benchmark.py --first-seed 101 --no-write   # fresh redesigns, to check a change
python benchmarks/run_benchmark.py --llm        # also asks your LLM on refused cases (costs API calls)
```
No internet needed. The same command always gives the same numbers (everything is seeded).

## What it does
1. **Learn.** Each scenario's spec runs once on its original page, like a first
   `healwright run --update`: every step gets a selector and a fingerprint.
2. **Snapshot.** The spec runs again. Just before each element step, the page is saved with
   the step's real element marked. That element is the right answer ("truth").
3. **Redesign.** For each level and seed the saved page is loaded and changed at random
   (below). The truth mark becomes a JavaScript property, so the healer can't see it.
4. **Ask.** If the step's old selector still finds the right element, nothing needed
   healing. Otherwise the heuristic healer gets the page's candidates, exactly as in a real
   run, and its answer is scored as correct, **wrong** or refused.

## Scenarios (31 element steps)
| Scenario | Page | Steps |
|---|---|---|
| login demo | `examples/demo_site/v1/login.html` | 4 |
| saucedemo checkout | `tests/fixtures/shop/shop.html` (offline look-alike of saucedemo.com) | 15 |
| saucedemo locked out | same | 4 |
| signup form | `benchmarks/pages/signup.html` (look-alike password fields, data-cy ids) | 8 |

## Redesign levels
| Change | small | medium | big |
|---|---|---|---|
| Ids renamed | 50%, readable (`login-btn` → `auth-login-btn`, `loginBtn`) | all, half random (`f-x8k2`) | all, 90% random |
| Classes replaced | 50% | all | all |
| `name` removed / renamed | 20% / 0 | 50% / half the rest | 80% / all the rest |
| Test ids renamed / removed | no | 50% / 20% | 60% / 40% |
| Wording (text, placeholder, aria-label) | no | ~40% / 30% | ~80% / 60% |
| Wrapper elements, reordering | a little | some | more |
| Look-alike decoys added | 0 | 1 | 3 |

**Wording** uses a fixed list of realistic rewordings: "Log in" → "Sign in",
"Add to cart" → "Add to basket", "Finish" → "Place order", "First name" → "Given name"...
Text that the test itself checks (an `expect_text` value) is never changed, because then the
test should fail.

**Decoys** are copies of a random button, link or input, placed next to it, with a new
label ("Cancel", "Help", "Search"...) and ids or test ids that end in `-alt`, `-copy`,
`-secondary`. A decoy can be a copy of the step's own element. That's the hardest case: the
copy keeps a test id close to the old one while the real element may have lost its own.

## The columns
- **Needed healing**: the old selector no longer found the right element.
- **Healed correctly**: the heuristic picked the right element (out of needed healing).
- **Wrong element**: it picked a different element. This is the number that matters most:
  a wrong pick can click the wrong button. Refusing is safe; the step fails, or the LLM is
  asked (D-004, D-008).
- **Refused**: no candidate was confident and clearly ahead.
- **Precision**: when it picks, how often it is right: correct / (correct + wrong).

## With an LLM
The heuristic refuses about 30% of broken selectors. To measure how many of those the LLM
fallback gets right, give it a key (never written to any file) and run with `--llm`:
```bash
read -s "GEMINI_API_KEY?Key: " && export GEMINI_API_KEY
python benchmarks/run_benchmark.py --seeds 5 --llm          # about 70 calls, ~5 minutes
```
- It writes `RESULTS_LLM.md` (not `RESULTS.md`), with the LLM's correct / **wrong** /
  refused / error counts, and heuristic + LLM together.
- `--llm-delay 4` (default) waits 4s between calls: Gemini's free tier allows about 15 a
  minute. `--llm-max 100` (default) caps the number of calls.
- Errors (rate limit, network) are counted as errors, not as refusals. 3 errors in a row stop
  the run with the error message (wrong key, no quota).

**Measured so far** (2026-12-03, [RESULTS_LLM.md](RESULTS_LLM.md)): Ollama with llama3.2 (3B),
local, 20 seeds, all 286 refused cases: 197 correct, **85 wrong**, 2 refused, 2 errors. Together
with the heuristic: 821 of 912 healed correctly (68% → 90%), but wrong picks go from 2 to 87.
A small model adds coverage and a lot of risk; Gemini or a larger model still to be measured.

## Limits (read before quoting the numbers)
- The redesigns are generated, not real ones, and the pages are small (4-16 steps, up to
  ~40 elements). Real redesigns also move elements across pages, which this doesn't do.
- The pages and the reword list were written by the same person who wrote the healer.
- Only the heuristic is measured by default. `--llm` adds the LLM on refused cases, but costs
  API calls and depends on the model.
- Run it before and after any change to `healer.py` and compare. Then check the change on
  seeds it was never tuned on (`--first-seed 101`). A change that only helps seeds 1-20 is
  fitted to the test, not better (D-027, D-028).
