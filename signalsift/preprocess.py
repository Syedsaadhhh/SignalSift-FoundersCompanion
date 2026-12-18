"""Deterministic pre-processor: transcript parsing, speaker roles, PII scrub, hypothesis parsing.

No AI is used anywhere in this module (05 §3). Everything here is unit-tested.
"""
from __future__ import annotations

import io
import re
from typing import Any

from .constants import INJECTION_PATTERNS, PII_TOKENS

# Labels that are formatting words, not speakers
_NON_SPEAKERS = {
    "note", "notes", "source", "sources", "url", "link", "links", "hypothesis", "hypotheses",
    "segment", "title", "warning", "summary", "context", "about", "date", "time", "topic",
    "provenance", "consent", "duration", "interview", "participant profile", "tags", "tag",
    "tldr", "tl;dr", "disclaimer", "language", "filename", "file", "person", "participant profile", "role", "company",
}

_LABEL_LINE_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\[(?P<bname>[^\]]{1,40})\]|(?P<name>[^:：\[\]]{1,40}?))\s*(?:\([^)]{0,48}\))?\s*[:：]\s*(?P<text>.*)$"
)
_VTT_VOICE_RE = re.compile(r"^\s*<v(?:\.[^\s>]+)?\s+([^>]+)>(.*?)(?:</v>)?\s*$")
_TS_PREFIX_RE = re.compile(r"^\s*(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?\s+")

_INTERVIEWER_HINTS = {"interviewer", "host", "moderator", "questioner", "researcher", "q", "me", "founder", "us", "author"}
_INTERVIEWEE_HINTS = {
    "interviewee", "participant", "respondent", "customer", "guest", "a", "them", "user",
    "founder", "cofounder", "co-founder", "p", "speaker 2", "speaker b", "person", "prospect",
}
_QUESTION_STARTS = re.compile(
    r"(?i)^\s*(how|what|why|when|who|where|which|tell me|walk me|describe|can you|could you|"
    r"do you|did you|have you|has |are you|were you|is |was |would you|will you|if |"
    r"imagine|suppose|let'?s talk|talk me)"
)

# ---------------------------------------------------------------- text loading

def extract_text_from_bytes(data: bytes, filename: str = "") -> str:
    """Decode .txt/.md/.vtt or .docx bytes to plain text."""
    name = (filename or "").lower()
    if name.endswith(".docx"):
        try:
            import docx  # python-docx

            doc = docx.Document(io.BytesIO(data))
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception as exc:  # pragma: no cover - corrupt upload
            raise ValueError(f"Could not read .docx file: {exc}") from exc
    text = data.decode("utf-8", errors="replace")
    if name.endswith(".vtt") or text.lstrip().startswith("WEBVTT"):
        return _vtt_to_text(text)
    return text


def _vtt_to_text(text: str) -> str:
    lines_out: list[str] = []
    current_speaker: str | None = None
    current_text: list[str] = []
    block_skip = False
    raw_lines = text.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(raw_lines):
        line = raw_lines[i].strip()
        if i == 0 and line.upper().startswith("WEBVTT"):
            i += 1
            continue
        if line.startswith(("NOTE", "STYLE", "REGION")):
            block_skip = True
            i += 1
            continue
        if "-->" in line:
            block_skip = False
            # Timestamp cue; text follows on next lines (or inline for short VTT)
            if i + 1 < len(raw_lines) and "-->" not in raw_lines[i + 1]:
                i += 1
            else:
                i += 1
            continue
        if not line:
            if current_text:
                lines_out.append(_flush_vtt(current_speaker, current_text))
                current_speaker, current_text = None, []
            i += 1
            continue
        if block_skip:
            i += 1
            continue
        if line.isdigit():  # cue number
            i += 1
            continue
        m = _VTT_VOICE_RE.match(line)
        if m:
            if current_text:
                lines_out.append(_flush_vtt(current_speaker, current_text))
                current_speaker, current_text = None, []
            current_speaker = m.group(1).strip()
            current_text.append(re.sub(r"<[^>]+>", "", m.group(2)).strip())
        else:
            if current_speaker is not None and current_text:
                lines_out.append(_flush_vtt(current_speaker, current_text))
                current_text = []
            current_speaker = None
            current_text.append(re.sub(r"<[^>]+>", "", line).strip())
        i += 1
    if current_text:
        lines_out.append(_flush_vtt(current_speaker, current_text))
    return "\n".join(x for x in lines_out if x)


def _flush_vtt(speaker: str | None, chunks: list[str]) -> str:
    body = " ".join(c for c in chunks if c).strip()
    return f"{speaker}: {body}" if speaker and body else body


