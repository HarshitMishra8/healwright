# Healing benchmark results

Made by `python benchmarks/run_benchmark.py --seeds 20` on 2026-12-03 (Python 3.14.7, 20s). Heuristic only: no LLM, no internet.
How the pages are changed and what the columns mean: see [README.md](README.md).

## By redesign level

| Level | Cases | Selector still fine | Needed healing | Healed correctly | **Wrong element** | Refused | Precision |
|---|---|---|---|---|---|---|---|
| small | 620 | 588 | 32 | 30 (93.8%) | **0 (0.0%)** | 2 | 100.0% |
| medium | 620 | 240 | 380 | 315 (82.9%) | **0 (0.0%)** | 65 | 100.0% |
| big | 620 | 120 | 500 | 279 (55.8%) | **3 (0.6%)** | 218 | 98.9% |
| **all** | 1860 | 948 | 912 | 624 (68.4%) | **3 (0.3%)** | 285 | 99.5% |

## By scenario (all levels)

| Scenario | Steps | Needed healing | Healed correctly | Wrong | Refused |
|---|---|---|---|---|---|
| login demo | 4 | 166 | 145 (87.3%) | 0 | 21 |
| saucedemo checkout | 15 | 395 | 268 (67.8%) | 3 | 124 |
| saucedemo locked out | 4 | 107 | 80 (74.8%) | 0 | 27 |
| signup form | 8 | 244 | 131 (53.7%) | 0 | 113 |

## By step (big redesign)

| Scenario | Step | Intent | Healed / needed | Wrong |
|---|---|---|---|---|
| login demo | 2 | the username field | 19 / 19 | 0 |
| login demo | 3 | the password field | 19 / 20 | 0 |
| login demo | 4 | the Log in button | 5 / 20 | 0 |
| login demo | 5 | the welcome message | 19 / 19 | 0 |
| saucedemo checkout | 2 | the username field | 12 / 15 | 0 |
| saucedemo checkout | 3 | the password field | 5 / 15 | 0 |
| saucedemo checkout | 4 | the Login button | 6 / 17 | 0 |
| saucedemo checkout | 5 | the page title | 16 / 16 | 0 |
| saucedemo checkout | 6 | Add Sauce Labs Backpack to cart | 0 / 13 | 2 |
| saucedemo checkout | 7 | the cart badge | 16 / 16 | 0 |
| saucedemo checkout | 8 | the shopping cart | 13 / 19 | 0 |
| saucedemo checkout | 9 | the Checkout button | 11 / 17 | 0 |
| saucedemo checkout | 10 | the first name field | 1 / 15 | 0 |
| saucedemo checkout | 11 | the last name field | 4 / 11 | 0 |
| saucedemo checkout | 12 | the zip code field | 10 / 18 | 0 |
| saucedemo checkout | 13 | the Continue button | 4 / 15 | 1 |
| saucedemo checkout | 14 | the order total | 13 / 13 | 0 |
| saucedemo checkout | 15 | the Finish button | 3 / 11 | 0 |
| saucedemo checkout | 16 | the confirmation message | 11 / 11 | 0 |
| saucedemo locked out | 2 | the username field | 12 / 15 | 0 |
| saucedemo locked out | 3 | the password field | 5 / 15 | 0 |
| saucedemo locked out | 4 | the Login button | 6 / 17 | 0 |
| saucedemo locked out | 5 | the error message | 15 / 15 | 0 |
| signup form | 2 | the first name field | 0 / 14 | 0 |
| signup form | 3 | the last name field | 5 / 14 | 0 |
| signup form | 4 | the email field | 13 / 17 | 0 |
| signup form | 5 | the password field | 2 / 20 | 0 |
| signup form | 6 | the confirm password field | 5 / 20 | 0 |
| signup form | 7 | the terms checkbox | 5 / 16 | 0 |
| signup form | 8 | the Create account button | 4 / 17 | 0 |
| signup form | 9 | the success message | 20 / 20 | 0 |

## Every wrong pick (3)

| Level | Seed | Scenario | Step | Confidence | Picked | Should have been |
|---|---|---|---|---|---|---|
| big | 5006 | saucedemo checkout | 6. Add Sauce Labs Backpack to cart | 0.37 | `button testid="add-to-cart-sauce-labs-bolt-t-shirt" id="el-f7ss" text="Add to basket"` | `button id="c-37qt" text="Add to basket"` |
| big | 5013 | saucedemo checkout | 13. the Continue button | 0.37 | `input testid="continue-alt" id="main-continue-secondary" text="Help"` | `input id="f-ip61" text="Next"` |
| big | 18006 | saucedemo checkout | 6. Add Sauce Labs Backpack to cart | 0.45 | `button testid="addToCartSauceLabsOnesie" id="add_to_cart_sauce_labs_onesie_field" text="Ad` | `button testid="el-mnku" id="c-tapk" text="Add to basket"` |
