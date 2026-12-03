# Decision Log

Every meaningful choice in this project, why we made it, and what we gave up.
**Rule:** never delete an entry. If a decision changes, add a new one and mark the
old one `Superseded by D-0xx`.

Template for new entries:

```
## D-0xx: <title>
- Date: YYYY-MM-DD | Status: Accepted / Superseded by D-0yy / Revisit
- Context: what problem forced a choice
- Decision: what we chose
- Alternatives: what else we considered and why not
- Consequences: what this makes easy, hard, or risky
```

---

## D-001: Build in Python
- Date: 2026-11-19 | Status: Accepted (chosen by project owner)
- Context: Playwright supports Python, TypeScript, Java and .NET. We need one.
- Decision: Python 3.10+.
- Alternatives: TypeScript is Playwright's "home" language and what many companies
  write their tests in, but it has a steeper learning curve for the owner.
- Consequences: Easy to read and learn from, and good AI and testing libraries.
  Later we may want a TypeScript *export* so teams on TS can use our output (see roadmap).

## D-002: Working name "Healwright"
- Date: 2026-11-19 | Status: Superseded by D-033
- Context: The package, CLI command and repo need a name.
- Decision: `healwright` ("heal" + Playwright).
- Alternatives: none seriously considered yet.
- Consequences: We have NOT checked PyPI or GitHub availability or trademarks yet,
  because there was no network in the build session. Check this before publishing.

## D-003: Tests are plain-English intents; selectors are only a cache
- Date: 2026-11-19 | Status: Accepted
- Context: Normal Playwright tests hard-code selectors like `#login-btn`, which break
  whenever the front end changes. That breakage is the problem we solve.
