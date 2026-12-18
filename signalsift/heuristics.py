"""Rule-based fallback for every AI step (degraded mode, NF4 + T2).

Used when no API key is configured, when providers fail, or when the user picks
"Offline heuristics". Quality is lower than the LLM path and is labelled as such in the UI.
"""
from __future__ import annotations

import re
from typing import Any

from .constants import LADDER_SHORT
from .preprocess import is_question_turn

# ---------------------------------------------------------------- question audit

_MULTI_SPLIT_RE = re.compile(
    r"(?i)\b(?:and also|plus|and)\s+(?=(?:how|what|why|when|who|where|would|do|did|have|can|could|is|are)\b)"
)
_Q_START_RE = re.compile(r"(?i)^\s*(how|what|why|when|who|where|would|do|did|have|can|could|is|are|if|so)\b")

_PITCH_RE = re.compile(
    r"(?i)(\bwe'?re building\b|\bwe are building\b|\bour (product|tool|app|platform|startup)\b|"
    r"\blet me show you\b|\bi'?m building\b|\bimagine (a|an) (tool|app|product|platform)\b|"
    r"\bwhat we do is\b|\bwe'?ve built\b|\bwe have built\b|\bi'?ve built a tool\b|"
    r"\bwouldn'?t it be (great|amazing|nice) if\b|\bwe'?re making\b|\bi'?m working on a tool\b|"
    r"\bif you had a tool like (ours|this)\b)"
)

_LEADING_RE = re.compile(
    r"(?i)(\bwouldn'?t you\b|\bdon'?t you\b|\bisn'?t it\b|\baren'?t you\b|\bdon'?t you agree\b|"
    r"\bwould you agree\b|\byou'?d (probably|definitely|totally|surely)\b|\byou probably\b|"
    r"\bsurely you\b|\bmost founders (hate|struggle|spend|want|need)\b|\byou hate\b|"
    r"\byou'?d hate\b|\bi bet you\b|\bi'?m guessing you\b|\byou mentioned\b.*\bright\s*\?|"
    r"\bhow much would you (pay|spend)\b|\bhow much do you think (founders|people|you) would pay\b|"
    r"\bthat'?s (annoying|painful|frustrating),? right\s*\?|"
    r"\bdoes that (make sense|sound about right)\b|\byou know what i mean\b|"
    r",\s*(right|correct|yeah|huh|no)\s*\?\s*$|\bisn'?t that\b|\bwouldn'?t it be better\b|"
    r"\bwould you say\b|\bhow painful is it\b|\bhow much do you hate\b|\bhow frustrated are you\b)"
)

_HYPOTHETICAL_RE = re.compile(
    r"(?i)(^\s*(what if|if we|if someone|if a tool|if you had|if you could|if it|imagine|suppose|hypothetically)\b|"
    r"\bwould you (use|buy|pay|try|subscribe|want|need|switch|recommend|sign)\b|"
    r"\bso you'?d\b|\byou would recommend\b|"
    r"\bwould (a tool|something|this|that|it) (help|save|be useful)\b|"
    r"\bcould you see yourself\b|\bmight you\b|\bdo you think you would\b|\bdo you think you'?d\b|"
    r"\bif i (gave|built|offered|showed|made)\b|\bif a tool (existed|existed that|did)\b|"
    r"\bhow likely (are you|would you be) to\b|\bif you had access to\b|\bwould it be useful if\b)"
)

_OK_REWRITE = ""


def _split_questions(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=\?)\s+", text) if p.strip()]
    return [p for p in parts if "?" in p or re.match(r"(?i)^(and|what about|how about)\b", p)]