# ---------------------------------------------------------------- parsing

def _clean_label(name: str) -> str:
    name = re.sub(r"^\s*(?:\[|\*\*|__)+|(?:\]|\*\*|__)+\s*$", "", name or "")
    name = _TS_PREFIX_RE.sub("", name)
    name = re.sub(r"\s+", " ", name).strip(" -–—:：*_")
    return name


def parse_transcript(text: str) -> dict[str, Any]:
    """Parse raw transcript text into speaker turns.

    Returns {"turns": [...], "preamble": str, "speaker_labels": [...], "warnings": [...]}.
    Turn ids are 1-based within the interview.
    """
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    raw_turns: list[dict[str, Any]] = []
    preamble_lines: list[str] = []
    warnings: list[str] = []
    current: dict[str, Any] | None = None
    saw_label = False

    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    # A transcript is usually one block of "Name: text" lines, or blocks separated by blank lines.
    lines = text.split("\n")
    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            if current is not None:
                raw_turns.append(current)
                current = None
            continue
        m = _LABEL_LINE_RE.match(stripped)
        candidate = _clean_label(m.group("name") or m.group("bname") or "") if m else ""
        looks_like_label = bool(
            m and candidate and len(candidate) <= 32 and candidate.lower() not in _NON_SPEAKERS
            and not candidate.lower().startswith(("http", "www"))
            and (candidate.lower() in _INTERVIEWER_HINTS | _INTERVIEWEE_HINTS
                 or re.match(r"^(speaker\s*[a-z0-9]+|s\d+|person\s*\d+|p\d+|i\d+|participant\s*\w+)$", candidate.lower())
                 or re.match(r"^[A-Z][A-Za-z.'\-]*(?:\s+[A-Z][A-Za-z.'\-]*){0,2}$", candidate))
        )
        if looks_like_label:
            saw_label = True
            if current is not None:
                raw_turns.append(current)
            body = (m.group("text") or "").strip()
            current = {"speaker_label": candidate, "text": body}
        else:
            if current is None:
                # continuation of preamble or an unlabeled paragraph
                if raw_turns:
                    # start a label-less turn for blank-line separated paragraphs
                    current = {"speaker_label": "", "text": stripped}
                else:
                    preamble_lines.append(stripped)
            else:
                current["text"] = (current["text"] + " " + stripped).strip()
    if current is not None:
        raw_turns.append(current)

    # Remove empty turns / preamble
    raw_turns = [t for t in raw_turns if t["text"].strip()]

    if not saw_label:
        # Unlabeled transcript: one turn per paragraph; infer roles from question marks later.
        paras = [re.sub(r"\s+", " ", b).strip() for b in blocks if b.strip()]
        raw_turns = [{"speaker_label": "", "text": p} for p in paras]
        warnings.append("No speaker labels found — roles inferred from question marks. Please confirm.")
    else:
        # If a blank-line separated paragraph without "Name:" appeared, it became an empty-label turn.
        empty = [t for t in raw_turns if not t["speaker_label"]]
        if empty:
            warnings.append(f"{len(empty)} turn(s) had no speaker label and were attached to the previous label where possible.")

    turns: list[dict[str, Any]] = []
    for idx, t in enumerate(raw_turns, start=1):
        turns.append({
            "turn_id": idx,
            "turn_index": idx,
            "speaker": "unknown",
            "speaker_label": t["speaker_label"],
            "text": re.sub(r"\s+", " ", t["text"]).strip(),
        })
    parse_info = infer_roles(turns, saw_label=saw_label)
    for t in turns:
        t["speaker"] = parse_info["roles"].get(t["speaker_label"], "unknown")
    return {
        "turns": turns,
        "preamble": "\n".join(preamble_lines).strip(),
        "speaker_labels": parse_info["labels"],
        "roles": parse_info["roles"],
        "needs_confirmation": parse_info["needs_confirmation"],
        "default_interviewer_label": parse_info.get("default_interviewer_label"),
        "role_reason": parse_info["reason"],
        "warnings": warnings + (parse_info.get("warnings") or []),
    }


