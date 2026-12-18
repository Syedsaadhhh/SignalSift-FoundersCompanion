"""Contamination linker (FR6, T4, T9).

Rule: an evidence unit is contaminated if the nearest preceding interviewer
question was flagged (LEADING / HYPOTHETICAL / PITCH / MULTI-PART) and the
founder has not explicitly un-flagged it. Contaminated units keep their ladder
label for transparency but carry weight 0 in scoring.
"""
from __future__ import annotations

from typing import Any

from .labels import question_name
from .preprocess import is_question_turn


def preceding_question_map(turns: list[dict[str, Any]]) -> dict[int, int | None]:
    """Map each interviewee turn_id to the turn_id of the interviewer question it answers."""
    out: dict[int, int | None] = {}
    last_q: int | None = None
    for t in turns:
        if t.get("speaker") == "interviewer":
            # Only actual questions open an answer window; a statement keeps the window.
            if is_question_turn(t):
                last_q = t["turn_id"]
        elif t.get("speaker") == "interviewee":
            out[t["turn_id"]] = last_q
    return out


def flagged_question_map(audits: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {
        a["turn_id"]: a for a in audits
        if a.get("label", "OK") != "OK" and not a.get("human_unflagged", False)
    }


def link_contamination(units: list[dict[str, Any]], turns: list[dict[str, Any]], audits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return a new list of unit dicts with contamination fields set."""
    flagged = flagged_question_map(audits)
    by_turn = {a["turn_id"]: a for a in audits}
    pq = preceding_question_map(turns)
    out: list[dict[str, Any]] = []
    for raw in units:
        u = dict(raw)
        qid = pq.get(u.get("turn_id"))
        if qid is not None and qid in flagged:
            a = flagged[qid]
            u["contaminated"] = True
            u["answering_question_id"] = qid
            u["contamination_reason"] = f"Prompted by your question ({question_name(a['label']).lower()}, line {qid}): \u201c{a['text'][:90]}\u201d"
        else:
            u["contaminated"] = False
            u["answering_question_id"] = None
            u["contamination_reason"] = ""
            if qid is not None and qid in by_turn and by_turn[qid].get("human_unflagged"):
                u["contamination_reason"] = f"You un-flagged the question on line {qid}, so this answer counts again."
        out.append(u)
    return out
