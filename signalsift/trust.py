"""Trust panel: what this run used, and rule-based reasons not to trust it."""
from __future__ import annotations

from typing import Any


def trust_report(state: dict[str, Any], stress_by_h: dict[str, dict[str, Any]], session_calls: int = 0) -> dict[str, Any]:
    log = state.get("run_log", {}) or {}
    tot = log.get("totals", {}) or {}
    q = state.get("quality_overview", {}) or {}
    ivs = state.get("interviews", [])
    mode = state.get("mode")
    verified = sum(1 for iv in ivs for u in iv.get("units", []) if not u.get("outcome"))
    rejected = sum(len(iv.get("dropped_quotes", [])) for iv in ivs)
    reject_rate = rejected / (verified + rejected) if (verified + rejected) else 0.0
    providers = list((tot.get("by_provider") or {}).keys())
    warnings: list[str] = []
    segs: dict[str, int] = {}
    for iv in ivs:
        segs[iv.get("segment") or "general"] = segs.get(iv.get("segment") or "general", 0) + 1
    small = [f"{s} ({n})" for s, n in sorted(segs.items()) if n < 5]
    if small:
        warnings.append("Fewer than 5 people in a segment: " + ", ".join(small) + ". Treat segment-level reads as anecdotes.")
    for h in state.get("hypotheses", []):
        ev = state["evidence"][h["id"]]
        tsu = ev.get("total_support_units", 0)
        if tsu and ev.get("contaminated_support_units", 0) / tsu > 0.5:
            warnings.append(f"{h['id']}: more than half of the supporting answers were prompted by your question ({ev['contaminated_support_units']} of {tsu}).")
        st = stress_by_h.get(h["id"]) or {}
        if st.get("fragile_on"):
            names = ", ".join(p["person"] for p in st["fragile_on"])
            warnings.append(f"{h['id']}: the lean depends on one person ({names}).")
        if st.get("strangers_flip"):
            warnings.append(f"{h['id']}: counting only strangers changes the lean from {st['full_lean']} to {st['strangers_only_lean']}.")
        elif len(st.get("strangers_fragile_on") or []) == 1:
            warnings.append(f"{h['id']}: counting only strangers, the lean depends on one person ({st['strangers_fragile_on'][0]['person']}).")
    if reject_rate > 0.10:
        warnings.append(f"More than 10% of quotes were rejected ({rejected} of {verified + rejected}). The model may be paraphrasing.")
    if mode == "heuristic" or q.get("degraded_interviews"):
        warnings.append("Heuristic mode was on for some or all interviews: labels and quotes come from simple rules, not a model.")
    return {
        "mode": mode,
        "providers": providers,
        "build_calls": int(tot.get("calls_ok", 0)),
        "build_calls_failed": int(tot.get("calls_failed", 0)),
        "session_calls": session_calls,
        "prompt_tokens": int(tot.get("prompt_tokens", 0)),
        "completion_tokens": int(tot.get("completion_tokens", 0)),
        "retries": int(tot.get("retries", 0)),
        "fallbacks": int(tot.get("fallbacks", 0)),
        "schema_repairs": tot.get("schema_repairs"),
        "quotes_verified": verified,
        "quotes_rejected": rejected,
        "reject_rate": round(reject_rate, 3),
        "injection_blocked": int(tot.get("injection_blocks", 0)),
        "heuristic": mode == "heuristic" or bool(q.get("degraded_interviews")),
        "warnings": warnings,
    }
