# Healwright on a real website: saucedemo.com

[www.saucedemo.com](https://www.saucedemo.com) is a public demo shop made for practising
UI test automation. These examples run Healwright against it, live, over the internet.

| File | What it is |
|---|---|
| `checkout.yaml` | Log in, add the backpack to the cart, check out, check the order total and the "Thank you" message (16 steps) |
| `locked_out.yaml` | Log in as `locked_out_user` and check the error message |
| `break_selectors.py` | Makes every saved selector in a spec stale, so you can watch it heal |

The specs only contain plain-English intents. Healwright finds every element itself.

## 1. First run: learn the selectors
Work on a copy, so the example stays clean:
```bash
cp examples/saucedemo/checkout.yaml /tmp/sd.yaml
healwright run /tmp/sd.yaml --no-llm --update --html /tmp/sd-learn.html
```
Expected: 15 `[FOUND]` lines and `PASSED`. Every selector is a `[data-test="..."]`,
because saucedemo puts a `data-test` attribute on its elements, and Healwright prefers
test ids over everything else (D-005, D-022).

## 2. Break the selectors
We can't redesign saucedemo.com, but we can make the saved selectors out of date,
which is what a redesign does to a test:
```bash
python examples/saucedemo/break_selectors.py /tmp/sd.yaml
```
Every `[data-test="login-button"]` becomes `[data-test="login-button-old"]`, which
matches nothing. The fingerprints stay: they are what Healwright remembers about each element.

## 3. Watch it heal
```bash
healwright run /tmp/sd.yaml --no-llm --html /tmp/sd-heal.html
open /tmp/sd-heal.html
```
Expected: 15 `[HEAL ]` lines, all by the free heuristic, and `PASSED`. Each healed step
waits about 1.5s first (the old selector gets a chance, D-009), so this run takes ~25s.
Add `--probe-ms 0` to heal at once: the same run takes about 2s (D-030).
Plain Playwright would have stopped at step 2 with a timeout.

## 4. A test that checks an error
```bash
cp examples/saucedemo/locked_out.yaml /tmp/locked.yaml
healwright run /tmp/locked.yaml --no-llm --update
```
Expected: `PASSED`, and the last step checks "Sorry, this user has been locked out."

## When a step fails
Ask Healwright what it sees for that step:
```bash
healwright inspect /tmp/sd.yaml --step 6
```
It runs the steps before it (nothing is saved, no LLM is called), then lists the
best-scoring elements, their confidence, and whether the heuristic would pick one.

## A harder redesign, offline
`tests/fixtures/shop/shop.html` is a local copy of saucedemo's markup and behaviour, and
`shop.html?v=2` is a full redesign of it: `data-test` becomes `data-qa` with new names,
ids and classes change, "Add to cart" becomes "Add to basket" and "Finish" becomes
"Place order". There the free heuristic heals 13 of 15 steps. For the other two, six
look-alike "Add to basket" buttons and "Finish" renamed to "Place order", it refuses to
guess, and an LLM (if configured) picks the right one. See `tests/test_saucedemo.py`.
