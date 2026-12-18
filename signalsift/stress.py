"""Stress Test: does the lean depend on one person, or on friends and warm intros?
Leave-one-out over people and a strangers-only recount, reusing the scorer's lean rule. No LLM."""
from __future__ import annotations

from typing import Any

from .labels import STRANGER_SOURCES
from .scoring import compute_lean


def _counts(cells: dict[str, Any], keep: set[str]) -> tuple[int, int, int]:
    s2 = s3 = c2 = 0
    for iid, c in cells.items():
        if iid not in keep:
            continue
        sup = c.get("support_level")
        con = c.get("contradict_level")
        if sup is not None and sup >= 2:
            s2 += 1
        if sup is not None and sup >= 3:
            s3 += 1
        if con is not None and con >= 2:
            c2 += 1
    return s2, s3, c2


def lean_for(cells: dict[str, Any], keep: set[str]) -> str:
    return compute_lean(*_counts(cells, keep))[0]


def _fragile(cells: dict[str, Any], keep: set[str]) -> tuple[str, list[dict[str, Any]]]:
    base = lean_for(cells, keep)
    out = []
    for iid in sorted(keep):
        c = cells.get(iid) or {}
        if not c.get("has_evidence"):
            continue
        alt = lean_for(cells, keep - {iid})
        if alt != base:
            out.append({"interview_id": iid, "person": c.get("person", iid), "source_tag": c.get("source_tag", "Unknown"), "lean_without": alt})
    return base, out


def stress_test(ev: dict[str, Any], sources: dict[str, str]) -> dict[str, Any]:
    """sources maps interview_id to a source tag. Unknown counts as not a stranger."""
    cells = ev.get("cells") or {}
    everyone = set(cells)
    full_lean, fragile = _fragile(cells, everyone)
    strangers = {iid for iid in everyone if sources.get(iid, "Unknown") in STRANGER_SOURCES}
    strangers_lean, strangers_fragile = _fragile(cells, strangers)
    unknown = sorted(iid for iid in everyone if sources.get(iid, "Unknown") == "Unknown")
    return {
        "full_lean": full_lean,
        "fragile_on": fragile,
        "strangers_only_lean": strangers_lean,
        "strangers_flip": strangers_lean != full_lean,
        "strangers_count": len(strangers),
        "strangers_fragile_on": strangers_fragile,
        "unknown_sources": unknown,
        "excluded_non_strangers": sorted(everyone - strangers),
    }
