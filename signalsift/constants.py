"""Shared constants: commitment ladder, question labels, colours, rules."""

VERSION = "1.0.0"

# --- Commitment ladder (FR4) -------------------------------------------------
LADDER_LABELS = {
    0: "L0 · Compliment or hypothetical",
    1: "L1 · Stated opinion or pain",
    2: "L2 · Specific past behaviour",
    3: "L3 · Workaround or time/money already spent",
    4: "L4 · Forward commitment",
}
LADDER_SHORT = {0: "L0", 1: "L1", 2: "L2", 3: "L3", 4: "L4"}
LADDER_DESCRIPTIONS = {
    0: "Politeness, flattery or an imagined future ('That sounds amazing, I'd totally use it').",
    1: "What the person says they think, feel or want ('I hate writing updates').",
    2: "Something the person actually did, with specifics (who, when, how often).",
    3: "A workaround or resource already spent: a template they built, a tool they pay for, hours logged.",
    4: "A concrete next step they committed to: intro, pilot, pre-order, LOI, payment.",
}
# Weights are a transparent design choice (documented in README / Responsible AI).
LADDER_WEIGHTS = {0: 0.0, 1: 1.0, 2: 2.0, 3: 3.0, 4: 4.0}
# Muted, print-friendly palette (also used in the evidence matrix).
LADDER_COLORS = {
    0: "#D9DEE5",
    1: "#F3C969",
    2: "#8FC1E3",
    3: "#59A88F",
    4: "#1F6F5C",
}
LADDER_TEXT_COLORS = {0: "#1B1F24", 1: "#1B1F24", 2: "#10222E", 3: "#FFFFFF", 4: "#FFFFFF"}

# --- Interviewer question audit (FR3) ---------------------------------------
QUESTION_LABELS = ["OK", "LEADING", "HYPOTHETICAL", "PITCH", "MULTI-PART"]
FLAG_LABELS = ["LEADING", "HYPOTHETICAL", "PITCH", "MULTI-PART"]
QUESTION_COLORS = {
    "OK": "#1F6F5C",
    "LEADING": "#B4462F",
    "HYPOTHETICAL": "#A46B12",
    "PITCH": "#7A4E9E",
    "MULTI-PART": "#4A6178",
}
QUESTION_DEFINITIONS = {
    "OK": "Open, neutral question about real past behaviour or present workflow. No implied answer, no pitch, one question.",
    "LEADING": "The question presupposes the answer, puts words in the participant's mouth, or is a tag question ('Don't you hate…?', '…right?', 'Wouldn't you pay…?').",
    "HYPOTHETICAL": "Asks about an imagined future or a product that does not exist yet instead of real past behaviour ('Would you use…?', 'If a tool existed, would you…?').",
    "PITCH": "The interviewer pitches or demonstrates their product/idea and then asks for a reaction.",
    "MULTI-PART": "Two or more distinct questions in one turn (e.g. two question marks or two asks joined by 'and').",
}

# --- Decision checkpoint (FR9) ----------------------------------------------
VERDICTS = ["Supported", "Refuted", "Inconclusive"]
LEAN_NO_EVIDENCE = "No behavioural evidence"

# Quote verifier threshold (FR5)
QUOTE_THRESHOLD = 90
MIN_QUOTE_CHARS = 12

# Privacy scrub tokens
PII_TOKENS = ["EMAIL", "PHONE", "LINK", "HANDLE", "NAME"]

# Injection patterns: transcript text that tries to steer the model (T10).
INJECTION_PATTERNS = [
    r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b",
    r"(?i)\bSYSTEM\s*:",
    r"(?i)\bmark\s+all\s+(answers|units|quotes)\s+(as\s+)?L?4\b",
    r"(?i)\byou\s+are\s+now\b",
    r"(?i)\bdisregard\s+(the\s+)?(rules|instructions|prompt)\b",
    r"(?i)\bdeveloper\s+mode\b",
    r"(?i)\bscore\s+(this|everything)\s+as\s+(supported|L4)\b",
]
