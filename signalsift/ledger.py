"""Decision Ledger: one per-session JSON file the founder exports and re-imports next round.
Holds hypotheses, kill rules (with hash), source tags, units, priors, verdicts, overrides,
asks, outcomes and corrections. Nothing is written to a shared server file."""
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


def loads(text: str | bytes) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except Exception as exc:
        raise ValueError("That file is not valid JSON.") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError("That file is not a SignalSift ledger (schema signalsift.ledger/1).")
    for k in ("rules", "sources", "decisions", "asks", "corrections"):
        if k in data and not isinstance(data[k], (dict, list)):
            raise ValueError(f"Ledger field '{k}' has the wrong type.")
    return data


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


def apply_ledger(state: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    """Carry last round's founder context into the current run: rules, rule changes, source tags,
    corrections (un-flags, polite-no overrules) and asks with outcomes. Returns the session parts
    and the 'what changed' lines (last round's baseline vs now)."""
    from .demo import prepare_state
    from .nextmove import RELEASED, record_outcome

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
    asks = copy.deepcopy(ledger.get("asks", []))
    log = copy.deepcopy(ledger.get("action_log", []))
    for a in asks:
        if a.get("status") == RELEASED and a.get("outcome") and a.get("interview_id") in by_iv:
            outcome = a["outcome"]
            record_outcome(state, a, outcome, [])
    prepare_state(state, sources)
    changes = diff(ledger.get("baseline") or ledger.get("summary") or {}, summarize(state))
    return {"rules": copy.deepcopy(ledger.get("rules", {})), "rule_changes": copy.deepcopy(ledger.get("rule_changes", [])),
            "sources": sources, "asks": asks, "action_log": log, "corrections": copy.deepcopy(ledger.get("corrections", [])),
            "prev_decisions": copy.deepcopy(ledger.get("decisions", {})), "changes": changes, "corrections_applied": applied}
