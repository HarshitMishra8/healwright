"""Finding the right element when a selector is missing or broken.

Order (DECISIONS D-004):
  1. HeuristicHealer - free, fast, offline. Scores every candidate against the
     saved fingerprint and the step's intent. Accepts only a confident, clear winner.
  2. LLMHealer - asked only if the heuristic is not confident. Picks a candidate
     by index; it never invents selectors, so it cannot hallucinate one.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .llm import LLMProvider, extract_json
from .spec import Step

STOPWORDS = {
    "the", "a", "an", "on", "in", "into", "to", "of", "and", "or", "with", "for", "at",
    "click", "press", "tap", "enter", "type", "fill", "check", "that", "see", "shows",
    "should", "is", "be", "visible", "page", "field", "box", "input", "button", "link", "it",
    "dropdown", "hover", "over",
}

# Confidence rules for the heuristic (tuned on the demo + tests; see BUILD_LOG).
MIN_CONFIDENCE = 0.35          # with a saved fingerprint (healing)
MIN_CONFIDENCE_NO_FP = 0.67    # first run, intent words only: be strict (D-008)
MIN_MARGIN = 0.15
INTENT_WEIGHT = 3              # how much the intent words count (fingerprint parts: 1-4 each)
HIDDEN_WORD_FACTOR = 0.5       # intent word found only in a hidden id, while the visible text disagrees (D-028)
VISIBLE_KEYS = ("text", "aria_label", "placeholder", "label")
CONTEXT_FACTOR = 0.5           # intent word found only in the text around the element (D-029)


@dataclass
class HealResult:
    candidate: dict
    confidence: float
    method: str  # "heuristic" or "llm"
    reason: str


def _sim(a: str, b: str) -> float:
    a, b = a.lower().strip(), b.lower().strip()
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _words(s: str) -> set[str]:
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s or "")  # camelCase -> camel Case
    return {w for w in re.split(r"[^a-z0-9]+", s.lower()) if w and w not in STOPWORDS}


def _id_sim(a: str, b: str) -> float:
    """Similarity of two identifiers (ids, test ids, names), word by word (D-025).

    "add-to-cart-sauce-labs-backpack" vs "add-sauce-labs-backpack" share 4 of 5 words,
    vs "add-sauce-labs-bike-light" only 3 of 7. Letter-based similarity rates both about
    the same, because of the shared start. Single-word ids still use letters.
    """
    wa, wb = _words(a), _words(b)
    if len(wa) > 1 and len(wb) > 1:
        return len(wa & wb) / len(wa | wb)
    return _sim(a, b)


def _compatible(action: str, c: dict) -> bool:
    if action == "fill":
        return c["tag"] in ("input", "textarea") or c.get("role") == "textbox" or c["tag"] not in ("button", "a")
    if action == "select":
        return c["tag"] == "select"
    if action in ("click", "hover"):
        return not (c["tag"] == "input" and c.get("type") in ("", "text", "email", "password", "search", "tel", "url", "number"))
    return True


def _kind_words(c: dict) -> set[str]:
    """What kind of control it is, as a person would say it (D-031)."""
    if c.get("popup") or c.get("role") in ("menu", "menuitem", "menubar"):
        return {"menu"}
    return set()


def _cand_words(c: dict) -> set[str]:
    """Words a candidate says about itself (text, label, ids ...)."""
    words: set[str] = _kind_words(c)
    for key in ("text", "aria_label", "placeholder", "label", "name", "id", "testid", "type"):
        words |= _words(c.get(key, ""))
    return words


def _visible_words(c: dict) -> set[str]:
    """Words a person can see on the element (its type counts: a checkbox looks like one)."""
    words = _words(c.get("type", "")) | _kind_words(c)
    for key in VISIBLE_KEYS:
        words |= _words(c.get(key, ""))
    return words


def _context_words(c: dict) -> set[str]:
    """Words in the text around the element (a product card, a table row), if used."""
    return _words(c.get("context", "")) if CONTEXT_FACTOR else set()


def intent_weights(step: Step, cands: list[dict]) -> dict[str, float]:
    """How much each intent word counts: rare words count more (D-025).

    In "Add Sauce Labs Backpack to cart", the words add/sauce/labs are on every
    product's button, so they can't tell the buttons apart; "backpack" can. A word no
    candidate has (like "delete" when the page only has "Create account") gets the
    highest weight, so missing it costs the most. This is the IDF idea from search.
    """
    n = len(cands)
    all_words = [_cand_words(c) | _context_words(c) for c in cands]
    weights = {}
    for w in _words(step.intent):
        df = sum(1 for ws in all_words if w in ws)
        weights[w] = math.log((n + 1) / (df + 1)) + 1
    return weights


def score(c: dict, step: Step, weights: dict[str, float] | None = None) -> tuple[float, float]:
    """Return (score, max_possible) for candidate ``c`` against ``step``.

    ``weights`` gives each intent word a weight (see ``intent_weights``); without it
    every intent word counts the same.
    """
    fp = step.fingerprint or {}
    s = 0.0
    top = 0.0

    if fp:
        top += 1
        s += 1 if fp.get("tag") == c["tag"] else 0
        for key, w in (("testid", 4), ("id", 3), ("name", 2), ("href", 2)):
            if fp.get(key):
                top += w
                s += w if fp[key] == c.get(key) else w * 0.5 * _id_sim(fp[key], c.get(key, ""))
        for key, w in (("text", 3), ("aria_label", 2), ("placeholder", 2), ("label", 2), ("options", 2)):
            if fp.get(key):
                top += w
                s += w * _sim(fp[key], c.get(key, ""))
        if fp.get("type"):
            top += 1.5
            s += 1.5 if fp["type"] == c.get("type") else 0
        if fp.get("classes"):
            top += 1
            a, b = set(fp["classes"].split()), set(c.get("classes", "").split())
            s += len(a & b) / len(a | b) if (a | b) else 0

    # Intent words ("the login button") vs what the candidate says about itself.
    intent = _words(step.intent)
    if intent:
        top += INTENT_WEIGHT
        wt = weights or {}
        total = sum(wt.get(w, 1.0) for w in intent)
        # The intent describes what a person sees (D-003). If the element shows text and
        # none of it matches the intent ("Go back" for "the Login button"), a match found
        # only in a hidden id ("login-button-alt") counts half (D-028). If the text agrees
        # in part ("Add to cart" for "Add ... Backpack to cart"), hidden matches count fully.
        seen = _visible_words(c)
        disagrees = any(c.get(k) for k in VISIBLE_KEYS) and not (intent & seen)
        own = _cand_words(c)
        got = sum(wt.get(w, 1.0) * (HIDDEN_WORD_FACTOR if disagrees and w not in seen else 1.0)
                  for w in intent & own)
        # Words only in the surrounding card count less: they describe a neighbour too (D-029).
        got += CONTEXT_FACTOR * sum(wt.get(w, 1.0) for w in (intent & _context_words(c)) - own)
        s += INTENT_WEIGHT * got / total

    if step.action == "expect_text" and step.value:
        top += 3
        s += 3 if step.value.lower() in c.get("text", "").lower() else 0

    # select: the dropdown that offers the option we want to pick (D-031).
    if step.action == "select" and step.value:
        top += 3
        opts = [o.strip().lower() for o in c.get("options", "").split("|")]
        s += 3 if step.value.strip().lower() in opts else 0

    return s, max(top, 1.0)


def rank(step: Step, cands: list[dict]) -> list[tuple[float, dict]]:
    """Compatible candidates with their confidence (0..1), best first."""
    cands = [c for c in cands if _compatible(step.action, c)]
    weights = intent_weights(step, cands)
    ranked = []
    for c in cands:
        s, top = score(c, step, weights)
        ranked.append((s / top, c))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


def threshold_for(step: Step) -> float:
    """Minimum confidence the heuristic needs for this step."""
    # expect_text candidates already contain the expected text, so the text itself
    # identifies the element; the strict intent-only rule (D-008) is for actions (D-024).
    strict = not step.fingerprint and step.action != "expect_text"
    return MIN_CONFIDENCE_NO_FP if strict else MIN_CONFIDENCE


class HeuristicHealer:
    method = "heuristic"

    def heal(self, step: Step, cands: list[dict]) -> HealResult | None:
        ranked = rank(step, cands)
        if not ranked:
            return None
        best_conf, best = ranked[0]
        runner_up = ranked[1][0] if len(ranked) > 1 else 0.0
        margin = best_conf - runner_up
        threshold = threshold_for(step)
        if best_conf >= threshold and margin >= MIN_MARGIN:
            return HealResult(best, round(best_conf, 2), self.method,
                              f"best match {best_conf:.2f}, next {runner_up:.2f}")
        return None


LLM_SYSTEM = (
    "You help a UI test runner find the element a test step refers to after the page changed. "
    "You will get the step, what the element looked like before (may be empty), and a numbered list "
    "of candidate elements currently on the page. Choose the candidate the step means. "
    'Reply with JSON only: {"index": <number or null>, "confidence": <0..1>, "reason": "<short>"}. '
    "Use null if none of them fits."
)


class LLMHealer:
    method = "llm"
    MAX_IN_PROMPT = 120

    def __init__(self, provider: LLMProvider, min_confidence: float = 0.6):
        self.provider = provider
        self.min_confidence = min_confidence
        self.last_error: str | None = None  # shown in the report if healing fails

    def heal(self, step: Step, cands: list[dict]) -> HealResult | None:
        cands = [c for c in cands if _compatible(step.action, c)][: self.MAX_IN_PROMPT]
        if not cands:
            return None
        listing = "\n".join(
            f"{i}: " + json.dumps({k: v for k, v in c.items() if v and k != "path"})
            for i, c in enumerate(cands)
        )
        user = (
            f"Step action: {step.action}\nStep intent: {step.intent}\n"
            f"Step value: {step.value or ''}\nOld selector: {step.selector or '(none)'}\n"
            f"Element before: {json.dumps(step.fingerprint or {})}\n\nCandidates:\n{listing}"
        )
        self.last_error = None
        try:
            data = extract_json(self.provider.complete(LLM_SYSTEM, user))
            idx = data.get("index")
            conf = float(data.get("confidence", 0))
        except Exception as e:  # network, rate limit, bad JSON: heal fails, run continues
            self.last_error = f"LLM error: {e}"
            return None
        if idx is None or not (0 <= int(idx) < len(cands)) or conf < self.min_confidence:
            return None
        return HealResult(cands[int(idx)], round(conf, 2), self.method, str(data.get("reason", "")))
