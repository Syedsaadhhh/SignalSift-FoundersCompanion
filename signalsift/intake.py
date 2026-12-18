"""Friendly checks on a transcript before it is queued (T12). No AI."""
from __future__ import annotations

from typing import Any

from .preprocess import parse_transcript


def check_transcript(text: str) -> dict[str, Any]:
    t = (text or "").strip()
    if not t:
        return {"ok": False, "needs_confirmation": False,
                "message": "This file is empty. Paste or upload a transcript with at least one question and one answer."}
    parsed = parse_transcript(t)
    turns = parsed["turns"]
    speakers = {x.get("speaker") for x in turns}
    lines = [x for x in t.splitlines() if x.strip()]
    if not parsed.get("speaker_labels") and len(lines) >= 2:
        return {"ok": False, "needs_confirmation": False,
                "message": "We could not find speaker labels. Start each line with who is speaking, for example 'Interviewer:' and 'Participant:', then add it again."}
    if len(turns) < 2:
        return {"ok": False, "needs_confirmation": False,
                "message": "This transcript has only one line. Add at least one question and one answer, each on its own line with a speaker label (for example 'Interviewer:' and 'Participant:')."}
    if "interviewee" not in speakers or "interviewer" not in speakers or parsed.get("needs_confirmation"):
        return {"ok": True, "needs_confirmation": True, "parsed": parsed,
                "message": "We could not tell who asked the questions. Please confirm the interviewer below."}
    return {"ok": True, "needs_confirmation": False, "parsed": parsed, "message": ""}