def classify_question(text: str) -> dict[str, str]:
    """Classify one interviewer question. Order matters: multi-part > pitch > leading > hypothetical > OK."""
    t = (text or "").strip()
    qmarks = t.count("?")
    sub_qs = _split_questions(t)
    multi_clause = False
    if qmarks >= 1:
        parts = _MULTI_SPLIT_RE.split(t)
        if len(parts) >= 2 and _Q_START_RE.match(parts[1]):
            multi_clause = True
    if qmarks >= 2 or (qmarks >= 1 and len(sub_qs) >= 2) or (qmarks >= 1 and _MULTI_SPLIT_RE.search(t) and "?" in t[t.find("?") + 1:]) or multi_clause:
        return {
            "label": "MULTI-PART",
            "reason": "More than one question in a single turn; the answer to one part biases the other.",
            "rewrite": "Ask one question at a time. Start with: '" + _first_clause(t) + "?'",
        }
    if not qmarks and not _Q_START_RE.match(t):
        # not a question (should be filtered upstream); keep OK
        pass
    if _PITCH_RE.search(t):
        return {
            "label": "PITCH",
            "reason": "The interviewer describes or pitches their own product before asking for a reaction.",
            "rewrite": "Drop the pitch. Ask about the last real time they handled this without mentioning your product.",
        }
    if _LEADING_RE.search(t):
        return {
            "label": "LEADING",
            "reason": "The wording implies the expected answer or puts the founder's words in the participant's mouth.",
            "rewrite": "Neutral rewrite: 'Tell me what actually happened the last time this came up.'",
        }
    if _HYPOTHETICAL_RE.search(t):
        return {
            "label": "HYPOTHETICAL",
            "reason": "Asks about an imagined future/product instead of what the participant actually did.",
            "rewrite": "Replace with a past-behaviour question: 'What did you do the last time you needed to [task]?'",
        }
    return {"label": "OK", "reason": "Open question about real behaviour or workflow.", "rewrite": ""}


def _first_clause(text: str) -> str:
    m = re.search(r"([^.?!]+)\?", text)
    if not m:
        return text.rstrip("?")
    clause = m.group(1).strip()
    # keep the first ~10 words
    words = clause.split()
    return " ".join(words[:10])


def audit_turns(turns: list[dict[str, Any]], interview_id: str) -> list[dict[str, Any]]:
    audits: list[dict[str, Any]] = []
    for t in turns:
        if t.get("speaker") != "interviewer":
            continue
        if not is_question_turn(t):
            continue
        res = classify_question(t["text"])
        audits.append({
            "interview_id": interview_id,
            "turn_id": t["turn_id"],
            "text": t["text"],
            "label": res["label"],
            "reason": res["reason"],
            "rewrite": res["rewrite"],
            "source": "heuristic",
            "human_unflagged": False,
        })
    return audits


# ---------------------------------------------------------------- evidence extraction