def _looks_like_question(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if "?" in t:
        return True
    return bool(_QUESTION_STARTS.search(t))


def is_question_turn(turn: dict[str, Any]) -> bool:
    return turn.get("speaker") == "interviewer" and _looks_like_question(turn.get("text", ""))


def infer_roles(turns: list[dict[str, Any]], saw_label: bool = True) -> dict[str, Any]:
    """Infer which speaker label is the interviewer. Deterministic, conservative."""
    labels: list[str] = []
    for t in turns:
        lbl = t.get("speaker_label") or ""
        if lbl not in labels:
            labels.append(lbl)
    labels = [l for l in labels if l]
    warnings: list[str] = []

    if not labels:
        # No labels at all: classify each turn by question-mark heuristic.
        roles: dict[str, str] = {}
        for t in turns:
            t["speaker"] = "interviewer" if _looks_like_question(t["text"]) else "interviewee"
        return {
            "labels": [], "roles": roles, "needs_confirmation": True,
            "default_interviewer_label": None,
            "reason": "Unlabeled transcript: question turns treated as interviewer, others as interviewee.",
            "warnings": warnings,
        }

    explicit_int: list[str] = []
    explicit_ee: list[str] = []
    for lbl in labels:
        low = lbl.lower().strip()
        if low in ("interviewer", "host", "moderator", "questioner", "researcher", "q", "me", "us", "author"):
            explicit_int.append(lbl)
        elif low in ("interviewee", "participant", "respondent", "customer", "guest", "a", "them", "user", "p", "prospect"):
            explicit_ee.append(lbl)
        elif low.startswith(("interviewer", "participant", "respondent")):
            explicit_int.append(lbl) if low.startswith("interviewer") else explicit_ee.append(lbl)

    def q_share(lbl: str) -> tuple[int, int]:
        ts = [t for t in turns if t.get("speaker_label") == lbl]
        q = sum(1 for t in ts if _looks_like_question(t["text"]))
        return q, len(ts)

    if len(labels) == 1:
        # Only one labelled speaker. Decide per-turn heuristic and ask for confirmation.
        roles = {labels[0]: "unknown"}
        for t in turns:
            t["speaker"] = "interviewer" if _looks_like_question(t["text"]) else "interviewee"
        return {
            "labels": labels, "roles": roles, "needs_confirmation": True,
            "default_interviewer_label": labels[0],
            "reason": "Only one speaker label found — roles inferred per turn from question marks.",
            "warnings": ["Only one speaker label found; please confirm who is speaking."],
        }

    if explicit_int and explicit_ee:
        interviewer = explicit_int[0]
        needs_conf = False
        reason = f"Explicit labels: interviewer '{interviewer}', participant(s) {', '.join(explicit_ee)}."
    elif explicit_int and not explicit_ee:
        interviewer = explicit_int[0]
        # "founder" is ambiguous if it is the only hint: decide by question share
        if interviewer.lower() == "founder":
            others = [l for l in labels if l != interviewer]
            qi, _ = q_share(interviewer)
            qo = max(q_share(o)[0] for o in others)
            if qo > qi:
                interviewer = max(others, key=lambda o: q_share(o)[0])
        needs_conf = False
        reason = f"Explicit interviewer label: {interviewer}."
    elif explicit_ee and not explicit_int:
        ee = explicit_ee[0]
        others = [l for l in labels if l != ee]
        interviewer = max(others, key=lambda o: q_share(o)[0])
        needs_conf = False
        reason = f"Explicit participant label '{ee}' → interviewer is '{interviewer}'."
    else:
        # Arbitrary names: whoever asks more questions is the interviewer.
        scored = sorted(labels, key=lambda l: (q_share(l)[0], -labels.index(l)), reverse=True)
        interviewer = scored[0]
        needs_conf = True
        reason = f"Guessed interviewer from question count: '{interviewer}'."
        warnings.append(f"Speaker roles inferred (interviewer: '{interviewer}'). Confirm on the Upload screen.")

    roles = {lbl: ("interviewer" if lbl == interviewer else "interviewee") for lbl in labels}
    return {
        "labels": labels, "roles": roles, "needs_confirmation": needs_conf,
        "default_interviewer_label": interviewer, "reason": reason, "warnings": warnings,
    }


def apply_roles(turns: list[dict[str, Any]], interviewer_label: str) -> list[dict[str, Any]]:
    """Re-assign roles given the founder's confirmation of who the interviewer is."""
    labels = []
    for t in turns:
        lbl = t.get("speaker_label") or ""
        if lbl and lbl not in labels:
            labels.append(lbl)
    if not labels:
        for t in turns:
            t["speaker"] = "interviewer" if _looks_like_question(t["text"]) else "interviewee"
        return turns
    for t in turns:
        lbl = t.get("speaker_label") or ""
        if interviewer_label in labels:
            t["speaker"] = "interviewer" if lbl == interviewer_label else "interviewee"
        else:
            t["speaker"] = "interviewer" if _looks_like_question(t["text"]) else "interviewee"
    return turns


# ---------------------------------------------------------------- PII scrub (NF5)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
_HANDLE_RE = re.compile(r"(?<![\w.])@[A-Za-z0-9_]{2,}")
_NAME_RE = re.compile(
    r"(?i)\b(my name is|i'm|i am|this is|name's|call me)\s+([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20})?)"
)
_PHONE_CAND_RE = re.compile(r"(?<![\w$])(\+?\d[\d\s().\-]{7,18}\d)(?![\w%])")


def _scrub_phone(match: re.Match) -> str:
    s = match.group(1)
    digits = re.sub(r"\D", "", s)
    if 9 <= len(digits) <= 15 and not re.match(r"^(19|20)\d{2}[-/.]", s):
        return "[PHONE]"
    return s


def scrub_text(text: str) -> tuple[str, dict[str, int]]:
    """Replace emails, phones, URLs, @handles and explicit name introductions with tokens."""
    counts = {k: 0 for k in PII_TOKENS}
    out = text
    out, n = _URL_RE.subn("[LINK]", out)
    counts["LINK"] += n
    out, n = _EMAIL_RE.subn("[EMAIL]", out)
    counts["EMAIL"] += n
    out, n = _HANDLE_RE.subn("[HANDLE]", out)
    counts["HANDLE"] += n

    def _name_sub(m: re.Match) -> str:
        # Keep the lead-in ("I'm") but drop the capitalised name; avoid scrubbing "I'm Building" mid-sentence? It's capitalised only if typed so.
        counts["NAME"] += 1
        return f"{m.group(1)} [NAME]"

    out = _NAME_RE.sub(_name_sub, out)
    out = _PHONE_CAND_RE.sub(_scrub_phone, out)
    # Count phones actually replaced
    counts["PHONE"] = out.count("[PHONE]")
    return out, counts


def scrub_turns(turns: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    totals = {k: 0 for k in PII_TOKENS}
    scrubbed: list[dict[str, Any]] = []
    for t in turns:
        new_text, c = scrub_text(t["text"])
        for k in totals:
            totals[k] += c.get(k, 0)
        nt = dict(t)
        nt["text"] = new_text
        # Pseudonymise non-role speaker labels (real first names) before any API call
        lbl = nt.get("speaker_label") or ""
        low = lbl.lower().strip()
        if lbl and low not in ("interviewer", "interviewee", "participant", "host", "guest", "respondent", "customer", "q", "a"):
            nt["speaker_label_private"] = lbl
            nt["speaker_label"] = "Interviewer" if nt.get("speaker") == "interviewer" else ("Participant" if nt.get("speaker") == "interviewee" else "Speaker")
        scrubbed.append(nt)
    return scrubbed, totals


def detect_injection_turns(turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find turns containing prompt-injection style text (T10). Such text is never evidence."""
    hits: list[dict[str, Any]] = []
    for t in turns:
        for pat in INJECTION_PATTERNS:
            if re.search(pat, t.get("text", "")):
                hits.append({"turn_id": t["turn_id"], "pattern": pat, "excerpt": t["text"][:160]})
                break
    return hits


# ---------------------------------------------------------------- hypotheses

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "have", "has", "had", "are", "was", "were", "will",
    "would", "could", "should", "their", "there", "they", "them", "than", "then", "when", "what",
    "who", "how", "why", "from", "into", "about", "more", "most", "some", "any", "all", "not",
    "but", "you", "your", "our", "we", "us", "it", "its", "is", "be", "been", "being", "do", "does",
    "did", "of", "to", "in", "on", "at", "by", "or", "an", "as", "if", "can", "may", "might",
    "founders", "founder", "seed", "preseed", "pre", "stage", "early", "month", "monthly",
}


def keywords_for(text: str, limit: int = 10) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    out: list[str] = []
    for w in words:
        w = w.strip("-")
        if w in _STOPWORDS or len(w) < 4:
            continue
        stem = w
        for suf in ("ing", "ers", "ies", "ies", "es", "s", "ed"):
            if stem.endswith(suf) and len(stem) - len(suf) >= 4:
                stem = stem[: -len(suf)]
                break
        if stem not in out:
            out.append(stem)
        if len(out) >= limit:
            break
    return out


def parse_hypotheses(text: str | list[str]) -> list[dict[str, Any]]:
    """Turn one-hypothesis-per-line text (or list) into H1..Hn dicts."""
    if isinstance(text, str):
        lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", ln).strip() for ln in text.split("\n")]
        lines = [ln for ln in lines if ln and not ln.startswith("#")]
    else:
        lines = [str(x).strip() for x in text if str(x).strip()]
    hyps = []
    for i, ln in enumerate(lines, start=1):
        hyps.append({"id": f"H{i}", "text": ln, "keywords": keywords_for(ln)})
    return hyps
