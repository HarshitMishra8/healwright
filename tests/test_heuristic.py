"""Unit tests for the scoring logic: no browser needed."""

from healwright import healer
from healwright.healer import HeuristicHealer
from healwright.spec import Step


def cand(**kw):
    base = {"tag": "button", "id": "", "name": "", "type": "", "text": "", "aria_label": "",
            "placeholder": "", "role": "", "testid": "", "classes": "", "href": "", "label": "", "path": "x"}
    base.update(kw)
    return base


def test_intent_only_picks_exact_match():
    step = Step(action="click", intent="the Log in button")
    cands = [cand(text="Create account"), cand(text="Log in", type="submit")]
    res = HeuristicHealer().heal(step, cands)
    assert res and res.candidate["text"] == "Log in"


def test_intent_only_refuses_partial_match():
    # "Delete account" must NOT be matched to "Create account" (BUILD_LOG session 1, bug 3).
    step = Step(action="click", intent="the Delete account button")
    cands = [cand(text="Create account"), cand(text="Log in")]
    assert HeuristicHealer().heal(step, cands) is None


def test_fingerprint_heals_renamed_id():
    step = Step(action="fill", intent="the password field",
                fingerprint={"tag": "input", "id": "password", "type": "password", "placeholder": "Password"})
    cands = [cand(tag="input", id="user-field", placeholder="Email or username"),
             cand(tag="input", id="pass-field", type="password", placeholder="Your password")]
    res = HeuristicHealer().heal(step, cands)
    assert res and res.candidate["id"] == "pass-field"


def test_ambiguous_tie_is_refused():
    step = Step(action="click", intent="the Save button")
    cands = [cand(text="Save"), cand(text="Save")]
    assert HeuristicHealer().heal(step, cands) is None


def test_click_never_targets_text_input():
    step = Step(action="click", intent="the search")
    cands = [cand(tag="input", type="text", placeholder="search")]
    assert HeuristicHealer().heal(step, cands) is None


# ---- D-028: hidden id matches count less when the visible text disagrees ----

LOGIN_FP = {"tag": "input", "id": "login-button", "name": "login-button", "type": "submit",
            "text": "Login", "testid": "login-button", "testid_attr": "data-test"}


def test_lookalike_id_with_unrelated_text_is_not_picked():
    # Benchmark case (big redesign, seed 2004): a copy of the button kept a test id close to
    # the old one, but shows "Go back". The real one was reworded "Sign in" and lost its ids.
    step = Step(action="click", intent="the Login button", fingerprint=LOGIN_FP)
    decoy = cand(tag="input", type="submit", text="Go back", testid="login-button-alt", id="c-jj2j")
    real = cand(tag="input", type="submit", text="Sign in", id="el-rxbd")
    other = cand(tag="input", type="submit", text="More options", id="x-4yxe")
    res = HeuristicHealer().heal(step, [decoy, real, other])
    assert res is None or res.candidate is not decoy   # refusing is fine, the decoy is not


def test_hidden_match_counts_fully_when_visible_text_agrees():
    # "Add to cart" shares words with the intent, so "backpack" in the test id is trusted.
    step = Step(action="click", intent="Add Sauce Labs Backpack to cart")
    cands = [cand(text="Add to cart", testid="add-to-cart-sauce-labs-backpack"),
             cand(text="Add to cart", testid="add-to-cart-sauce-labs-onesie")]
    res = HeuristicHealer().heal(step, cands)
    assert res and res.candidate["testid"].endswith("backpack")


def test_hidden_match_is_halved_not_dropped():
    # A cart badge shows only "1": its test id is still a fair (half) match on a first run.
    step = Step(action="expect_text", intent="the cart badge", value="1")
    cands = [cand(tag="span", text="1", testid="shopping-cart-badge")]
    assert healer.score(cands[0], step)[0] > 3  # 3 for the expected text, plus the half match
    assert HeuristicHealer().heal(step, cands)


# ---- D-029: text around the element (a product card) ----

def test_card_text_tells_lookalike_buttons_apart():
    # After a redesign every button says "Add to basket" and has a random id; only the
    # product name next to it says which is which.
    step = Step(action="click", intent="Add Sauce Labs Backpack to cart",
                fingerprint={"tag": "button", "text": "Add to cart"})
    cands = [cand(text="Add to basket", id=f"c-{i}", context=f"Sauce Labs {name} $9.99")
             for i, name in enumerate(["Onesie", "Backpack", "Bike Light"])]
    ranked = healer.rank(step, cands)
    assert "Backpack" in ranked[0][1]["context"]          # the right one comes first...
    res = HeuristicHealer().heal(step, cands)
    assert res is None or "Backpack" in res.candidate["context"]  # ...and is never passed over


def test_card_text_counts_less_than_the_elements_own_text():
    step = Step(action="click", intent="the Delete button")
    own = cand(text="Delete")
    near = cand(text="Edit", context="Delete this file?")
    assert healer.score(own, step)[0] > healer.score(near, step)[0]
