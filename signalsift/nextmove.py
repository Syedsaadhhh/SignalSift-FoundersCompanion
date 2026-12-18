"""Next Move: plan -> founder approves / edits / rejects -> log -> release by copy or mailto.
The app never sends anything. Outcomes feed back into the evidence as recorded units.

Drafts are persona-neutral templates: no invented price, spots or pilot size. The signature is
the founder's name from the state (demo: the demo persona; own interviews: blank)."""
from __future__ import annotations

import re
import urllib.parse
from datetime import datetime, timezone
from typing import Any

PLAN, APPROVED, REJECTED, RELEASED = "planned", "approved", "rejected", "released"
OUTCOMES = ["Accepted", "No reply", "Declined"]
PREORDER, PILOT, FOLLOWUP = "Pre-order at a real price", "Pilot slot", "15-minute follow-up"
COMMITMENT_ASKS = {PREORDER, PILOT, "Letter of intent"}  # Accepted -> Committed only for these
STATUS_WORDS = {PLAN: "Drafted", APPROVED: "Approved", REJECTED: "Rejected", RELEASED: "Released by you"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def display_name(person: str, index: int = 0) -> str:
    """A name fit for a greeting. Never an internal id like 'U1' or 'I3'."""
    parts = (person or "").split("·", 1)
    n = (parts[1] if len(parts) == 2 else parts[0]).split("(")[0].strip()
    if not n or re.fullmatch(r"[A-Z]{1,3}\d+", n):
        return f"Participant {index}" if index else "there"
    return n.split()[0]


def _is_pay(text: str) -> bool:
    return bool(re.search(r"(?i)\b(pay|price|buy|subscription|purchase)\b", text or ""))


def ask_type_for(level: int, hyp_text: str) -> str:
    if _is_pay(hyp_text):
        return PREORDER
    if level >= 1:
        return PILOT
    return FOLLOWUP


TEMPLATES = {
    PREORDER: "You said: \"{q}\". Would you be open to a paid pre-order for early access, billed only when it ships? A plain yes or no is a real help.",
    PILOT: "You said: \"{q}\". Would you try a short pilot with me? I can set it up with you in one call.",
    FOLLOWUP: "Thanks again for the call. You said: \"{q}\". Could we do 15 minutes next week where you walk me through the last time this came up? No pitch.",
}


def draft(ask_type: str, person: str, quote: str, founder: str = "", index: int = 0) -> str:
    q = (quote or "").strip()
    q = (q[:110] + "...") if len(q) > 110 else q.rstrip(".!")
    sign = f"Thanks,\n{founder}" if founder else "Thanks,"
    return f"Hi {display_name(person, index)},\n\n" + TEMPLATES[ask_type].format(q=q) + f"\n\n{sign}"


def plan_asks(state: dict[str, Any], decisions: dict[str, Any]) -> list[dict[str, Any]]:
    """One ask per person per hypothesis whose decision is Build or Re-test and whose best
    supporting evidence (clean or prompted) is Compliment or Opinion."""
    asks = []
    hyps = {h["id"]: h for h in state["hypotheses"]}
    order = {iv["id"]: i + 1 for i, iv in enumerate(state["interviews"])}
    founder = state.get("founder", "")
    for hid, d in decisions.items():
        if not d.get("saved") or d.get("choice") not in ("Build", "Re-test") or hid not in state["evidence"]:
            continue
        ev = state["evidence"][hid]
        for iid, c in ev["cells"].items():
            levels = [x for x in (c.get("support_level"), c.get("contaminated_level")) if x is not None]
            if not levels or max(levels) > 1:
                continue
            if c.get("contradict_level") is not None and c["contradict_level"] >= 2:
                continue
            units = [u for u in ev["support_units"] if u["interview_id"] == iid]
            units.sort(key=lambda u: -u["ladder"])
            q = units[0]["quote"] if units else ""
            lvl = max(levels)
            at = ask_type_for(lvl, hyps[hid]["text"])
            asks.append({
                "ask_id": f"{hid}-{iid}", "hypothesis_id": hid, "interview_id": iid, "person": c.get("person", iid),
                "segment": c.get("segment", ""), "best_level": lvl, "ask_type": at,
                "message": draft(at, c.get("person", iid), q, founder, order.get(iid, 0)), "quote": q,
                "status": PLAN, "edited": False, "outcome": None, "released_via": None,
            })
    seg_pref = {hid: d.get("segment") for hid, d in decisions.items()}
    asks.sort(key=lambda a: (a["hypothesis_id"], 0 if a["segment"] == seg_pref.get(a["hypothesis_id"]) else 1, a["interview_id"]))
    return asks


def log_event(log: list[dict[str, Any]], event: str, ask: dict[str, Any], **extra: Any) -> dict[str, Any]:
    rec = {"at": _now(), "event": event, "ask_id": ask["ask_id"], "person": ask["person"], **extra}
    log.append(rec)
    return rec


def approve(ask: dict[str, Any], log: list) -> None:
    if ask["status"] in (PLAN,):
        ask["status"] = APPROVED
        log_event(log, "approved", ask)


def reject(ask: dict[str, Any], log: list) -> None:
    if ask["status"] in (PLAN, APPROVED):
        ask["status"] = REJECTED
        log_event(log, "rejected", ask)


def edit(ask: dict[str, Any], new_message: str, log: list) -> None:
    if ask["status"] in (PLAN, APPROVED) and new_message.strip() and new_message != ask["message"]:
        ask["message"] = new_message.strip()
        ask["edited"] = True
        ask["status"] = PLAN  # an edited draft must be approved again
        log_event(log, "edited", ask)


def mailto(ask: dict[str, Any], subject: str = "Quick follow-up") -> str:
    return "mailto:?subject=" + urllib.parse.quote(subject) + "&body=" + urllib.parse.quote(ask["message"])


def release(ask: dict[str, Any], log: list, via: str = "copy") -> dict[str, Any]:
    """Log first, then hand the text to the founder. Only approved asks can be released."""
    if ask["status"] != APPROVED:
        raise PermissionError("Only an approved ask can be released.")
    entry = log_event(log, "release_logged", ask, via=via, message_chars=len(ask["message"]))
    ask["status"] = RELEASED
    ask["released_via"] = via
    ask["released_at"] = entry["at"]
    return {"text": ask["message"], "mailto": mailto(ask), "logged_at": entry["at"], "sent_by_app": False}


def outcome_effect(ask_type: str, outcome: str) -> tuple[int, str, str] | None:
    """(ladder, relation, words) for a recorded outcome, or None when it adds no evidence."""
    if outcome == "No reply":
        return None
    if outcome == "Accepted":
        if ask_type in COMMITMENT_ASKS:
            return 4, "supports", "Committed"
        return 2, "supports", "call booked"
    return (2 if ask_type in COMMITMENT_ASKS else 1), "contradicts", "declined"


def record_outcome(state: dict[str, Any], ask: dict[str, Any], outcome: str, log: list) -> None:
    """Accepted on a pre-order, pilot or LOI -> a Committed unit. Accepted follow-up -> 'call booked'
    (Past behaviour). Declined -> counter-evidence. No reply -> logged only."""
    if outcome not in OUTCOMES:
        raise ValueError(outcome)
    if ask["status"] != RELEASED:
        raise PermissionError("Record an outcome only after the ask was released.")
    iv = next((x for x in state["interviews"] if x["id"] == ask.get("interview_id")), None)
    if iv is None:
        raise LookupError("This ask belongs to an interview that is not in the current run.")
    remove_outcome_unit(state, ask)
    ask["outcome"] = outcome
    ask.pop("imported", None)
    log_event(log, "outcome", ask, outcome=outcome)
    eff = outcome_effect(ask["ask_type"], outcome)
    if eff is None:
        return
    ladder, relation, words = eff
    iv.setdefault("units", []).append({
        "unit_id": f"{iv['id']}-O-{ask['hypothesis_id']}", "interview_id": iv["id"], "turn_id": None,
        "quote": f"Recorded outcome: {outcome} ({ask['ask_type'].lower()}, {words}).",
        "ladder": ladder, "relation": relation,
        "hypothesis_id": ask["hypothesis_id"], "verified": True, "verify_score": 100.0,
        "outcome": True, "source": "outcome", "ask_id": ask["ask_id"], "code": "commitment",
        "rationale": "Founder recorded this outcome after releasing an approved ask.",
    })


def remove_outcome_unit(state: dict[str, Any], ask: dict[str, Any]) -> None:
    for iv in state["interviews"]:
        iv["units"] = [u for u in iv.get("units", []) if u.get("ask_id") != ask["ask_id"]]
