"""Demo overlay on the cached replay: founder persona, source tags and pre-registered kill rules.

The cached pipeline output (quotes, ladder levels, mappings, run log) is NOT edited. The overlay only
adds the founder's own inputs, which in a real session she would type herself: who each interviewee
is (source tag) and the rules she wrote before the calls. One pseudonym is renamed (P3 Amina to
P3 Leila) so it does not clash with the founder persona; pseudonyms carry no data.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .checks import annotate_units
from .constants import LEAN_NO_EVIDENCE
from .heuristics import heuristic_counter_case
from .rules import make_rule, skipped_rule
from .scoring import refresh_contamination, score_hypotheses

FOUNDER = "Amina"
PRODUCT = "UpdateKit"
DEMO_RULE_TIME = "2026-12-14T10:14:00Z"  # Mon 14 Dec 2026, 10:14 UTC, before the calls were analysed
DEMO_SOURCES = {
    "I1": "Friend or family", "I2": "Referral", "I3": "Cold outreach", "I4": "Warm intro",
    "I5": "Warm intro", "I6": "Community", "I7": "Community", "I8": "Cold outreach",
}
RENAMES = {"P3 · Amina (pseudonym)": "P3 · Leila (pseudonym)"}


def demo_rules() -> dict[str, dict[str, Any]]:
    return {
        "H1": make_rule("H1", 3, 8, "any segment", 2, "2026-12-18", "Drop", created_at=DEMO_RULE_TIME),
        "H2": make_rule("H2", 3, 8, "any segment", 2, "2026-12-18", "Drop", created_at=DEMO_RULE_TIME),
        "H3": make_rule("H3", 3, 8, "any segment", 2, "2026-12-18", "Re-test", created_at=DEMO_RULE_TIME),
        "H4": skipped_rule("H4", created_at=DEMO_RULE_TIME),
    }


def rescore_state(state: dict[str, Any]) -> None:
    """Re-link prompted answers and re-score, keeping cite-checked counter-cases when still valid."""
    refresh_contamination(state)
    old = state.get("evidence", {})
    new = score_hypotheses(state)
    for hid, e in new.items():
        o = old.get(hid, {})
        for k in ("counter_case", "counter_case_cited_ids", "counter_case_discarded", "counter_source"):
            if o.get(k):
                e[k] = o[k]
        valid = {u["unit_id"] for u in e["units"]}
        e["counter_case_cited_ids"] = [c for c in e.get("counter_case_cited_ids", []) if c in valid]
        if not e["counter_case_cited_ids"]:
            e["counter_case"] = ""
        if not e.get("counter_case") and e["lean"] != LEAN_NO_EVIDENCE:
            txt, ids = heuristic_counter_case(e)
            if txt:
                e["counter_case"], e["counter_case_cited_ids"], e["counter_source"] = txt, ids, "heuristic"
    state["evidence"] = new
    ivs = state["interviews"]
    q = state.get("quality_overview", {})
    for iv in ivs:
        aud = iv.get("audits", [])
        iv["flagged_count"] = sum(1 for a in aud if a.get("label") != "OK" and not a.get("human_unflagged"))
        iv["quality_score"] = round(100.0 * sum(1 for a in aud if a.get("label") == "OK" or a.get("human_unflagged")) / len(aud), 1) if aud else 100.0
    q["overall_score"] = round(sum(iv.get("quality_score", 100.0) for iv in ivs) / len(ivs), 1) if ivs else 100.0
    q["total_flagged"] = sum(iv["flagged_count"] for iv in ivs)
    q["total_contaminated"] = sum(1 for iv in ivs for u in iv.get("units", []) if u.get("contaminated"))
    state["quality_overview"] = q


def prepare_state(state: dict[str, Any], sources: dict[str, str]) -> dict[str, Any]:
    for iv in state["interviews"]:
        iv["source_tag"] = sources.get(iv["id"], iv.get("source_tag", "Unknown"))
    annotate_units(state)
    rescore_state(state)
    return state


def load_demo_state(root: Path) -> dict[str, Any]:
    data = json.loads((root / "demo_data" / "cached_run.json").read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    data["mode"] = "cached"
    for iv in data["interviews"]:
        iv["person"] = RENAMES.get(iv.get("person", ""), iv.get("person", ""))
    cb = data.get("cached_build") or {}
    data["run_log"]["drop_in_replay_note"] = (
        f"Replay of a live run built on {cb.get('built_at', data.get('created_at', ''))}. "
        "0 API calls are made when it is replayed."
    )
    data["settings"]["requested_provider"] = "auto (cached replay)"
    data["founder"] = FOUNDER
    data["product"] = PRODUCT
    return prepare_state(data, DEMO_SOURCES)