_L4_RE = re.compile(
    r"(?i)\b(i'?ll (try|test|pay|buy|pre-?order|sign up|sign|intro you|introduce|share|pilot|run a pilot|give (it|you) a (try|test)|be your first)|"
    r"i will (try|test|pay|buy|pre-?order|pilot|intro you)|happy to (try|test|pilot|be your first|intro you|hop on|jump on)|"
    r"count me in|i'?m in for|send me the (beta|link|pilot|contract|loi)|let'?s (pilot|do a pilot|try it|do it)|"
    r"put me down|sign me up|where do i pay|i'?d like to (pilot|pre-?order|be a design partner)|"
    r"i can (intro you|introduce you) to|let'?s set up a (pilot|trial))\b"
)
_L3_RE = re.compile(
    r"(?i)(\b(i|we) (spent|spend|took|take|takes|wasted|block(ed)?) .{0,40}\b(hours?|hrs?|minutes?|mins?|days?)\b|"
    r"\b(i|we) (built|made|created|bought|paid for|pay for|pay|hired|subscribed to|use|used)\b.{0,60}\b(template|spreadsheet|notion|excel|google sheet|tool|accountant|bookkeeper|service|contractor|app|software|dashboard|system|workaround|fiverr|upwork)\b|"
    r"\b(i|we) pay\b|\bwe'?ve paid\b|\b\$ ?\d[\d,]*|\b\d+ ?(usd|eur|dollars|euros) (a|per) (month|year)\b|"
    r"\b(i|we) (spend|spent) \$|\bbuilt (a|my|our) (own )?(template|spreadsheet|notion|tool)\b|"
    r"\b(takes?|took) (me|us) .{0,25}\b(hours?|hrs?|minutes?|mins?)\b|"
    r"\b(export|copy|paste)\b.{0,50}\b(spreadsheet|dashboard|into one)\b|"
    r"\b(subscribe|subscribed|subscription) to\b|\bwe use (a|an) (tool|accountant|bookkeeper|service)\b)"
)
_L2_RE = re.compile(
    r"(?i)(\b(last|this|past|previous) (month|week|quarter|year|time|monday|tuesday|wednesday|thursday|friday|spring|summer|winter|autumn)\b|"
    r"\b(yesterday|recently|a few weeks ago|a month ago|two weeks ago|last time)\b|"
    r"\b(every|once a|each) (month|week|quarter|year)\b|\b(monthly|weekly|quarterly)\b.{0,30}\b(i |we )?(send|write|draft|put|spend|take|takes|do|update|share)\b|"
    r"\b(i|we) (usually|normally|always|typically|often) (send|write|draft|put|spend|take|do|update|share|use)\b|"
    r"\b(i|we) (send|sent|write|wrote|draft|drafted|put together|update|updated|share|shared|prepare|prepared|pull|pulled|skip|skipped)\b|"
    r"\b(i|we) (do|did) (it|this|that) (myself|ourselves|manually|by hand)\b|"
    r"\b(don'?t|do not|never) (send|write|draft)\b.{0,40}\b(month|week|between)\b|"
    r"\b(shouldn'?t|doesn'?t|don'?t) take (longer|more) than\b|"
    r"\b(it|that) (takes?|took) (me|us) .{0,25}\b(hours?|minutes?|days?)\b)"
)
_L0_RE = re.compile(
    r"(?i)(\b(sounds?|looks?|seems?) (amazing|great|good|cool|awesome|interesting|nice|helpful|useful|promising)\b|"
    r"\bthat'?s (a )?(great|good|cool|awesome|amazing|brilliant|interesting) (idea|tool|product|thing|concept)\b|"
    r"\b(i'?d|i would) (totally|definitely|really|probably|surely)? ?(use|buy|pay|try|subscribe|want|love|sign up)\b|"
    r"\b(i'?d|i would) love (that|it|to try|to use)\b|\bi wish (there was|someone|a tool|this existed)\b|"
    r"\bif (a tool|it|something|you) (existed|built|made|launched|was)\b|\bvery (useful|helpful|interesting|promising)\b|"
    r"\bthat would be (great|amazing|helpful|useful|nice)\b|\bof course i'?d\b|\bdefinitely (use|buy|pay)\b|"
    r"\bif it were faster\b|\bi'?d tell any founder\b)"
)
_L1_RE = re.compile(
    r"(?i)(\b(i|we) (hate|dislike|love|think|feel|believe|wish|want|need|prefer|don'?t like|do not like)\b|"
    r"\b(it'?s|it is|its) (annoying|painful|frustrating|hard|a pain|tedious|time-consuming|a hassle|not fun|boring|difficult)\b|"
    r"\b(painful|frustrating|annoying|tedious|hate|struggle|waste of time|don'?t mind|doesn'?t bother me|not a big deal)\b)"
)
_NEG_RE = re.compile(r"(?i)\b(not|don'?t|doesn'?t|never|no|nobody|nothing|hardly|rarely|isn'?t|aren'?t|won'?t|wouldn'?t|didn'?t)\b")

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_SPLIT_RE.split(text.strip()) if p.strip()]
    out: list[str] = []
    for p in parts:
        # split overly long run-on sentences on " and " only if > 60 words? Keep exact substrings.
        out.append(p)
    return out


def grade_sentence(sentence: str) -> tuple[int, str] | None:
    """Return (ladder, cue_reason) if the sentence carries evidence, else None."""
    s = sentence.strip()
    if len(s) < 10 or s.endswith("?"):
        return None
    if _L4_RE.search(s):
        return 4, "explicit forward commitment"
    if _L3_RE.search(s):
        return 3, "workaround or time/money already spent"
    if _L2_RE.search(s):
        return 2, "specific past behaviour"
    if _L0_RE.search(s):
        return 0, "compliment or hypothetical"
    if _L1_RE.search(s):
        return 1, "stated opinion or pain"
    return None


