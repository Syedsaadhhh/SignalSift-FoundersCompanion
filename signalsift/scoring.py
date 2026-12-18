"""Deterministic scorer: people-count x ladder weights, contamination discount, saturation.

No LLM is asked to write a verdict or compute a score (05 §4). Rules are explicit
and reproduced in the README and UI legend.
"""
from __future__ import annotations

import re
from typing import Any

from .checks import effective_ladder
from .constants import LADDER_WEIGHTS, LEAN_NO_EVIDENCE
from .contamination import link_contamination
from .heuristics import derive_code


def refresh_contamination(state: dict[str, Any]) -> None:
    """Re-link contamination for every interview from current audits (used after un-flagging, T9)."""
    for iv in state["interviews"]:
        iv["units"] = link_contamination(iv.get("units", []), iv["turns"], iv.get("audits", []))


PROMPTED_WEIGHT = 0.5  # R5: a prompted answer at Past behaviour or above counts half


def person_weight(sup_level: int | None, prompted_level: int | None) -> float:
    """R5 weight for one person on one hypothesis.
    Clean support counts its ladder weight. Prompted-only support counts 0 for Compliment and
    Opinion and x0.5 for Past behaviour and above. A person counts once (the max)."""
    w = LADDER_WEIGHTS[sup_level] if sup_level is not None else 0.0
    if prompted_level is not None and prompted_level >= 2:
        w = max(w, PROMPTED_WEIGHT * LADDER_WEIGHTS[prompted_level])
    return float(w)


def compute_lean(s2: int, s3: int, c2: int) -> tuple[str, str]:
    """Deterministic lean rule over people counts (clean evidence only)."""
    if s2 == 0 and c2 == 0:
        return LEAN_NO_EVIDENCE, "No one showed past behaviour or more, without being prompted."
    if s2 >= 2 and s2 > c2 and s3 >= 1:
        return "Supported", f"{s2} people showed past behaviour or more ({s3} spent time or money); {c2} showed the opposite."
    if c2 >= 2 and c2 > s2:
        return "Refuted", f"{c2} people showed behaviour against it vs {s2} for it."
    if c2 >= 1 and c2 >= s2:
        return "Inconclusive", f"Mixed: {s2} people for it vs {c2} against, at past behaviour or more."
    who = "person" if s2 == 1 else "people"
    spent = "" if s3 else " and none spent time or money"
    return "Inconclusive", f"Only {s2} {who} showed past behaviour or more{spent}; too thin to lean on."


def _unit_brief(u: dict[str, Any], iv: dict[str, Any]) -> dict[str, Any]:
    return {
        "unit_id": u["unit_id"],
        "interview_id": u["interview_id"],
        "person": iv.get("person", u["interview_id"]),
        "segment": iv.get("segment", ""),
        "source_tag": iv.get("source_tag", "Unknown"),
        "turn_id": u.get("turn_id"),
        "quote": u["quote"],
        "ladder": effective_ladder(u),
        "ladder_raw": int(u.get("ladder", 0)),
        "polite_no": u.get("polite_no", ""),
        "polite_no_overruled": bool(u.get("polite_no_overruled", False)),
        "price_check": u.get("price_check"),
        "outcome": bool(u.get("outcome", False)),
        "ask_id": u.get("ask_id"),
        "code": u.get("code") or derive_code(u.get("quote", "")),
        "rationale": u.get("rationale", ""),
        "verified": True,
        "verify_score": u.get("verify_score", 100.0),
        "contaminated": bool(u.get("contaminated", False)),
        "contamination_reason": u.get("contamination_reason", ""),
        "answering_question_id": u.get("answering_question_id"),
        "hypothesis_id": u.get("hypothesis_id"),
        "relation": u.get("relation", "unrelated"),
        "source_url": iv.get("source_urls", []),
        "provenance": iv.get("provenance", ""),
    }


def _norm_code(c: str, quote: str) -> str:
    c = (c or "").strip().lower()
    if not c:
        c = derive_code(quote)
    return re.sub(r"\s+", " ", c)[:40]


