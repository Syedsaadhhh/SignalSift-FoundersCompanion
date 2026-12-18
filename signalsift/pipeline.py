"""Agent loop for SignalSift.

Pre-process (no AI) -> per-interview extraction -> schema validation -> quote verification
-> contamination linking -> mapping -> deterministic scoring -> devil's advocate.
The human checkpoint is deliberately NOT in this module: the UI blocks on it.
"""
from __future__ import annotations

import hashlib
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from . import VERSION
from .constants import LADDER_LABELS, LEAN_NO_EVIDENCE
from .heuristics import (
    audit_turns,
    calibrate_ladder,
    classify_question,
    extract_units_heuristic,
    heuristic_counter_case,
    heuristic_next_round,
    map_units_heuristic,
)
from .preprocess import (
    detect_injection_turns,
    is_question_turn,
    parse_transcript,
    scrub_turns,
    apply_roles,
)
from .prompts import PROMPT_VERSION, counter_prompt, extraction_prompt, mapping_prompt, next_round_prompt
from .router import LLMRouter
from .schemas import CounterOut, ExtractionOut, MappingOut, NextRoundOut
from .scoring import apply_counter_case, refresh_contamination, score_hypotheses
from .verifier import verify_units


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_interview(
    interview_id: str,
    title: str,
    text: str,
    segment: str = "general",
    person: str | None = None,
    provenance: str = "live",
    source_urls: list[str] | None = None,
    quality_note: str = "",
    interviewer_label: str | None = None,
) -> dict[str, Any]:
    """Parse + scrub one transcript into an interview dict (no AI)."""
    parsed = parse_transcript(text)
    turns = parsed["turns"]
    if interviewer_label:
        apply_roles(turns, interviewer_label)
        parsed["roles"] = {t.get("speaker_label", ""): t.get("speaker", "unknown") for t in turns if t.get("speaker_label")}
        parsed["default_interviewer_label"] = interviewer_label
        parsed["needs_confirmation"] = False
    injection_hits = detect_injection_turns(turns)
    scrubbed, pii_counts = scrub_turns(turns)
    # detect injection again on scrubbed turns to store safe excerpts
    injection_hits = detect_injection_turns(scrubbed)
    audit_seed = audit_turns(scrubbed, interview_id)
    return {
        "id": interview_id,
        "title": title or interview_id,
        "person": person or interview_id,
        "segment": segment or "general",
        "provenance": provenance,
        "source_urls": source_urls or [],
        "quality_note": quality_note,
        "turns": scrubbed,
        "speaker_labels": parsed.get("speaker_labels", []),
        "default_interviewer_label": parsed.get("default_interviewer_label"),
        "roles": parsed.get("roles", {}),
        "needs_confirmation": parsed.get("needs_confirmation", False),
        "role_reason": parsed.get("role_reason", ""),
        "parse_warnings": parsed.get("warnings", []),
        "pii_counts": pii_counts,
        "injection_hits": injection_hits,
        "audits": audit_seed,  # replaced by LLM audit if available
        "units": [],
        "dropped_quotes": [],
        "extract_source": "heuristic",
        "degraded": False,
        "status": "pending",
        "quality_score": compute_quality_score(audit_seed),
        "question_count": len(audit_seed),
        "flagged_count": sum(1 for a in audit_seed if a["label"] != "OK"),
    }


def compute_quality_score(audits: list[dict[str, Any]]) -> float:
    """% of interviewer questions that are not flagged."""
    if not audits:
        return 100.0
    ok = sum(1 for a in audits if a.get("label") == "OK" or a.get("human_unflagged"))
    return round(100.0 * ok / len(audits), 1)


def merge_llm_audits(llm_questions: list[dict[str, Any]], turns: list[dict[str, Any]], interview_id: str) -> tuple[list[dict[str, Any]], int]:
    """Use LLM labels for question turns; fill any missing question turns with the heuristic label."""
    q_turns = {t["turn_id"]: t for t in turns if is_question_turn(t)}
    by_tid: dict[int, dict[str, Any]] = {}
    for q in llm_questions:
        tid = q.get("turn_id")
        if tid in q_turns and tid not in by_tid:
            lbl = q.get("label", "OK")
            reason = (q.get("reason") or "").strip()
            rewrite = (q.get("rewrite") or "").strip()
            if lbl != "OK" and not rewrite:
                h = classify_question(q_turns[tid]["text"])
                rewrite = h["rewrite"] or "Ask about the last real time this happened, without implying an answer."
            by_tid[tid] = {
                "interview_id": interview_id, "turn_id": tid, "text": q_turns[tid]["text"],
                "label": lbl, "reason": reason or ("Open question." if lbl == "OK" else "Flagged by model."),
                "rewrite": rewrite if lbl != "OK" else "", "source": "llm", "human_unflagged": False,
            }
    filled = 0
    for tid, t in q_turns.items():
        if tid not in by_tid:
            res = classify_question(t["text"])
            by_tid[tid] = {
                "interview_id": interview_id, "turn_id": tid, "text": t["text"], "label": res["label"],
                "reason": res["reason"] + " (heuristic fill)", "rewrite": res["rewrite"],
                "source": "heuristic", "human_unflagged": False,
            }
            filled += 1
    return [by_tid[k] for k in sorted(by_tid)], filled


