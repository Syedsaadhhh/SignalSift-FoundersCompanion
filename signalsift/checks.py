"""Small deterministic checks with no LLM: Polite-No Detector and Price Reality Check."""
from __future__ import annotations

import re
from typing import Any

# Polite-no lexicon. Phrases are future-tense or non-committal; plain "probably five hours"
# (a past estimate) does not match because we require a first-person future frame.
POLITE_NO_PATTERNS = [
    r"let me know when (it'?s|it is) (ready|live|out)",
    r"keep (me )?in touch",
    r"email me (sometime|some time|later)",
    r"not the right time",
    r"maybe (later|down the line|next year|if it'?s cheap)",
    r"\b(i'?d|i would|we'?d|we would|i'?ll|i will) probably\b",
    r"\bwe'?ll see\b",
    r"\bcircle back\b",
    r"\bsend me (something|more info) (later|sometime)\b",
]
_POLITE_RE = [re.compile(p, re.I) for p in POLITE_NO_PATTERNS]
# "not the right time" with a concrete date is a real plan, not a polite no.
_DATE_RE = re.compile(r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december|q[1-4]|next (week|month)|\d{1,2}/\d{1,2})\b")

POLITE_NO_CAP = 1  # capped at Opinion


def polite_no_phrase(text: str) -> str:
    """Return the matched polite-no phrase, or '' when none."""
    t = text or ""
    for rx in _POLITE_RE:
        m = rx.search(t)
        if m:
            if "right time" in m.group(0).lower() and _DATE_RE.search(t):
                continue
            return m.group(0)
    return ""


def effective_ladder(u: dict[str, Any]) -> int:
    """Ladder level used for scoring: polite-no answers are capped at Opinion unless the founder overruled it."""
    lvl = int(u.get("ladder", 0))
    if u.get("polite_no") and not u.get("polite_no_overruled") and not u.get("outcome"):
        return min(lvl, POLITE_NO_CAP)
    return lvl


# Price Reality Check. Murphy et al. 2005 (doi:10.1007/s10640-004-3332-z): meta-analysis of
# 28 stated-preference studies, hypothetical/actual ratio median 1.35, mean 2.60.
PRICE_RATIO_MEDIAN = 1.35
PRICE_RATIO_MEAN = 2.60
PRICE_SOURCE = "Murphy et al. 2005, meta-analysis of 28 stated-preference studies (doi:10.1007/s10640-004-3332-z)"
PRICE_CAVEAT = "Based on studies mostly outside software; a caution, not a forecast."

_PRICE_RE = re.compile(
    r"(?i)(?:(?P<cur1>[$€£])\s?(?P<n1>\d+(?:[.,]\d+)?)|(?P<n2>\d+(?:[.,]\d+)?)\s?(?P<cur2>[$€£]|euros?|dollars?|eur|usd|gbp|bucks)?)"
    r"\s*(?:(?:a|per|/)\s*(?P<per>month|mo|year|yr|week|user|seat))"
)
_PRICE_PLAIN_RE = re.compile(r"(?i)(?P<cur>[$€£])\s?(?P<n>\d+(?:[.,]\d+)?)")


def find_price(text: str) -> dict[str, Any] | None:
    t = text or ""
    m = _PRICE_RE.search(t)
    if m:
        n = m.group("n1") or m.group("n2")
        cur = m.group("cur1") or m.group("cur2") or ""
        return {"amount": float(n.replace(",", ".")), "currency": _norm_cur(cur), "per": (m.group("per") or "").lower(), "text": m.group(0)}
    m = _PRICE_PLAIN_RE.search(t)
    if m:
        return {"amount": float(m.group("n").replace(",", ".")), "currency": _norm_cur(m.group("cur")), "per": "", "text": m.group(0)}
    return None


def _norm_cur(c: str) -> str:
    c = (c or "").lower()
    if c in ("€", "eur", "euro", "euros"):
        return "€"
    if c in ("£", "gbp"):
        return "£"
    if c in ("$", "usd", "dollar", "dollars", "bucks"):
        return "$"
    return ""


def price_reality(text: str, ladder: int) -> dict[str, Any] | None:
    """For a hypothetical price (Compliment or Opinion level), return a planning range.
    Prices at Spent-time-or-money level or above are returned unchanged."""
    p = find_price(text)
    if not p:
        return None
    amt = p["amount"]
    if int(ladder) >= 3:
        return {**p, "hypothetical": False, "low": amt, "high": amt,
                "note": "Money already spent: shown unchanged."}
    if int(ladder) >= 2:
        return None
    low = round(amt / PRICE_RATIO_MEAN)
    high = round(amt / PRICE_RATIO_MEDIAN)
    return {**p, "hypothetical": True, "low": low, "high": high,
            "note": f"Stated, not paid. Plan for about {p['currency']}{low} to {p['currency']}{high}. {PRICE_CAVEAT}",
            "source": PRICE_SOURCE}


def annotate_units(state: dict[str, Any]) -> None:
    """Attach polite-no and price checks to every unit. Deterministic, idempotent."""
    for iv in state.get("interviews", []):
        for u in iv.get("units", []):
            if u.get("outcome"):
                continue
            ph = polite_no_phrase(u.get("quote", ""))
            u["polite_no"] = ph
            u.setdefault("polite_no_overruled", False)
            pr = price_reality(u.get("quote", ""), int(u.get("ladder", 0)))
            u["price_check"] = pr