# Deterministic ladder calibration (applied to LLM-proposed grades).
# The LLM proposes a ladder level; these rules keep the L2/L3 boundary stable
# across runs: quantified time/money already spent or a workaround already built
# is L3; polite yeses / hypotheticals without past behaviour are capped at L0/L1.
_L3_HARD_RE = re.compile(
    r"(?i)(\b(?:spend|spent|spends|took|takes|take|taking|block|blocks|blocked|wasted|waste)\b.{0,45}"
    r"(?:\d+(?:\.\d+)?\s*[- ]?\s*(?:hours?|hrs?|minutes?|mins?|days?)\b|"
    r"\b(?:an?|one|two|three|four|five|six|seven|eight)\s+(?:hour|afternoon|morning|day)s?\b|"
    r"\bwhole\s+(?:sunday|saturday|afternoon|day|weekend)\b)|\bwhole\s+(?:sunday|saturday|afternoon|day|weekend)\b|"
    r"\b(spent|spend|spends)\b.{0,30}\$\s?\d|\b(?:pay|paid|pays)\b.{0,25}\$\s?\d|"
    r"\bpay\s+(?:an?|our|my|about|around)?\s*(?:accountant|bookkeeper|freelancer|contractor|agency|service|subscription)\b|"
    r"\$\s?\d[\d,]*\s*(?:a|per|each)\s*(?:month|year|week)\b|"
    r"\b(?:built|made|created|bought|hired|set up|subscribed to|building)\b.{0,45}"
    r"\b(?:template|checklist|spreadsheet|deck|notion|excel|google (?:doc|sheet|slides)|system|accountant|bookkeeper|freelancer|service|software|tool)\b|"
    r"\b(?:template|checklist|spreadsheet|deck|notion|excel|system|workaround)\b.{0,40}\b(?:i|we)\s+(?:built|made|created|hired)\b|"
    r"\b(?:already\s+)?(?:have|has|got)\s+(?:an?|our|my|the)?\s*(?:accountant|bookkeeper|template|spreadsheet|checklist|subscription|paid tool)\b|"
    r"\b(?:i|we)\s+use\s+(?:[A-Z][A-Za-z0-9.-]+|(?:a|an|the|our|my)\s+(?:tool|software|platform|service|subscription|accountant|bookkeeper|template|spreadsheet|app))\b)"
)
_PAST_BEHAVIOUR_RE = re.compile(
    r"(?i)(\b(?:last|this|past|previous)\s+(?:month|week|quarter|year|time|monday|tuesday|wednesday|thursday|friday)\b|"
    r"\b(?:yesterday|recently|last time|every month|every week|every quarter|each month|once a month|twice a month)\b|"
    r"\b(?:i|we)\s+(?:send|sent|write|wrote|draft|drafted|spend|spent|pull|pulled|use|used|built|made|pay|paid|skip|skipped|take|took|block|blocked|track|tracked|gather|gathered|export|exported|paste|pasted|copy|copied)\b|"
    r"\b(?:it|that|this)\s+(?:takes?|took)\s+(?:me|us|about|around|\d)|"
    r"\b(?:i'?m|we'?re|i am|we are)\s+(?:paying|using|spending)\b)"
)


def calibrate_ladder(quote: str, proposed: int) -> tuple[int, str]:
    """Return (calibrated_ladder, note). The note is '' when the proposal is kept."""
    q = (quote or "").strip()
    p = int(max(0, min(4, proposed)))
    has_l3 = bool(_L3_HARD_RE.search(q))
    has_past = bool(_PAST_BEHAVIOUR_RE.search(q))

    # L4 needs explicit commitment language; there is no higher level to drift to.
    if p >= 4:
        if _L4_RE.search(q):
            return 4, ""
        return (3 if has_l3 else (2 if has_past else 1)), "L4 requires an explicit concrete commitment (calibrated)"

    if p in (2, 3):
        if not has_past and not has_l3:
            if _L0_RE.search(q):
                return 0, "compliment or hypothetical with no past behaviour (calibrated)"
            if _L1_RE.search(q):
                return 1, "stated opinion with no past-behaviour detail (calibrated)"
        if has_l3 and p < 3:
            return 3, "time/money already spent or workaround already built (calibrated)"
        if p >= 3 and not has_l3 and has_past:
            return 2, "specific past behaviour without resource spent (calibrated)"
        return p, ""
    return p, ""