def _default_run_log() -> dict[str, Any]:
    return {
        "run_id": uuid.uuid4().hex[:12], "started_at": _now(), "finished_at": "",
        "app_version": VERSION, "prompt_version": PROMPT_VERSION,
        "calls": [], "dropped_quotes": [], "injection_blocks": [], "notes": [],
    }


def _finalize_log(run_log: dict[str, Any], state: dict[str, Any]) -> None:
    calls = run_log.get("calls", [])
    ok_calls = [c for c in calls if c.get("ok")]
    by_provider: dict[str, int] = {}
    for c in ok_calls:
        by_provider[c.get("provider", "?")] = by_provider.get(c.get("provider", "?"), 0) + 1
    run_log["finished_at"] = _now()
    run_log["totals"] = {
        "calls_ok": len(ok_calls),
        "calls_failed": len(calls) - len(ok_calls),
        "calls_total": len(calls),
        "by_provider": by_provider,
        "prompt_tokens": sum(int(c.get("prompt_tokens", 0)) for c in calls),
        "completion_tokens": sum(int(c.get("completion_tokens", 0)) for c in calls),
        "retries": sum(max(0, int(c.get("attempts", 1)) - 1) for c in calls),
        "fallbacks": sum(1 for c in ok_calls if c.get("fallback_from")),
        "schema_repairs": sum(int(c.get("schema_repairs", 0)) for c in calls),
        "dropped_quotes": len(run_log.get("dropped_quotes", [])),
        "injection_blocks": len(run_log.get("injection_blocks", [])),
        "degraded_interviews": [iv["id"] for iv in state["interviews"] if iv.get("degraded")],
        "llm_interviews": sum(1 for iv in state["interviews"] if iv.get("extract_source") == "llm"),
        "total_interviews": len(state["interviews"]),
        "total_questions": sum(iv.get("question_count", 0) for iv in state["interviews"]),
        "flagged_questions": sum(iv.get("flagged_count", 0) for iv in state["interviews"]),
        "ladder_calibrations": sum(1 for iv in state["interviews"] for u in iv.get("units", []) if u.get("ladder_calibrated")),
    }
    state["run_log"] = run_log