- Decision: Each step in the YAML spec is `action` + `intent` (e.g. "the Log in
  button") + optional `value`. `selector` and `fingerprint` are filled in and
  maintained by the tool. The intent is the source of truth.
  The LLM planner writes intents only; any selector it returns is thrown away.
- Alternatives: (a) Let the LLM write selectors directly. Rejected because LLMs guess
  selectors that don't exist. (b) Pure natural-language execution with an LLM on
  every step. Rejected as slow, costly and non-deterministic.
- Consequences: Tests read like documentation and survive redesigns. Normal runs
  use cached selectors, so they're as fast as plain Playwright.

## D-004: Heal with heuristics first, LLM only as a fallback
- Date: 2026-11-19 | Status: Accepted
- Context: Healing needs to be cheap, fast, and safe.
- Decision: `HeuristicHealer` scores every candidate element against the saved
  fingerprint and the intent words. If it is not confident, `LLMHealer` is asked to
  pick a candidate **by index** from the list. It can never invent a selector.
- Alternatives: LLM-only healing. Rejected because it costs money on every heal and
  can't run offline or in tests.
- Consequences: Most heals are free and deterministic. The LLM is optional, and the
  tool works with no API key.

## D-005: Selector preference order
- Date: 2026-11-19 | Status: Accepted
- Context: After healing we must write a new selector. Some selectors are much more
  stable than others.
- Decision: The first one that matches exactly one element wins, in this order:
  `data-testid` > `id` (skipped if it looks auto-generated) > `name` > `aria-label` >
  `placeholder` > `role` > visible text > full CSS path. For `expect_text` steps we
  never select by text, because the text is the thing being checked.
- Consequences: Healed selectors are as stable as the page allows. The last option,
  a CSS path, is fragile but always works.

## D-006: Pluggable LLM provider, Anthropic via standard library
- Date: 2026-11-19 | Status: Accepted
- Context: We want LLM features, testable offline, with few dependencies.
- Decision: An `LLMProvider` protocol with one method, `complete(system, user)`.
  `AnthropicProvider` calls the Messages API using only `urllib` (no SDK).
  `FakeProvider` is used in tests. The model can be set with `HEALWRIGHT_MODEL`
  (default `claude-sonnet-5-5`).
- Alternatives: The official SDK. Not installable in the build session, and it adds a
  dependency for one HTTP call.
- Consequences: Adding OpenAI, Gemini or a local model means one small class.
  NOTE: the real API call has not yet been tested live. See BUILD_LOG next steps.

## D-007: Only a passing run may rewrite the test file
- Date: 2026-11-19 | Status: Accepted
- Context: Auto-saving healed selectors is convenient, but a wrong heal saved to disk
  silently corrupts the test.
- Decision: The spec is rewritten only with `--update`, and only if every step passed.
  Without `--update` we report heals and suggest re-running with `--update`.
- Consequences: Users stay in control. In CI you would run without `--update` and
  review heals in the report.

## D-008: Stricter confidence when there is no fingerprint
- Date: 2026-11-19 | Status: Accepted
- Context: Bug found in session 1: on a first run (intent only, no fingerprint),
  "the Delete account button" was matched to "Create account" at 0.5 confidence, so
  a test that should fail passed. That is the worst failure mode for a test tool.
- Decision: Intent-only matches need confidence >= 0.67. Fingerprint-based heals need
  >= 0.35. Both also need a 0.15 lead over the second-best candidate.
- Alternatives: One global threshold. It was either too strict for heals or too loose
  for first runs.
- Consequences: A regression test locks this in (`test_intent_only_refuses_partial_match`).
  Some valid first-run matches may now go to the LLM or fail. That is acceptable.

## D-009: 1.5s probe before healing
- Date: 2026-11-19 | Status: Accepted, Revisit with real-world sites (flag added: see D-030)
- Context: A broken selector originally waited the full 3s action timeout before
  healing. The v2 demo took 12.5s.
- Decision: Wait for the page `load` event, then give the saved selector 1.5s
  (`probe_ms`) to appear before healing. Actions still get 3s.
- Consequences: The v2 demo dropped to about 6.6s. Risk: on slow apps, an element that
  takes over 1.5s to appear may trigger an unneeded heal. Make `probe_ms` a CLI flag if
  this shows up.

## D-010: Ship a "before/after" demo site as the built-in proof
- Date: 2026-11-19 | Status: Accepted
- Context: Recruiters and buyers need to *see* healing work in under a minute.
- Decision: `examples/demo_site/v1` and `v2`. v2 is a "redesign" that changes every
  id, name, class and label, and the wording of the button. The test suite runs
  v1 -> v2 on every change.
- Consequences: It doubles as a regression benchmark. Later: add harder pages.

## D-011: Open source under MIT
- Date: 2026-11-19 | Status: Superseded by D-018
- Context: The strategy is open-source core for resume visibility, then a paid hosted
  version later.
- Decision: MIT license.
- Alternatives: AGPL, which protects against others hosting it commercially but scares
  off company users.
- Consequences: Anyone can use it, including commercially. Paid value has to come from
  hosting, dashboards and team features, not the core.

## D-012: v0.1 scope
- Date: 2026-11-19 | Status: Accepted
- Decision: Five actions: `goto`, `click`, `fill`, `expect_text`, `expect_visible`.
  Chromium only. CLI only.
- Out of scope for now: dropdowns (`select`), hover, file upload, iframes, shadow DOM,
  multiple tabs, secrets handling, HTML report, CI integration.
- Consequences: Small enough to finish and demo. The roadmap in the README orders what
  comes next.

## D-013: GitHub Actions CI on the oldest and newest supported Python
- Date: 2026-11-19 | Status: Accepted
- Context: A green "tests passing" badge is the first thing a recruiter sees on a repo,
  and CI stops us from breaking healing without noticing.
- Decision: `.github/workflows/tests.yml` runs `pytest` (including the real-browser
  tests) on every push to `main` and every pull request, on Python 3.10 and 3.13.
- Alternatives: Test every version from 3.10 to 3.13. That's twice the CI minutes for
  little gain, because the oldest and newest catch almost all version problems.
- Consequences: Each run installs Chromium (about 1 to 2 min). Free for public repos.

## D-014: Git conventions
- Date: 2026-11-19 | Status: Accepted
- Decision: Default branch `main`. Small commits, each with a short imperative summary
  ("Add select action"). Every work session ends with a BUILD_LOG entry in the same
  commit as the work it describes.
- Consequences: `git log` plus BUILD_LOG together give the full history of what and why.

## D-015: Support free LLMs via one OpenAI-compatible provider
- Date: 2026-11-19 | Status: Accepted (extends D-006)
- Context: Anthropic API credits start at $5 (about ₹530 with GST). That's too much for a
  student to pay just to test, and users of the tool will feel the same.
- Decision: Add `OpenAICompatibleProvider`, one class that speaks the common
  `/chat/completions` format, with presets for **Gemini** (free tier, default model
  `gemini-3.8-flash`) and **Ollama** (free, local, default `llama3.2`), plus a generic
  mode for any other compatible API. Choose with `HEALWRIGHT_PROVIDER`, or auto-detect
  from `ANTHROPIC_API_KEY` then `GEMINI_API_KEY`.
- Alternatives: A separate class per vendor. More code and more to maintain. Native Gemini
  API: richer features, but a different format we'd need a second client for.
- Consequences: The tool can be used and tested for ₹0. "Works with local models" is also a
  selling point for companies that can't send their pages to a cloud AI. Risk: free-tier
  limits and model names change often. Google cut Gemini's free quotas in Dec 2025 and
  Apr 2026, so the default model may need updating. `HEALWRIGHT_MODEL` overrides it without
  a code change.

## D-016: Harshit Mishra is the only author and contributor
- Date: 2026-11-21 | Status: Accepted (chosen by project owner; amends D-014)
- Context: Early commits were made with the AI assistant's git identity and had
  "Co-Authored-By: Claude" lines, so GitHub listed Claude as a contributor.
- Decision: Every commit is authored by Harshit Mishra, with no AI co-author or session
  lines. History was rewritten once (`git filter-branch`) and force-pushed to fix the
  existing commits.
- Consequences: Commit hashes changed once. Any other clone has to be re-cloned.
  Patches from AI sessions must use Harshit's identity and no trailers. If they don't,
  re-run the fix before pushing.

## D-017: Retry busy LLM servers, and explain failures in plain words
- Date: 2026-11-21 | Status: Accepted
- Context: The first live Gemini call returned **HTTP 503 (server busy)**, and the tool
  crashed with a 40-line traceback. Free tiers often return 503 and 429 (rate limit).
- Decision: All LLM HTTP calls go through `post_json()`. It retries 429/500/502/503/504
  up to 3 times (waits 2s, 5s, 10s, or the server's `Retry-After`). Other errors (401 bad
  key, 404 bad model ...) fail at once with a one-line hint. During `run`, an LLM failure
  doesn't crash the run: the step fails and its error says why (`LLM error: HTTP 503 ...`).
- Alternatives: Retry forever. Rejected because it could hang CI. No retries. Rejected
  because free tiers would fail too often.
- Consequences: A busy server costs up to about 17s before giving up. 5 new tests use a
  local "flaky" server to check retry, give-up, no-retry-on-bad-key and unreachable cases.

## D-018: No open-source license (all rights reserved)
- Date: 2026-11-21 | Status: Accepted (chosen by project owner; supersedes D-011)
- Context: The owner doesn't want to grant others the right to reuse the code, and may sell
  the tool later.
- Decision: Remove `LICENSE` and the MIT line from `pyproject.toml`. The README states
  "© 2026 Harshit Mishra. All rights reserved."
- Alternatives: MIT (anyone may use or sell it). A "source-available" license that allows
  viewing but not commercial use. Can be added later if needed.
- Consequences: The repo stays public, so recruiters can read it, but nobody may legally copy
  or reuse the code without permission. Companies won't adopt it as open source. That's fine
  for a portfolio and keeps selling options open. A license can be added any time later;
  taking one back is much harder, so starting without one is the safer default.

## D-019: The AI assistant hands over files; only Harshit commits
- Date: 2026-11-21 | Status: Accepted (chosen by project owner; replaces the patch workflow)
- Context: Patch files (`git am`) carry an author name, needed downloading, and caused
  mix-ups: wrong author, amending a pushed commit, missing files.
- Decision: For every change, the assistant (1) reads the latest code from the public GitHub
  repo, read-only, (2) makes and tests the change, and (3) hands over **only the changed
  files** (or, for tiny edits, one paste-able command), with a list of what changed and a
  suggested commit message. Harshit copies them in, then runs `git add`, `git commit` and
  `git push` himself. No commits, patches, "Claude" or "Co-Authored-By" lines from the
  assistant.
- Consequences: GitHub shows only Harshit as contributor. One manual copy step per change.
  Before handing over files, the assistant must check it started from the latest GitHub
  version, so nothing Harshit changed gets overwritten.

## D-020: Self-contained HTML heal report with screenshots
- Date: 2026-11-22 | Status: Accepted
- Context: Terminal output proves healing works, but recruiters, reviewers and a demo video
  need something visual that can be opened and shared without installing anything.
- Decision: `healwright run --html report.html` writes ONE file: inline CSS, screenshots
  embedded as base64, no external links. It has a summary (steps, passed, found, healed,
  failed) and one card per step: old → new selector, "Heuristic (free)" or "AI (LLM)",
  a confidence bar (amber below 70%, so reviewers double-check low-confidence heals), and
  a screenshot with the chosen element outlined. Failed steps show a cropped page screenshot.
  Screenshots are taken only when `--html` is used (`capture=True`), so normal runs stay fast.
  All text from tests, pages or LLMs is HTML-escaped. The JSON report never contains images.
- Alternatives: A web dashboard (needs a server, later, maybe as the paid tier). Allure or
  pytest-html plugins (extra dependency, and they can't show heal-specific info).
- Consequences: About 100-150 KB per report. A screenshot failure never fails a test.
  6 new tests (33 total), including one that checks a `<script>` in a test name can't run.

## D-021: Project moved to a fresh repo, `HarshitMishra8/healwright_`
- Date: 2026-11-22 | Status: Accepted (chosen by project owner); rename settled by D-033
- Context: Even after rewriting history (D-016), the old repo `HarshitMishra8/Healwright`
  could still list the AI assistant as a contributor.
- Decision: Start a new repo `healwright_` from a clean folder, with one "initial commit" by
  Harshit. All future work happens there.
- Consequences: GitHub shows only Harshit (or no contributors yet). Old commit history isn't
  in the new repo, but BUILD_LOG and DECISIONS keep the full story. Copying files by hand left
  out `.github/` (CI) and `.gitignore`, and let `build/`, `healwright.egg-info/` and `.DS_Store`
  get committed. Fixed in the same session (see BUILD_LOG Session 5). Still to decide: what
  to do with the old repo (make it private, archive or delete), and whether to rename
  `healwright_` to something without the underscore.

## D-022: Treat `data-test`, `data-cy` and `data-qa` as test ids, like `data-testid`
- Date: 2026-12-03 | Status: Accepted (extends D-005)
- Context: On the live saucedemo.com every element has `data-test="..."`, but Healwright only
  read `data-testid`. So the best, most stable selector on the page was ignored, and the page
  title ("Products", `data-test="title"`) couldn't be matched to the intent "the page title".
- Decision: The fingerprint reads the first of `data-testid`, `data-test`, `data-cy`
  (Cypress) or `data-qa` that is set, saved as `testid`, with `testid_attr` naming the
  attribute (left out for `data-testid`, so old specs still load). Selectors use that
  attribute, e.g. `[data-test="login-button"]`, still first in the D-005 order. Only these
  four attribute names are ever put into a selector.
- Alternatives: Let users configure the attribute name (more setup for no gain; these four
  cover the common conventions). Prefer `id` over `data-test` (ids change more often).
- Consequences: On saucedemo every step gets a `[data-test=...]` selector. Specs learned
  before this change keep working; they gain `testid_attr` on their next `--update`.

## D-023: Fingerprint before a click; wait for single-page apps to settle
- Date: 2026-12-03 | Status: Accepted
- Context: Two bugs found on the live site. (1) The fingerprint was read AFTER the action.
  The Login click opens a new screen, so the button was gone, and the run hung for 30s and
  failed. (2) saucedemo is a React app: the next screen is drawn a moment after a click. On
  a first run Healwright looked for "the Checkout button" while the old screen was still
  showing, and failed. Worse, a step like "the Continue button" could pick "Continue
  Shopping" on the old screen (a test proved this happens without the fix).
- Decision: (1) For click/fill, take the fingerprint before acting; for expect_* checks,
  after they pass (late text has arrived). Fingerprinting has a timeout. (2) After every
  click, wait for the page to "settle": the load event, then until the DOM has been quiet
  for 150ms (at most 2s). (3) On a first run (no saved selector), if nothing matches, look
  again every 250ms for up to probe_ms (1.5s); the LLM is asked only on the last look. With a
  saved selector there's no extra wait: the page already had probe_ms while we tried it.
- Alternatives: Fixed sleep after clicks (slow and still wrong sometimes). Playwright's
  `networkidle` (only covers navigations, and discouraged by Playwright). Waiting the full
  3s timeout before healing (made LLM heals 3s slower; tests went from 30s to 54s).
- Consequences: About 0.15-0.3s extra per click. A screen that starts redrawing more than
  150ms after a click, with no DOM change in between, could still be read too early.
  Steps that genuinely can't be found on a first run now fail after ~1.5s instead of at once.

## D-024: `expect_text` on a first run uses the normal confidence bar
- Date: 2026-12-03 | Status: Accepted (narrows D-008)
- Context: "the confirmation message" with value "Thank you for your order!" failed on the
  first run. Only one element on the page has that text (`<h2 data-test="complete-header">`),
  but no intent word matches it, so it scored 0.5, under D-008's first-run bar of 0.67.
- Decision: The strict first-run bar (0.67) applies to actions (click, fill), where a wrong
  match does damage. For `expect_text` the candidates already all contain the expected text,
  so the text identifies the element; the normal bar (0.35) and the 0.15 margin apply.
- Alternatives: Make users write intents that match ids ("the complete header"), which goes
  against plain English (D-003).
- Consequences: If the text appears in two places and the intent can't tell them apart, the
  step still fails (tested). The "Delete account" protection for clicks is unchanged.

## D-025: Rare intent words count more; compare ids word by word
- Date: 2026-12-03 | Status: Accepted
- Context: The saucedemo look-alike's redesign renames six "Add to cart" buttons. Only one
  intent word, "Backpack", tells them apart, but every intent word counted the same, and the
  old test id was compared letter by letter, so `add-sauce-labs-bike-light` looked almost
  as close to `add-to-cart-sauce-labs-backpack` as `add-sauce-labs-backpack` did.
- Decision: Weight each intent word by how few candidates contain it (IDF:
  ln((n+1)/(df+1)) + 1). A word no candidate has gets the highest weight, so missing it
  costs the most. Multi-word ids, test ids, names and hrefs are compared by shared words;
  single-word ones still by letters.
- Alternatives tried (and measured on 3 redesigns): raising the intent weight from 3 to 4, 5
  or 6 (didn't fix the case, and at 6 broke a first run). Leaving out fingerprint fields that
  no candidate has (rejected: it raises confidence on unrelated pages, against D-008).
- Consequences: Bigger, safer margins between look-alike elements, and the "Delete account"
  case scores even lower. In that hard redesign the heuristic still declines the six-button
  step (margin 0.08 < 0.15), and the LLM picks it. That's D-004 working as designed: 13 of 15
  steps healed for free, 2 by the LLM.

## D-026: Measure healing with seeded, generated redesigns; count wrong picks separately
- Date: 2026-12-03 | Status: Accepted
- Context: The roadmap promised a published heal accuracy. Real before/after redesigns of
  public sites are hard to get and can't be re-run, and saucedemo.com can't be redesigned.
- Decision: `benchmarks/run_benchmark.py` learns each scenario's spec, saves the page before
  each element step with the real element marked, then applies seeded random changes at three
  levels (small / medium / big: ids, test ids, names, classes, wording, wrappers, order,
  look-alike decoys) and asks the heuristic. Each case is "selector still fine", "correct",
  "wrong" or "refused". Wrong is reported on its own, because a wrong click is worse than a
  refusal (D-008). The truth is a JS property, never an attribute, so the healer can't see it.
- Alternatives: (1) One overall "accuracy %" (hides wrong picks inside refusals). (2) Hand-made
  redesigns only (too few cases; the existing v2 pages stay as tests). (3) Run the full runner
  per case (about 100x slower; the healer gets the same candidates either way).
- Consequences: 1,860 cases in about 25s, same numbers every run, a test guards the truth
  bookkeeping. Limits are written in `benchmarks/README.md`: generated changes, small pages,
  pages and wordings written by the healer's author.

## D-027: Don't tune thresholds in the session that built the benchmark
- Date: 2026-12-03 | Status: Accepted
- Context: The first full run shows all 12 wrong picks at confidence 0.36-0.45. Raising
  `MIN_CONFIDENCE` from 0.35 to 0.46 would remove all 12, and lose 54 correct heals (612 → 558).
- Decision: Keep 0.35 for now. Publish the numbers as they are, and make any threshold
  change a separate, asked-for step, with the benchmark run before and after.
- Alternatives: Change it now (the numbers would look better, but the threshold would be fitted
  to this very benchmark, and 11 of the 12 wrong picks are one kind of decoy that we invented).
- Consequences: README reports 98.1% precision, 1.3% wrong. A future change should first add
  more varied pages or seeds, so that a new threshold isn't fitted to these 12 cases.

## D-028: An intent word found only in a hidden id counts half when the visible text disagrees
- Date: 2026-12-03 | Status: Accepted (refines D-003, D-025)
- Context: 11 of the benchmark's 12 wrong picks (D-026) were the same pattern: for "the Login
  button" the heuristic picked an element that shows "Go back" but has the test id
  `login-button-alt`. The intent word "login" matched the hidden test id, which gave the decoy
  the full intent score, while the real button was reworded "Sign in".
- Decision: If an element shows text (text, aria-label, placeholder or label) and none of its
  visible words (including its type, e.g. "checkbox") match the intent, intent words matched
  only through its id, test id or name count half (`HIDDEN_WORD_FACTOR = 0.5`). If the visible
  text matches even one intent word, hidden matches count fully.
- Alternatives (all measured on the benchmark):
  (A) halve hidden matches always: broke the saucedemo first run, because "Backpack" is only
  in the test id of a button that says "Add to cart". (E) count them zero when the text
  disagrees: broke "the cart badge" (shows only "1"). (S) a synonym list (Login = Sign in):
  rejected, it would mirror the benchmark's own reword list and inflate the numbers.
  Factor 0.4 / 0.5 / 0.6 give nearly the same results, so 0.5 isn't a fitted value.
- Consequences: Seeds 1-20 (the ones looked at): wrong 12 → 3, correct 612 → 624.
  Seeds 101-120 (never looked at): wrong 6 → 2, correct 607 → 605. So the real gain is fewer
  wrong picks; the number of correct heals stays about the same. Thresholds unchanged (D-027).

## D-029: Candidates carry the text around them; it counts half for intent words
- Date: 2026-12-03 | Status: Accepted
- Context: After D-028, 2 of the 3 wrong benchmark picks were "Add Sauce Labs Backpack to cart"
  when the real button had lost every id and just said "Add to basket". Nothing on the button
  says "backpack"; a person reads the product name on the same card.
- Decision: Each candidate gets a `context`: the text of the largest ancestor (up to 5 levels)
  that contains no other candidate for the same action, minus the element's own text. So a
  product card gives "Sauce Labs Backpack $29.99", but a form with many inputs gives nothing
  (fields never share each other's labels). Intent words found only there count
  `CONTEXT_FACTOR = 0.5`; they also count in the rare-word weights (D-025). The LLM sees the
  context too, because it gets every candidate field.
- Alternatives: (1) Full weight (1.0): one fewer wrong pick on seeds 1-20, same on 101-120;
  rejected because text around an element can describe a neighbour. (2) Put the context in the
  saved fingerprint too: changes every spec file; not needed for these cases. (3) Use the
  closest heading or label instead: misses table rows and cards without headings.
- Consequences: Benchmark seeds 1-20: wrong 3 → 2; seeds 101-120: wrong 2 → 1; correct heals
  unchanged (624 / 605). In the look-alike case the right button now ranks first but usually
  not by the 0.15 margin, so the heuristic still refuses and leaves it to the LLM (D-004,
  D-008). Live saucedemo.com: first run and 15/15 heals unchanged. No slowdown measured.

## D-030: `--probe-ms` flag; keep 1.5s as the default; record each step's time
- Date: 2026-12-03 | Status: Accepted (extends D-009)
- Context: Healing 15 broken saucedemo selectors took ~25s, almost all of it the 1.5s probe per
  step (D-009). D-009 said to make it a flag if that became a problem.
- Decision: `healwright run` and `healwright inspect` take `--probe-ms` (0-60000, default
  1500). `0` means "look once": Playwright's own `timeout=0` means "wait forever", which
  would hang on a broken selector (checked), so 0 uses `is_visible()` instead. The default
  stays 1500. Each step's time is now in the report (`duration_s`), and the CLI flags steps
  slower than 5s.
- Measured (heal run with 15 broken selectors / demo v2 with 4):
  offline shop 24.9s → 9.9s (500) → 6.1s (250) → 2.3s (0); demo 6.8s → 0.8s (0).
  Live saucedemo.com at 0: 2.1-2.2s, 15/15 healed, 3 runs. At every value, specs with working
  selectors had zero unneeded heals (the settle wait after each click, D-023, covers it).
- Alternatives: (1) Lower the default to 0 or 250: fine on every site measured, but an app that
  loads data after the page goes quiet would get an unneeded heal, so the safe default stays
  until there is evidence from slower apps. (2) Per-spec setting in the YAML: not needed yet.
- Consequences: Demo shot 6 uses `--probe-ms 0` (7.2s → 1.0s). While measuring, a few live
  runs took 53-96s, even with working selectors and the default probe, all within a couple of
  minutes. 30 instrumented runs right after were all 2-4s, so it was the site or the network,
  not the probe. Per-step times will show where the time goes if it happens again.

## D-031: `select` and `hover` actions
- Date: 2026-12-03 | Status: Accepted
- Context: Real forms have dropdowns, and many menus only open while the mouse is over them.
- Decision:
  - `select` works on native `<select>` elements only. `value` is the option's label or value
    (Playwright `select_option` matches both). A `<select>`'s `text` is left empty, because its
    option list doesn't say which dropdown it is. The options go in a new `options` field:
    scored against the fingerprint (weight 2, like a label), and the dropdown that offers the
    wanted option gets +3 (like `expect_text`'s value).
  - `hover` uses click-like candidates plus `[aria-haspopup]`, `[aria-expanded]` and `[title]`,
    then waits for the page to settle (a menu may open). An element with `aria-haspopup` or a
    menu role counts as saying "menu", the way a checkbox's type says "checkbox".
  - "dropdown", "hover" and "over" are stopwords, like "button" and "field".
- Alternatives: (1) Custom dropdowns (div-based) as one action: they are really click + click,
  which already works. (2) Hover candidates including every `nav li`: made the `<li>` and its
  own button tie on the same text, so the step was refused; removed (hovering the button also
  hovers the `li`).
- Consequences: Fingerprints may have `options` and `popup`; empty ones aren't saved, so old
  specs are unchanged. Benchmark numbers unchanged (checked). `export` writes
  `select_option(...)` / `hover()`; the planner prompt lists both actions.

## D-032: The LLM benchmark is paced, capped, and counts errors separately
- Date: 2026-12-03 | Status: Accepted (extends D-026)
- Context: `--llm` asked the LLM on every refused case (~286) with no pause, and an API error
  (429 rate limit) was counted as "the LLM refused", which would make the LLM look worse.
- Decision: `--llm-delay` (default 4s, about 15 calls a minute) and `--llm-max` (default 100).
  Errors get their own count; 3 errors in a row stop the run with the message. With `--llm`
  the summary goes to `RESULTS_LLM.md`, so the heuristic-only `RESULTS.md` stays as it is.
- Consequences: The key is read from the environment only (never written). The run needs
  the owner's key, so the numbers come from a run on Harshit's machine.

## D-033: Keep the name Healwright; repo `healwright`, PyPI package `healwright-cli`
- Date: 2026-12-03 | Status: Accepted (chosen by project owner; supersedes D-002)
- Context: The PyPI name `healwright` was taken on 2026-09-04 by another project with the
  same idea (awarse-labs, "self-healing Playwright test automation agent"). The repo was
  still called `healwright_` (D-021).
- Decision: Harshit chose to keep "Healwright" (option A, over a new name like "Intentwright").
  - GitHub repo: rename `healwright_` → `healwright` (Harshit does this on GitHub). If the old
    `Healwright` repo still exists, it must be renamed or deleted first: GitHub repo names
    ignore case.
  - PyPI distribution name: `healwright-cli` (free on 2026-12-03). The command `healwright` and
    the import `healwright` stay, so no code or spec changes.
  - The README says the PyPI `healwright` package is a different project.
- Alternatives: (B) rename to "Intentwright": no clash, but changes every file, command and
  link. (C) another new name.
- Consequences: Installing both `healwright` (theirs) and `healwright-cli` (ours) in one
  environment would clash, since both provide the `healwright` import. PyPI may still refuse
  `healwright-cli` as too similar; that only shows at the first upload. The local folder
  stays `~/Desktop/healwright_` (renaming it would break `.venv`, and it isn't visible anywhere).

## D-034: Publish the small-model LLM result as it is; advise a capable model
- Date: 2026-12-03 | Status: Accepted
- Context: The first real `--llm` benchmark run (D-032) used Ollama + llama3.2 (3B), because
  it is free, local and needs no key. On the 286 cases the heuristic refused it chose 197
  correctly and 85 wrong (2 refused, 2 errors). Heuristic + LLM: 821/912 correct, 87 wrong;
  heuristic alone: 624/912 correct, 2 wrong.
- Decision: Publish `RESULTS_LLM.md` and say it plainly in the README: a small model raises
  healing from 68% to 90% but multiplies wrong picks (2 → 87). Advise a capable model, or
  `--no-llm` when a wrong click costs more than a failed step. No engine change in this
  session.
- Alternatives (not done; each needs measuring and Harshit's OK):
  (1) Accept an LLM pick only if the heuristic also ranks it high (e.g. top 3).
  (2) Raise `LLMHealer.min_confidence` from 0.6 (small models tend to claim high confidence).
  (3) Ask the model twice and accept only if both answers agree.
- Consequences: The honest headline stays "heuristic: 99.7% precision". The LLM number is
  model-specific and is labelled with the model. Gemini (free tier) still to be measured with
  Harshit's key.