def derive_code(text: str) -> str:
    """Short theme code for saturation counting (deterministic fallback)."""
    t = text.lower()
    rules = [
        ("willingness to pay", r"would pay|pay for|price|\$ ?\d|per month|subscription|paid"),
        ("polite interest", r"sounds (amazing|great|good|cool)|would (totally|definitely)? ?(use|buy|try)|love (that|it)|i'?d (totally|definitely)|great idea|interesting"),
        ("time spent", r"hours?|hrs?|minutes?|mins?|spent|takes? me|took me|waste of time"),
        ("workaround / template", r"template|spreadsheet|notion|excel|google sheet|built (a|my|own)|dashboard|workaround"),
        ("metrics gathering", r"metrics|numbers|gather|pulling|stripe|quickbooks|revenue|burn|dashboard"),
        ("cadence", r"every month|monthly|once a month|weekly|quarterly|send (it|them|updates)|cadence"),
        ("investor expectations", r"investor(s)? (ask|want|expect|need|care)|board|expectations"),
        ("motivation", r"nothing to report|not much to say|motivation|worthwhile|no news|boring update"),
        ("paid tool used", r"paid|subscribed|subscription|hired|accountant|bookkeeper|fiverr|upwork"),
        ("format / consistency", r"format|consistent|consistency|messy|ad-?hoc|template"),
    ]
    for code, pat in rules:
        if re.search(pat, t):
            return code
    return "other"


def _is_contradiction_cue(sentence: str, hypothesis: dict[str, Any]) -> bool:
    for pat in hypothesis.get("contradiction_cues", []) or []:
        try:
            if re.search(pat, sentence, flags=re.I):
                return True
        except re.error:
            continue
    return False


def extract_units_heuristic(interview_id: str, turns: list[dict[str, Any]], max_units: int = 7) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for t in turns:
        if t.get("speaker") != "interviewee":
            continue
        for s in split_sentences(t["text"]):
            g = grade_sentence(s)
            if g is None:
                continue
            ladder, why = g
            candidates.append({
                "interview_id": interview_id,
                "turn_id": t["turn_id"],
                "speaker": "interviewee",
                "quote": s,
                "ladder": ladder,
                "code": derive_code(s),
                "rationale": f"Rule-based cue: {why}.",
                "confidence": 0.5,
                "source": "heuristic",
            })
    # Keep the strongest evidence sentences first, preserving reading order
    candidates.sort(key=lambda u: (-u["ladder"], -len(u["quote"])))
    picked = candidates[:max_units]
    picked.sort(key=lambda u: (u["turn_id"],))
    for i, u in enumerate(picked, start=1):
        u["unit_id"] = f"{interview_id}-U{i}"
    return picked


