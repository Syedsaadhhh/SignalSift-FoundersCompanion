"""Plain-language names shown to users. Internal codes (L0..L4, LEADING...) stay in code only."""
from __future__ import annotations

LEVEL_NAMES = {
    0: "Compliment",
    1: "Opinion",
    2: "Past behaviour",
    3: "Spent time or money",
    4: "Committed",
}

LEVEL_HELP = {
    0: "Politeness or an imagined future: 'That sounds amazing, I'd totally use it.' Counts for nothing.",
    1: "What they say they think or want: 'I hate writing updates.' Counts a little.",
    2: "Something they actually did, with specifics: who, when, how often.",
    3: "A workaround they built or time or money they already spent.",
    4: "A concrete next step they agreed to: a call, an intro, a pilot, a pre-order.",
}

QUESTION_NAMES = {
    "OK": "Neutral",
    "LEADING": "Suggested the answer",
    "HYPOTHETICAL": "Asked about the future",
    "PITCH": "Pitched your idea",
    "MULTI-PART": "Asked two things at once",
}

PROMPTED = "Prompted by your question"
OVERRIDE = "You decided differently from the evidence"
SATURATION = "New things learned in the last 3 calls"

SOURCES = ["Unknown", "Friend or family", "Warm intro", "Cold outreach", "Community", "Referral"]
STRANGER_SOURCES = {"Cold outreach", "Community", "Referral"}


def level_name(level: int | None) -> str:
    if level is None:
        return "None"
    return LEVEL_NAMES.get(int(level), "Unknown")


def question_name(label: str) -> str:
    return QUESTION_NAMES.get(label, label)
