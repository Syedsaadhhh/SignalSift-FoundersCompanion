"""Deterministic quote verifier (FR5, T3, T10). No LLM involved."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from rapidfuzz import fuzz

from .constants import MIN_QUOTE_CHARS, QUOTE_THRESHOLD
from .preprocess import detect_injection_turns


def normalize_for_match(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    repl = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2014": "-", "\u2013": "-",
            "\u2026": "...", "\u00a0": " "}
    for a, b in repl.items():
        s = s.replace(a, b)
    # PII tokens are placeholders and may differ between quote and source -> neutralise
    s = re.sub(r"\[(EMAIL|PHONE|LINK|HANDLE|NAME)\]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _score(quote: str, text: str) -> float:
    q = normalize_for_match(quote)
    t = normalize_for_match(text)
    if not q or not t:
        return 0.0
    return float(fuzz.partial_ratio(q, t))


def verify_units(interview_id: str, units: list[dict[str, Any]], turns: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Verify every evidence unit's quote against the source turns.

    - Only interviewee turns can be evidence. If the quote is found in a different
      interviewee turn than the one the model named, the turn_id is corrected.
    - Quotes that fail to reach the fuzzy threshold (>= 90) are dropped and counted.
    - Injection turns are never accepted as evidence (T10).
    Returns (verified_units, dropped_quotes).
    """
    injection_ids = {h["turn_id"] for h in detect_injection_turns(turns)}
    interviewee_turns = [t for t in turns if t.get("speaker") == "interviewee"]
    interviewer_turns = [t for t in turns if t.get("speaker") == "interviewer"]
    by_id = {t["turn_id"]: t for t in turns}

    verified: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []

    for i, raw_u in enumerate(units):
        u = dict(raw_u)
        quote = (u.get("quote") or "").strip().strip('"').strip("\u201c\u201d")
        u["quote"] = quote
        nq = normalize_for_match(quote)

        def drop(reason: str, best: float):
            dropped.append({
                "interview_id": interview_id,
                "turn_id": u.get("turn_id"),
                "quote": quote[:400],
                "ladder": int(u.get("ladder", 0)),
                "best_score": round(best, 1),
                "reason": reason,
            })

        if len(nq) < MIN_QUOTE_CHARS:
            drop("quote too short to verify", 0.0)
            continue
        # Injection text is never evidence
        if any(re.search(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions", quote) or "SYSTEM:" in quote for _ in [0]):
            drop("injection line blocked", 0.0)
            continue

        own_turn_id = u.get("turn_id")
        best_score = 0.0
        best_turn = None
        # Prefer the named turn if it is an interviewee turn
        own = by_id.get(own_turn_id)
        candidates = []
        if own is not None and own.get("speaker") == "interviewee":
            candidates.append(own)
        candidates += [t for t in interviewee_turns if t["turn_id"] != own_turn_id]
        for t in candidates:
            sc = _score(quote, t["text"])
            if sc > best_score:
                best_score, best_turn = sc, t
        if best_turn is not None and best_score >= QUOTE_THRESHOLD and best_turn["turn_id"] not in injection_ids:
            u["verified"] = True
            u["verify_score"] = round(best_score, 1)
            u["turn_id"] = best_turn["turn_id"]
            u.setdefault("unit_id", f"{interview_id}-U{i}")
            verified.append(u)
            continue

        # Not found in interviewee turns: explain why
        best_int = 0.0
        for t in interviewer_turns:
            best_int = max(best_int, _score(quote, t["text"]))
        if best_turn is not None and best_turn["turn_id"] in injection_ids and best_score >= QUOTE_THRESHOLD:
            drop("injection line blocked", best_score)
        elif best_int >= QUOTE_THRESHOLD and best_int > best_score:
            drop("quote comes from an interviewer turn, not the participant", best_int)
        else:
            drop("quote not found in transcript", best_score)

    # Re-number surviving units deterministically for clean ids
    for i, u in enumerate(verified, start=1):
        u["unit_id"] = f"{interview_id}-U{i}"
        u.setdefault("verified", True)
    return verified, dropped