def compute_saturation(support_units: list[dict[str, Any]], interviews: list[dict[str, Any]]) -> dict[str, Any]:
    """New codes per successive interview, per segment, plus overall."""
    order = {iv["id"]: i for i, iv in enumerate(interviews)}
    segments: dict[str, list[dict[str, Any]]] = {}
    for iv in interviews:
        segments.setdefault(iv.get("segment") or "all", []).append(iv)

    def rows_for(ivs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        rows = []
        for iv in sorted(ivs, key=lambda x: order.get(x["id"], 99)):
            codes = {
                _norm_code(u.get("code", ""), u.get("quote", ""))
                for u in support_units if u["interview_id"] == iv["id"]
            }
            new = codes - seen
            seen |= codes
            rows.append({
                "interview_id": iv["id"],
                "person": iv.get("person", iv["id"]),
                "new_codes": len(new),
                "cumulative_codes": len(seen),
                "new_code_list": sorted(new),
                "support_units": sum(1 for u in support_units if u["interview_id"] == iv["id"]),
            })
        return rows

    def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
        last2 = rows[-2:] if len(rows) >= 2 else rows
        new_last2 = sum(r["new_codes"] for r in last2)
        total_codes = rows[-1]["cumulative_codes"] if rows else 0
        saturated = len(rows) >= 2 and new_last2 == 0 and total_codes >= 1
        return {"rows": rows, "new_codes_last2": new_last2, "total_codes": total_codes, "saturated": saturated}

    seg_out = {seg: summarise(rows_for(ivs)) for seg, ivs in segments.items()}
    overall = summarise(rows_for(interviews))
    return {"segments": seg_out, "overall": overall}


def score_hypotheses(state: dict[str, Any]) -> dict[str, Any]:
    """Compute the evidence dict for every hypothesis. Does not mutate state except returns evidence."""
    interviews = state["interviews"]
    iv_by_id = {iv["id"]: iv for iv in interviews}
    out: dict[str, Any] = {}

    for h in state["hypotheses"]:
        hid = h["id"]
        units = []
        for iv in interviews:
            for u in iv.get("units", []):
                if u.get("hypothesis_id") == hid and u.get("verified", True):
                    units.append(_unit_brief(u, iv))
        support = [u for u in units if u["relation"] == "supports"]
        contradict = [u for u in units if u["relation"] == "contradicts"]
        sup_clean = [u for u in support if not u["contaminated"]]
        sup_cont = [u for u in support if u["contaminated"]]
        con_clean = [u for u in contradict if not u["contaminated"]]

        cells: dict[str, Any] = {}
        people_rows: list[dict[str, Any]] = []
        ladder_counts = {str(k): 0 for k in range(5)}
        ladder_counts["none"] = 0
        support_people = s2 = s3 = con_people = c2 = c3 = 0
        evidence_score = 0.0

        for iv in interviews:
            iid = iv["id"]
            ps = [u for u in sup_clean if u["interview_id"] == iid]
            pc = [u for u in sup_cont if u["interview_id"] == iid]
            pcon = [u for u in con_clean if u["interview_id"] == iid]
            sup_level = max((u["ladder"] for u in ps), default=None)
            cont_level = max((u["ladder"] for u in pc), default=None)
            con_level = max((u["ladder"] for u in pcon), default=None)
            cell = {
                "interview_id": iid,
                "person": iv.get("person", iid),
                "segment": iv.get("segment", ""),
                "support_level": sup_level,
                "contaminated_level": cont_level,
                "contaminated_only": sup_level is None and cont_level is not None,
                "contradict_level": con_level,
                "has_evidence": sup_level is not None or cont_level is not None or con_level is not None,
                "l2plus": sup_level is not None and sup_level >= 2,
                "l3plus": sup_level is not None and sup_level >= 3,
                "support_unit_ids": [u["unit_id"] for u in ps],
                "contaminated_unit_ids": [u["unit_id"] for u in pc],
                "contradict_unit_ids": [u["unit_id"] for u in pcon],
                "contaminated_only_units": [u["unit_id"] for u in pc] if sup_level is None else [],
                "source_tag": iv.get("source_tag", "Unknown"),
                "weight": person_weight(sup_level, cont_level),
                "committed": any(u["ladder"] >= 4 for u in ps),
            }
            cells[iid] = cell
            evidence_score += cell["weight"]
            if sup_level is not None:
                support_people += 1
                ladder_counts[str(sup_level)] += 1
                if sup_level >= 2:
                    s2 += 1
                if sup_level >= 3:
                    s3 += 1
            elif cont_level is not None:
                ladder_counts["none"] += 1
            else:
                ladder_counts["none"] += 1
            if con_level is not None:
                con_people += 1
                if con_level >= 2:
                    c2 += 1
                if con_level >= 3:
                    c3 += 1
            if sup_level is not None or cont_level is not None or con_level is not None or iv.get("has_unit_for", {}).get(hid):
                people_rows.append({
                    "interview_id": iid, "person": iv.get("person", iid), "segment": iv.get("segment", ""),
                    "support_level": sup_level, "contaminated_level": cont_level, "contradict_level": con_level,
                })

        # Lean (deterministic rule, unchanged by R5 weights)
        lean, lean_reason = compute_lean(s2, s3, c2)

        total_sup = len(support)
        contaminated_share = round(len(sup_cont) / total_sup, 3) if total_sup else 0.0

        def top_of(lst: list[dict[str, Any]]) -> dict[str, Any] | None:
            if not lst:
                return None
            return sorted(lst, key=lambda u: (-u["ladder"], -len(u["quote"]), u["unit_id"]))[0]

        top_support = top_of(sup_clean)
        top_contra = top_of(con_clean)
        top_contaminated = top_of(sup_cont)

        sat = compute_saturation(sup_clean, interviews)

        out[hid] = {
            "hypothesis_id": hid,
            "text": h["text"],
            "units": units,
            "support_units": support,
            "contradict_units": contradict,
            "contaminated_units": sup_cont,
            "cells": cells,
            "people": people_rows,
            "support_people": support_people,
            "support_people_l2plus": s2,
            "support_people_l3plus": s3,
            "contradict_people": con_people,
            "contradict_people_l2plus": c2,
            "contradict_people_l3plus": c3,
            "evidence_score": evidence_score,
            "ladder_counts": ladder_counts,
            "total_support_units": total_sup,
            "contaminated_support_units": len(sup_cont),
            "contaminated_share": contaminated_share,
            "has_behavioural_evidence": (s2 + c2) > 0,
            "lean": lean,
            "lean_reason": lean_reason,
            "top_support": top_support,
            "top_counter": top_contra,
            "top_contaminated": top_contaminated,
            "saturation": sat,
            "counter_case": "",
            "counter_case_cited_ids": [],
            "counter_case_discarded": False,
            "counter_source": "none",
        }
    return out


def check_override(verdict: str, ev: dict[str, Any]) -> tuple[bool, str]:
    """T8 + FR9: flag when a founder verdict contradicts the evidence or claims support without L3+."""
    notes: list[str] = []
    lean = ev.get("lean")
    if verdict != lean:
        notes.append(f"your verdict '{verdict}' differs from what the evidence shows ('{lean}')")
    if verdict == "Supported" and ev.get("support_people_l3plus", 0) == 0:
        notes.append("no one showed Spent time or money or Committed, unprompted")
    if verdict == "Refuted" and ev.get("contradict_people_l2plus", 0) == 0:
        notes.append("no one showed past behaviour against it")
    if notes:
        return True, "; ".join(notes)
    return False, ""


def apply_counter_case(ev: dict[str, Any], cases: list[dict[str, Any]]) -> None:
    """Validate devil's-advocate output: every cited unit id must exist and belong to this hypothesis."""
    hid = ev["hypothesis_id"]
    valid_ids = {u["unit_id"] for u in ev.get("units", [])}
    case = next((c for c in cases if c.get("hypothesis_id") == hid), None)
    if not case:
        ev["counter_case"], ev["counter_case_cited_ids"], ev["counter_case_discarded"], ev["counter_source"] = "", [], True, "discarded"
        return
    cited = [cid for cid in case.get("cited_unit_ids", []) if cid in valid_ids]
    if not cited or not case.get("counter_case", "").strip():
        ev["counter_case"], ev["counter_case_cited_ids"], ev["counter_case_discarded"], ev["counter_source"] = "", [], True, "discarded"
        return
    ev["counter_case"] = case["counter_case"].strip()
    ev["counter_case_cited_ids"] = cited
    ev["counter_case_discarded"] = False
    ev["counter_source"] = case.get("source", "llm")
