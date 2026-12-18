"""Kill Criteria Lock: the founder's own pre-registered rule, checked against verified,
discount-adjusted evidence. Pure Python, no LLM.

Rule sentence: If fewer than [threshold] of [denominator] [segment] show [min_level] or higher
by [deadline], I will [action].
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from .labels import level_name
from .scoring import PROMPTED_WEIGHT

ACTIONS = ["Drop", "Narrow", "Re-test"]
ANY_SEGMENT = "any segment"
RULE_FIELDS = ("hypothesis_id", "threshold", "denominator", "segment", "min_level", "deadline", "action", "created_at", "edited_at")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rule_hash(rule: dict[str, Any]) -> str:
    payload = {k: rule.get(k) for k in RULE_FIELDS}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def make_rule(hypothesis_id: str, threshold: int, denominator: int, segment: str, min_level: int,
              deadline: str, action: str, created_at: str | None = None, edited_at: str = "") -> dict[str, Any]:
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {ACTIONS}")
    rule = {
        "hypothesis_id": hypothesis_id, "threshold": int(threshold), "denominator": int(denominator),
        "segment": segment or ANY_SEGMENT, "min_level": int(min_level), "deadline": deadline or "",
        "action": action, "created_at": created_at or _now(), "edited_at": edited_at or "", "skipped": False, "locked": True,
    }
    rule["sha256"] = rule_hash(rule)
    return rule


def skipped_rule(hypothesis_id: str, created_at: str | None = None) -> dict[str, Any]:
    return {"hypothesis_id": hypothesis_id, "skipped": True, "locked": True, "created_at": created_at or _now(), "sha256": ""}


def rule_sentence(rule: dict[str, Any] | None) -> str:
    if not rule or rule.get("skipped"):
        return "No rule set."
    seg = rule["segment"]
    who = "people" if seg == ANY_SEGMENT else f"{seg} people"
    by = f" by {rule['deadline']}" if rule.get("deadline") else ""
    return (f"If fewer than {rule['threshold']} of {rule['denominator']} {who} show "
            f"{level_name(rule['min_level'])} or higher{by}, I will {rule['action']}.")


def edit_rule(old: dict[str, Any], changes: dict[str, Any], after_data: bool, edited_at: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (new_rule, change_entry). Editing is allowed; after the run it is visibly logged."""
    base = {k: old.get(k) for k in RULE_FIELDS}
    base.update({k: v for k, v in changes.items() if k in RULE_FIELDS and k not in ("hypothesis_id", "created_at")})
    ts = edited_at or _now()
    new = make_rule(base["hypothesis_id"], base["threshold"], base["denominator"], base["segment"],
                    base["min_level"], base["deadline"], base["action"], created_at=old.get("created_at") or ts, edited_at=ts)
    entry = {
        "hypothesis_id": old.get("hypothesis_id"), "changed_at": ts, "after_data": bool(after_data),
        "label": "Rule changed after seeing data" if after_data else "Rule changed before the run",
        "before": rule_sentence(old), "after": rule_sentence(new),
        "before_sha256": old.get("sha256", ""), "after_sha256": new["sha256"],
    }
    return new, entry


def evaluate_rule(rule: dict[str, Any] | None, ev: dict[str, Any]) -> dict[str, Any]:
    """Count distinct people in the segment at or above min_level.
    Clean evidence counts 1; prompted-only evidence at Past behaviour or above counts 0.5 (R5);
    prompted Compliment or Opinion counts 0. A recorded 'Accepted' outcome counts as clean Committed."""
    if not rule or rule.get("skipped"):
        return {"set": False, "value": None, "threshold": None, "passed": None, "action": None,
                "people": [], "explanation": "No rule set for this hypothesis."}
    seg = rule["segment"]
    lvl = int(rule["min_level"])
    value = 0.0
    people = []
    for iid, c in (ev.get("cells") or {}).items():
        if seg != ANY_SEGMENT and (c.get("segment") or "") != seg:
            continue
        sup = c.get("support_level")
        cont = c.get("contaminated_level")
        w = 0.0
        if sup is not None and sup >= lvl:
            w = 1.0
        elif cont is not None and cont >= lvl and cont >= 2:
            w = PROMPTED_WEIGHT
        if w:
            value += w
            people.append({"interview_id": iid, "person": c.get("person", iid), "weight": w})
    value = round(value, 2)
    passed = value >= rule["threshold"]
    shown = int(value) if value == int(value) else value
    if passed:
        expl = f"Result: {shown}. Your rule holds, so it does not trigger."
    else:
        expl = f"Result: {shown}. Your own rule says: {rule['action']}."
    return {"set": True, "value": value, "value_text": str(shown), "threshold": rule["threshold"], "passed": passed,
            "action": None if passed else rule["action"], "people": people, "explanation": expl,
            "sentence": rule_sentence(rule), "sha256": rule.get("sha256", ""), "created_at": rule.get("created_at", "")}


def verify_hash(rule: dict[str, Any]) -> bool:
    return bool(rule) and not rule.get("skipped") and rule.get("sha256") == rule_hash(rule)
