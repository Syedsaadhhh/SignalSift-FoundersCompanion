"""Decision Ledger: one per-session JSON file the founder exports and re-imports next round.
Holds hypotheses, kill rules (with hash), source tags, units, priors, verdicts, overrides,
asks, outcomes and corrections. The app keeps this in server-side session memory until the founder downloads it; there is no shared database."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from .labels import level_name

SCHEMA = "signalsift.ledger/1"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def summarize(state: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for h in state["hypotheses"]:
        ev = state["evidence"][h["id"]]
        per_level = {level_name(k): 0 for k in range(5)}
        for c in ev["cells"].values():
            if c.get("support_level") is not None:
                per_level[level_name(c["support_level"])] += 1
        out[h["id"]] = {"lean": ev["lean"], "people_by_level": per_level,
                        "committed": [c.get("person") for c in ev["cells"].values() if c.get("support_level") == 4],
                        "past_plus": ev["support_people_l2plus"], "against": ev["contradict_people_l2plus"],
                        "evidence_score": ev["evidence_score"]}
    return out


def build_ledger(state: dict[str, Any], session: dict[str, Any]) -> dict[str, Any]:
    units = []
    for iv in state["interviews"]:
        for u in iv.get("units", []):
            units.append({k: u.get(k) for k in ("unit_id", "interview_id", "turn_id", "quote", "ladder", "relation",
                                                 "hypothesis_id", "contaminated", "polite_no", "polite_no_overruled", "outcome", "ask_id")})
    return {
        "schema": SCHEMA, "exported_at": _now(), "run_id": state.get("run_log", {}).get("run_id", ""),
        "corpus_label": state.get("corpus_label", ""),
        "hypotheses": [{"id": h["id"], "text": h["text"]} for h in state["hypotheses"]],
        "rules": copy.deepcopy(session.get("rules", {})),
        "rule_changes": copy.deepcopy(session.get("rule_changes", [])),
        "sources": dict(session.get("sources", {})),
        "decisions": copy.deepcopy(session.get("decisions", {})),
        "asks": copy.deepcopy(session.get("asks", [])),
        "action_log": copy.deepcopy(session.get("action_log", [])),
        "corrections": copy.deepcopy(session.get("corrections", [])),
        "units": units,
        "baseline": copy.deepcopy(session.get("baseline", {})),
        "summary": summarize(state),
        "review_time_s": session.get("review_time_s", 0),
        "note": "SignalSift decision ledger. Contains no API keys and no prompts.",
    }


def dumps(ledger: dict[str, Any]) -> str:
    return json.dumps(ledger, indent=1, ensure_ascii=False)


def diff(prev: dict[str, Any], now: dict[str, Any]) -> list[str]:
    """Human-readable 'what changed since last round'."""
    lines = []
    for hid, n in now.items():
        p = prev.get(hid)
        if not p:
            lines.append(f"{hid}: new this round ({n['lean']}).")
            continue
        if p["lean"] != n["lean"]:
            lines.append(f"{hid}: lean changed from {p['lean']} to {n['lean']}.")
        for lvl, cnt in n["people_by_level"].items():
            pc = p.get("people_by_level", {}).get(lvl, 0)
            if pc != cnt:
                lines.append(f"{hid}: {lvl} people {pc} to {cnt}.")
        newc = [x for x in n.get("committed", []) if x not in p.get("committed", [])]
        for person in newc:
            lines.append(f"{hid}: {person} moved to Committed.")
    return lines or ["No change in the evidence since last round."]




# ---------------------------------------------------------------- validated import
from typing import Literal, Optional  # noqa: E402

from pydantic import BaseModel, ConfigDict, Field, ValidationError  # noqa: E402

MAX_LEDGER_BYTES = 2_000_000
_F = ConfigDict(extra="forbid")


class RuleIn(BaseModel):
    model_config = _F
    hypothesis_id: str
    threshold: Optional[int] = None
    denominator: Optional[int] = None
    segment: Optional[str] = None
    min_level: Optional[int] = None
    deadline: Optional[str] = None
    action: Optional[Literal["Drop", "Narrow", "Re-test"]] = None
    created_at: str = ""
    edited_at: str = ""
    skipped: bool = False
    locked: bool = True
    sha256: str = ""


class RuleChangeIn(BaseModel):
    model_config = _F
    hypothesis_id: Optional[str] = None
    changed_at: str = ""
    after_data: bool = False
    label: str = ""
    before: str = ""
    after: str = ""
    before_sha256: str = ""
    after_sha256: str = ""


class DecisionIn(BaseModel):
    model_config = _F
    prior: str = ""
    confidence: Optional[int] = None
    prior_locked: bool = False
    prior_at: str = ""
    saved: bool = False
    choice: Optional[Literal["Build", "Re-test", "Drop"]] = None
    segment: str = ""
    verdict: str = ""
    reason: str = ""
    override: bool = False
    against_rule: bool = False
    override_note: str = ""
    override_flag: str = ""
    questions: list[str] = Field(default_factory=list)
    questions_now: list[str] = Field(default_factory=list)
    rule_sha256: str = ""
    saved_at: str = ""


class AskIn(BaseModel):
    model_config = _F
    ask_id: str
    hypothesis_id: str
    interview_id: str
    person: str = ""
    segment: str = ""
    best_level: int = 0
    ask_type: Literal["Pre-order at a real price", "Pilot slot", "15-minute follow-up", "Letter of intent"]
    message: str = ""
    quote: str = ""
    status: Literal["planned", "approved", "rejected", "released"]
    edited: bool = False
    outcome: Optional[Literal["Accepted", "No reply", "Declined"]] = None
    released_via: Optional[str] = None
    released_at: str = ""
    imported: bool = False


class LogIn(BaseModel):
    model_config = _F
    at: str
    event: str
    ask_id: str
    person: str = ""
    via: Optional[str] = None
    message_chars: Optional[int] = None
    outcome: Optional[str] = None


class CorrectionIn(BaseModel):
    model_config = _F
    kind: Literal["question", "polite_no"] = "question"
    interview_id: str
    turn_id: Optional[int] = None
    unit_id: Optional[str] = None
    from_label: str = ""
    to_label: str = ""
    text: str = ""
    overruled: Optional[bool] = None
    phrase: str = ""
    saved_at: str = ""


class UnitIn(BaseModel):
    model_config = _F
    unit_id: str
    interview_id: str
    turn_id: Optional[int] = None
    quote: str = ""
    ladder: int = 0
    relation: str = ""
    hypothesis_id: Optional[str] = None
    contaminated: Optional[bool] = None
    polite_no: Any = ""
    polite_no_overruled: Optional[bool] = None
    outcome: Optional[bool] = None
    ask_id: Optional[str] = None


class LedgerIn(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    schema_id: Literal["signalsift.ledger/1"] = Field(alias="schema")
    exported_at: str = ""
    run_id: str = ""
    corpus_label: str = ""
    hypotheses: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    rules: dict[str, RuleIn] = Field(default_factory=dict)
    rule_changes: list[RuleChangeIn] = Field(default_factory=list, max_length=500)
    sources: dict[str, str] = Field(default_factory=dict)
    decisions: dict[str, DecisionIn] = Field(default_factory=dict)
    asks: list[AskIn] = Field(default_factory=list, max_length=500)
    action_log: list[LogIn] = Field(default_factory=list, max_length=5000)
    corrections: list[CorrectionIn] = Field(default_factory=list, max_length=2000)
    units: list[UnitIn] = Field(default_factory=list, max_length=5000)
    baseline: dict[str, Any] = Field(default_factory=dict)
    summary: dict[str, Any] = Field(default_factory=dict)
    review_time_s: float = 0
    note: str = ""


def loads(text: str | bytes) -> dict[str, Any]:
    """Parse and validate a ledger file. Raises ValueError with a plain message."""
    if isinstance(text, (bytes, bytearray)) and len(text) > MAX_LEDGER_BYTES:
        raise ValueError("That ledger file is larger than 2 MB.")
    try:
        data = json.loads(text)
    except Exception as exc:
        raise ValueError("That file is not valid JSON.") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("That file is not a SignalSift ledger (schema signalsift.ledger/1).")
    try:
        led = LedgerIn.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(x) for x in first.get("loc", ()))
        raise ValueError(f"That ledger has an invalid field ({where}): {first.get('msg', 'invalid')}.") from exc
    out = led.model_dump(by_alias=True)
    out["schema"] = SCHEMA
    return out


def apply_ledger(state: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    """Carry last round's founder context into the current run: rules (hash-checked), rule changes,
    source tags, corrections, decisions and asks. Imported outcomes are history only: they are
    NOT replayed as evidence. Asks for interviews not in this run are dropped and counted."""
    from .demo import prepare_state
    from .rules import verify_hash

    sources = dict(ledger.get("sources", {}))
    by_iv = {iv["id"]: iv for iv in state["interviews"]}
    applied = 0
    for c in ledger.get("corrections", []):
        iv = by_iv.get(c.get("interview_id"))
        if not iv:
            continue
        if c.get("kind") == "polite_no":
            for u in iv.get("units", []):
                if u.get("unit_id") == c.get("unit_id"):
                    u["polite_no_overruled"] = bool(c.get("overruled", True))
                    applied += 1
        else:
            for a in iv.get("audits", []):
                if a.get("turn_id") == c.get("turn_id"):
                    a["human_unflagged"] = c.get("to_label") == "OK"
                    applied += 1
    for iv in state["interviews"]:
        iv["units"] = [u for u in iv.get("units", []) if not u.get("outcome")]
    prepare_state(state, sources)
    rules = {}
    bad_hash = []
    for hid, r in (ledger.get("rules") or {}).items():
        r = {k: v for k, v in r.items()}
        if not r.get("skipped") and not verify_hash(r):
            bad_hash.append(hid)
            continue
        rules[hid] = r
    asks, orphans, history = [], 0, []
    for a in copy.deepcopy(ledger.get("asks", [])):
        if a.get("interview_id") not in by_iv:
            orphans += 1
            continue
        if a.get("outcome"):
            a["imported"] = True
            history.append(f"Last round: {a.get('person', a['interview_id'])} {a['outcome']} ({a['ask_type'].lower()}) on {a['hypothesis_id']}. Shown as history, not counted as evidence.")
        asks.append(a)
    prev = ledger.get("baseline") or {}
    end = ledger.get("summary") or {}
    changes = (diff(prev, end) if prev and end else []) + history
    if bad_hash:
        changes.append(f"Rules not restored because their hash did not match: {', '.join(bad_hash)}.")
    if orphans:
        changes.append(f"{orphans} ask(s) were for interviews not in this run and were left out.")
    return {"rules": rules, "rule_changes": copy.deepcopy(ledger.get("rule_changes", [])), "sources": sources, "asks": asks,
            "action_log": copy.deepcopy(ledger.get("action_log", [])), "corrections": copy.deepcopy(ledger.get("corrections", [])),
            "decisions": copy.deepcopy(ledger.get("decisions", {})), "prev_decisions": copy.deepcopy(ledger.get("decisions", {})),
            "changes": changes or ["No change recorded last round."], "corrections_applied": applied, "orphans": orphans, "bad_hash": bad_hash}