def run_pipeline(
    hypotheses: list[dict[str, Any]],
    interviews: list[dict[str, Any]],
    router: LLMRouter,
    progress_cb: Callable[[str, int, int, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run the full deterministic + LLM loop. Returns the state dict (pre-checkpoint)."""
    t_start = time.time()
    run_log = router.run_log
    if not run_log.get("run_id"):
        run_log.update(_default_run_log())
    state: dict[str, Any] = {
        "version": VERSION, "app_version": VERSION,
        "created_at": _now(),
        "mode": "live" if router.providers and router.mode != "offline" else "heuristic",
        "hypotheses": [dict(h) for h in hypotheses],
        "interviews": interviews,
        "corpus_label": "",
        "settings": {
            "requested_provider": router.mode,
            "providers_configured": list(router.providers),
            "gemini_model": router.gemini_models[0] if router.gemini_key else "",
            "groq_model": router.groq_models[0] if router.groq_key else "",
            "temperature": 0, "prompt_version": PROMPT_VERSION,
        },
        "run_log": run_log,
        "evidence": {},
        "memo_md": "",
        "next_round": None,
        "corrections_log": [],
    }

    total_iv = len(interviews)
    if progress_cb:
        progress_cb("start", 0, total_iv, {"mode": state["mode"]})

    # ---- Per-interview extraction: questions audit + evidence units
    for idx, iv in enumerate(interviews):
        iid = iv["id"]
        if progress_cb:
            progress_cb("extract", idx, total_iv, {"interview_id": iid, "title": iv.get("title", iid)})
        turns = iv["turns"]
        llm_out, _rec = router.call_json("extract", extraction_prompt(iv, turns), ExtractionOut, interview_id=iid)
        if llm_out is not None:
            audits, filled = merge_llm_audits(llm_out.get("questions", []), turns, iid)
            iv["audits"] = audits
            iv["extract_source"] = "llm"
            iv["degraded"] = False
            if filled:
                run_log.setdefault("notes", []).append(f"{iid}: {filled} question(s) filled by heuristic (missing from model output)")
            raw_units: list[dict[str, Any]] = []
            interviewee_ids = {t["turn_id"] for t in turns if t.get("speaker") == "interviewee"}
            for u in llm_out.get("units", []):
                u2 = dict(u)
                u2["interview_id"] = iid
                u2["speaker"] = "interviewee"
                u2["source"] = "llm"
                if u2.get("turn_id") not in interviewee_ids:
                    # leave turn_id; verifier will try to locate the quote in interviewee turns
                    pass
                # Deterministic ladder calibration: keeps the L2/L3 boundary stable across runs.
                u2["ladder_llm"] = int(u2.get("ladder", 0))
                cal, cal_note = calibrate_ladder(u2.get("quote", ""), u2["ladder_llm"])
                if cal != u2["ladder_llm"]:
                    u2["ladder"] = cal
                    u2["ladder_calibrated"] = cal_note
                raw_units.append(u2)
        else:
            audits = audit_turns(turns, iid)
            iv["audits"] = audits
            iv["extract_source"] = "heuristic"
            iv["degraded"] = True
            raw_units = extract_units_heuristic(iid, turns)

        verified, dropped = verify_units(iid, raw_units, turns)
        iv["units"] = verified
        iv["dropped_quotes"] = dropped
        run_log.setdefault("dropped_quotes", []).extend(dropped)
        for u in verified:
            if u.get("ladder_calibrated"):
                run_log.setdefault("notes", []).append(
                    f"{iid} {u.get('unit_id')}: ladder L{u.get('ladder_llm')} -> L{u.get('ladder')} ({u.get('ladder_calibrated')})"
                )
        for hit in iv.get("injection_hits", []):
            run_log.setdefault("injection_blocks", []).append({"interview_id": iid, **hit})
        iv["question_count"] = len(iv["audits"])
        iv["flagged_count"] = sum(1 for a in iv["audits"] if a.get("label") != "OK" and not a.get("human_unflagged"))
        iv["quality_score"] = compute_quality_score(iv["audits"])
        if iv["degraded"]:
            iv["status"] = "manual_review"
        elif raw_units and not verified:
            iv["status"] = "partial"
        else:
            iv["status"] = "ok"
        if progress_cb:
            progress_cb("extracted", idx + 1, total_iv, {"interview_id": iid, "units": len(verified), "dropped": len(dropped), "degraded": iv["degraded"]})

    # ---- Cross-interview mapping
    if progress_cb:
        progress_cb("map", 0, 1, {})
    all_units: list[dict[str, Any]] = []
    for iv in interviews:
        for u in iv.get("units", []):
            all_units.append(u)
    map_source = "heuristic"
    if all_units:
        llm_map, _rec = router.call_json("map", mapping_prompt(hypotheses, all_units), MappingOut, interview_id=None)
        if llm_map is not None:
            map_source = "llm"
            valid_h = {h["id"] for h in hypotheses}
            by_uid: dict[str, dict[str, Any]] = {}
            for m in llm_map.get("mappings", []):
                uid = m.get("unit_id")
                rel = m.get("relation", "unrelated")
                hid = m.get("hypothesis_id")
                if rel == "unrelated" or hid not in valid_h:
                    by_uid[uid] = {"hypothesis_id": None, "relation": "unrelated"}
                else:
                    by_uid.setdefault(uid, {"hypothesis_id": hid, "relation": rel})
            for u in all_units:
                mm = by_uid.get(u["unit_id"])
                if mm is None:
                    # model omitted this unit: apply conservative heuristic mapping to it only
                    map_units_heuristic([u], hypotheses)
                else:
                    u["hypothesis_id"] = mm["hypothesis_id"]
                    u["relation"] = mm["relation"]
        else:
            map_units_heuristic(all_units, hypotheses)
    state["map_source"] = map_source

    # ---- Deterministic scoring
    if progress_cb:
        progress_cb("score", 0, 1, {})
    refresh_contamination(state)
    evidence = score_hypotheses(state)

    # ---- Devil's advocate (one batched call)
    targets = [h for h in hypotheses if evidence[h["id"]]["lean"] != LEAN_NO_EVIDENCE]
    counter_source = "none"
    if targets:
        if progress_cb:
            progress_cb("counter", 0, 1, {})
        llm_counter, _rec = router.call_json("devils_advocate", counter_prompt(targets, evidence), CounterOut, interview_id=None)
        if llm_counter is not None:
            counter_source = "llm"
            for h in targets:
                ev = evidence[h["id"]]
                best = None
                for c in llm_counter.get("cases", []):
                    if c.get("hypothesis_id") == h["id"]:
                        c2 = dict(c)
                        c2["source"] = "llm"
                        if best is None or len(c2.get("cited_unit_ids", [])) > len(best.get("cited_unit_ids", [])):
                            best = c2
                apply_counter_case(ev, [best] if best else [])
            # If model omitted some target, fill deterministic fallback for those
            for h in targets:
                ev = evidence[h["id"]]
                if not ev.get("counter_case"):
                    txt, ids = heuristic_counter_case(ev)
                    if txt:
                        ev["counter_case"], ev["counter_case_cited_ids"] = txt, ids
                        ev["counter_source"] = "heuristic"
        else:
            counter_source = "heuristic"
            for h in targets:
                ev = evidence[h["id"]]
                txt, ids = heuristic_counter_case(ev)
                ev["counter_case"], ev["counter_case_cited_ids"] = txt, ids
                ev["counter_source"] = "heuristic" if txt else "none"

    state["evidence"] = evidence
    state["counter_source"] = counter_source
    state["next_round"] = None
    state["elapsed_s"] = round(time.time() - t_start, 2)

    # Interview-level summary
    scored = [iv.get("quality_score", 100.0) for iv in interviews]
    state["quality_overview"] = {
        "overall_score": round(sum(scored) / len(scored), 1) if scored else 100.0,
        "total_questions": sum(iv.get("question_count", 0) for iv in interviews),
        "total_flagged": sum(1 for iv in interviews for a in iv.get("audits", []) if a.get("label") != "OK" and not a.get("human_unflagged")),
        "total_units": sum(len(iv.get("units", [])) for iv in interviews),
        "total_dropped": len(run_log.get("dropped_quotes", [])),
        "total_contaminated": sum(1 for iv in interviews for u in iv.get("units", []) if u.get("contaminated")),
        "injection_blocked": len(run_log.get("injection_blocks", [])),
        "degraded_interviews": sum(1 for iv in interviews if iv.get("degraded")),
    }
    _finalize_log(run_log, state)
    if progress_cb:
        progress_cb("done", total_iv, total_iv, {})
    return state


def pick_weakest_hypothesis(state: dict[str, Any]) -> dict[str, Any]:
    ev = state["evidence"]
    hyps = state["hypotheses"]
    def key(h):
        e = ev[h["id"]]
        return (
            0 if e["lean"] != "Supported" else 1,
            e["support_people_l2plus"], e["support_people_l3plus"], e["evidence_score"],
            -e["contaminated_share"],
        )
    return sorted(hyps, key=key)[0]


def segment_hint(state: dict[str, Any], hid: str) -> str:
    ivs = state["interviews"]
    seg_counts: dict[str, int] = {}
    for iv in ivs:
        seg_counts[iv.get("segment", "general")] = seg_counts.get(iv.get("segment", "general"), 0) + 1
    if not seg_counts:
        return "general"
    fewest = sorted(seg_counts.items(), key=lambda kv: (kv[1], kv[0]))[0][0]
    return fewest


def finalize_next_round(state: dict[str, Any], router: LLMRouter | None) -> dict[str, Any]:
    """Generate the next-round plan (1 LLM call) or deterministic fallback for the weakest hypothesis."""
    weak = pick_weakest_hypothesis(state)
    ev = state["evidence"][weak["id"]]
    hint = segment_hint(state, weak["id"])
    plan = None
    if router is not None and router.providers and router.mode != "offline":
        out, _rec = router.call_json("next_round", next_round_prompt(weak, ev, hint), NextRoundOut, interview_id=None)
        if out and out.get("plans"):
            p = out["plans"][0]
            if p.get("questions") and p.get("hypothesis_id") == weak["id"]:
                plan = {
                    "hypothesis_id": weak["id"], "target_segment": p.get("target_segment") or hint,
                    "why": p.get("why") or ev["lean_reason"], "questions": [q for q in p.get("questions", []) if q.strip()][:5],
                    "source": "llm",
                }
    if plan is None or len(plan.get("questions", [])) < 5:
        plan = heuristic_next_round(weak, {"target_segment": hint, "why": ev["lean_reason"]})
    plan["other_gaps"] = [
        {"hypothesis_id": h["id"], "text": h["text"], "lean": state["evidence"][h["id"]]["lean"],
         "gap": gap_text(state["evidence"][h["id"]])}
        for h in state["hypotheses"] if h["id"] != weak["id"]
    ]
    if router is not None and router.providers:
        _finalize_log(router.run_log, state)
    state["next_round"] = plan
    return plan


def gap_text(ev: dict[str, Any]) -> str:
    if ev["lean"] == LEAN_NO_EVIDENCE:
        return "No behavioural evidence (L2+). Run calls that ask for specific past behaviour."
    if ev["lean"] == "Supported":
        if ev["contradict_people_l2plus"] == 0:
            return "Supported, but no counter-evidence found yet — test the opposite in the next calls."
        return "Supported; confirm in another segment."
    if ev["lean"] == "Refuted":
        return "Refuted by L2+ behaviour; only revisit if you change the hypothesis."
    return "Mixed or thin (L2 only / few people); needs more calls focused on past behaviour and commitments."