def map_units_heuristic(units: list[dict[str, Any]], hypotheses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Very conservative keyword mapping. Sets hypothesis_id/relation on each unit."""
    hyps = []
    for h in hypotheses:
        kws = h.get("keywords") or []
        hyps.append((h, [k.lower() for k in kws]))
    for u in units:
        text = f"{u.get('quote', '')} {u.get('code', '')}".lower()
        best = None
        best_score = 0.0
        relation = "unrelated"
        for h, kws in hyps:
            contra = _is_contradiction_cue(u.get("quote", ""), h)
            hits = 0
            for k in kws:
                if len(k) >= 4 and k in text:
                    hits += 1
            # phrase cues declared on the hypothesis (domain lexicon) count stronger
            phrase_hit = False
            for pat in h.get("support_cues", []) or []:
                try:
                    if re.search(pat, u.get("quote", ""), flags=re.I):
                        phrase_hit = True
                        break
                except re.error:
                    continue
            score = hits + (2.5 if phrase_hit else 0) + (0.5 if contra else 0)
            threshold = 2.0 if not contra else 1.0
            if contra:
                score = max(score, 1.5)
            if score >= threshold and score > best_score:
                best_score = score
                best = h["id"]
                relation = "contradicts" if contra else "supports"
        # opinion/hypothetical units map more loosely (any hit)
        if best is None:
            for h, kws in hyps:
                if any(len(k) >= 4 and k in text for k in kws):
                    # don't map L0/L1 generic polite answers unless explicit cue
                    if u.get("ladder", 1) >= 2 or _is_contradiction_cue(u.get("quote", ""), h):
                        best, relation = h["id"], ("contradicts" if _is_contradiction_cue(u.get("quote", ""), h) else "supports")
                        break
        u["hypothesis_id"] = best
        u["relation"] = relation if best else "unrelated"
    return units


def heuristic_counter_case(ev: dict[str, Any]) -> tuple[str, list[str]]:
    """Deterministic devil's-advocate fallback: cites actual contradicting units."""
    contradict = [u for u in ev.get("contradict_units", []) if not u.get("contaminated")]
    if contradict:
        contradict_sorted = sorted(contradict, key=lambda u: -u.get("ladder", 0))
        top = contradict_sorted[0]
        ids = [u["unit_id"] for u in contradict_sorted[:4]]
        text = (
            f"{len({u['interview_id'] for u in contradict})} participant(s) describe the opposite behaviour. "
            f"Strongest: \u201c{top['quote']}\u201d ({top['interview_id']}, {LADDER_SHORT[top['ladder']]})."
        )
        return text, ids
    if ev.get("support_people_l2plus", 0) <= 1 and ev.get("support_people", 0) > 0:
        sup = ev.get("top_support")
        if sup:
            return (
                "Only one person shows behavioural evidence; this could be a single outlier rather than a pattern. "
                f"Cited: {sup['unit_id']}.",
                [sup["unit_id"]],
            )
    # Fallback when the lean is supported with no contradicting units: attack the weakest
    # part of the coverage (uneven segments / thin L3+ / weakest supporting unit).
    sup = ev.get("top_support")
    if sup:
        cells = ev.get("cells", {})
        segs: dict[str, list[int]] = {}
        for c in cells.values():
            if c.get("l2plus"):
                segs.setdefault(c.get("segment") or "general", []).append(c["support_level"])
        weak_seg = None
        if segs:
            weak_seg = sorted(segs.items(), key=lambda kv: (len(kv[1]), sum(kv[1]) / len(kv[1]), kv[0]))[0][0]
        parts = [f"{ev.get('support_people_l2plus', 0)} participant(s) show uncontaminated L2+ support"]
        if weak_seg and len(segs) > 1:
            parts.append(f"coverage is uneven (only {len(segs[weak_seg])} in {weak_seg})")
        if ev.get("support_people_l3plus", 0) <= 1:
            parts.append("only one participant reached L3+")
        if ev.get("contaminated_support_units", 0):
            parts.append(f"{ev.get('contaminated_support_units')} supporting unit(s) are contaminated and carry weight 0")
        parts.append(f"the weakest link is \u201c{sup['quote'][:140]}\u201d ({sup['unit_id']}, {LADDER_SHORT[sup['ladder']]})")
        return "; ".join(parts).capitalize() + ".", [sup["unit_id"]]
    return "", []


def heuristic_next_round(weak_hypothesis: dict[str, Any], gap: dict[str, Any]) -> dict[str, Any]:
    """Templated 5-question next-round plan for the weakest hypothesis."""
    text = weak_hypothesis["text"].rstrip(".")
    return {
        "hypothesis_id": weak_hypothesis["id"],
        "target_segment": gap.get("target_segment", "the segment with the fewest behavioural interviews"),
        "why": gap.get("why", "No uncontaminated L2+ behavioural evidence yet."),
        "questions": [
            "Walk me through the last time you had to deal with this. What did you actually do, step by step?",
            "When was the last time this happened, and how long did it take you from start to finish?",
            "What do you use today to handle it? Do you pay for anything, or have you built your own workaround?",
            "Tell me about the last time it went wrong or cost you money or time. What happened?",
            "Who else is involved when this happens, and what did they do?",
        ],
        "source": "heuristic",
    }
