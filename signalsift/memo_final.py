"""Decision memo for the 8-step flow. Plain markdown; no em dashes."""
from __future__ import annotations

from typing import Any

from .labels import level_name, question_name
from .rules import evaluate_rule, rule_sentence, verify_hash


def _fmt_time(s: float) -> str:
    s = int(s or 0)
    return f"{s // 60} min {s % 60:02d} s"


def _cell(s: Any) -> str:
    return str(s if s is not None else "").replace("|", "/").replace("\n", " ")


def build_final_memo(state: dict[str, Any], sess: dict[str, Any], stress_by_h: dict[str, Any], trust: dict[str, Any]) -> str:
    hyps = state["hypotheses"]
    ev_all = state["evidence"]
    rules = sess.get("rules", {})
    dec = sess.get("decisions", {})
    asks = sess.get("asks", [])
    L: list[str] = []
    L.append("# SignalSift decision memo")
    L.append("")
    if state.get("mode") == "cached":
        L.append(f"Demo data: {state.get('corpus_label', '')}")
        L.append("")
    calls_line = (f"{trust['build_calls']} AI calls when the run was built ({', '.join(p.capitalize() for p in trust['providers']) or 'no'} free tier); "
                  f"{trust['session_calls']} AI calls in this review session")
    L.append(f"- Active review time in this session (idle gaps over 90 s excluded): **{_fmt_time(sess.get('review_time_s', 0))}**")
    L.append(f"- {calls_line}; tokens {trust['prompt_tokens']:,} in and {trust['completion_tokens']:,} out")
    L.append(f"- Quotes verified: {trust['quotes_verified']}; quotes rejected: {trust['quotes_rejected']}")
    L.append("")
    L.append("## 1. Decisions at a glance")
    L.append("")
    L.append("| # | Hypothesis | Your rule result | Your prior | Your decision | Evidence shows | Went against? |")
    L.append("|---|---|---|---|---|---|---|")
    for h in hyps:
        hid = h["id"]
        rr = evaluate_rule(rules.get(hid), ev_all[hid])
        d = dec.get(hid, {})
        prior = f"{d.get('prior', '')} ({d.get('confidence', '')}%)" if d.get("prior") else ""
        decision = f"{d.get('choice', '')} ({d.get('segment', '')})" if d.get("choice") else ""
        against = "rule" if d.get("against_rule") else ("evidence" if d.get("override") else "no")
        L.append(f"| {hid} | {_cell(h['text'])} | {_cell(rr['explanation'])} | {_cell(prior)} | {_cell(decision)} | {_cell(ev_all[hid]['lean'])} | {against} |")
    L.append("")
    L.append("## 2. Per hypothesis")
    for h in hyps:
        hid = h["id"]
        ev = ev_all[hid]
        d = dec.get(hid, {})
        rule = rules.get(hid)
        rr = evaluate_rule(rule, ev)
        st = stress_by_h.get(hid, {})
        L.append("")
        L.append(f"### {hid}. {h['text']}")
        L.append("")
        L.append(f"- Kill rule: {rule_sentence(rule)}")
        if rule and not rule.get("skipped"):
            timing = f"; edited at {rule.get('edited_at')}" if rule.get("edited_at") else ""
            L.append(f"- Rule set at {rule.get('created_at', '')}{timing}; sha256 `{rule.get('sha256', '')[:16]}`; hash check {'ok' if verify_hash(rule) else 'FAILED'}")
        L.append(f"- Rule result: {rr['explanation']}")
        for ch in [c for c in sess.get("rule_changes", []) if c.get("hypothesis_id") == hid]:
            L.append(f"- **{ch['label']}** at {ch['changed_at']}: before \"{ch['before']}\" after \"{ch['after']}\"")
        if d.get("prior"):
            L.append(f"- Your prior (locked before seeing the evidence): {d['prior']}, {d.get('confidence', '')}% confident")
        if d.get("choice"):
            L.append(f"- Your decision: **{d['choice']}** ({d.get('segment', '')}); verdict {d.get('verdict', '')}")
            L.append(f"- Your reason: {d.get('reason', '')}")
        if d.get("override"):
            L.append(f"- You decided differently from {'your own rule' if d.get('against_rule') else 'the evidence'}: {d.get('override_note', '')}")
            L.append(f"  - Flagged because: {d.get('override_flag', '')}")
        L.append(f"- Evidence shows: {ev['lean']}. {ev['lean_reason']}")
        L.append(f"- People at past behaviour or more: {ev['support_people_l2plus']} for, {ev['contradict_people_l2plus']} against; "
                 f"{ev['contaminated_support_units']} of {ev['total_support_units']} supporting answers prompted by your question")
        notes = []
        if st.get("fragile_on"):
            notes.append("lean depends on " + ", ".join(p["person"] for p in st["fragile_on"]))
        if st.get("strangers_flip"):
            notes.append(f"strangers only: {st['strangers_only_lean']}")
        if st.get("strangers_fragile_on") and len(st["strangers_fragile_on"]) == 1:
            notes.append("strangers only, rests on " + st["strangers_fragile_on"][0]["person"])
        L.append(f"- Stress test: {'; '.join(notes) if notes else 'no single person or source group carries the lean'}")
        questions = d.get("questions_now") or d.get("questions")
        if questions:
            L.append("- Questions the agent asks now:")
            for q in questions:
                L.append(f"  - {q}")
        L.append("")
        L.append("Counter-evidence first:")
        L.append("")
        units = sorted(ev["units"], key=lambda u: (u["relation"] != "contradicts", bool(u.get("contaminated")), -u["ladder"]))
        L.append("| Unit | Person | Direction | Level | Counts | Quote |")
        L.append("|---|---|---|---|---|---|")
        for u in units:
            counts = "0 (prompted)" if u.get("contaminated") and u["ladder"] < 2 else ("half (prompted)" if u.get("contaminated") else "full")
            if u.get("polite_no") and not u.get("polite_no_overruled"):
                counts += ", polite no?"
            L.append(f"| {u['unit_id']} | {_cell(u['person'])} | {u['relation']} | {level_name(u['ladder'])} | {counts} | {_cell(u['quote'][:160])} |")
        if not units:
            L.append("| | | | | | No verified evidence mapped. |")
        ha = [a for a in asks if a["hypothesis_id"] == hid and a["status"] in ("approved", "released")]
        if ha:
            L.append("")
            L.append("Approved commitment asks:")
            for a in ha:
                L.append(f"- {a['person']}: {a['ask_type']}, {a['status']}{', outcome ' + a['outcome'] if a.get('outcome') else ''}")
    L.append("")
    L.append("## 3. What your questions did")
    L.append("")
    for iv in state["interviews"]:
        for a in iv.get("audits", []):
            if a.get("label") != "OK":
                st_ = "you un-flagged it" if a.get("human_unflagged") else question_name(a["label"])
                L.append(f"- {iv['id']} line {a['turn_id']}: \"{a['text'][:140]}\" ({st_}). Better: {a.get('rewrite', '')}")
    L.append("")
    L.append("## 4. Action log (Next Move)")
    L.append("")
    for e in sess.get("action_log", []):
        L.append(f"- {e['at']} {e['event']} {e['ask_id']} {e.get('outcome', '') or e.get('via', '')}")
    if not sess.get("action_log"):
        L.append("- No asks approved or released.")
    L.append("")
    L.append("## 5. Trust panel")
    L.append("")
    for w in trust["warnings"] or ["No warning rules fired."]:
        L.append(f"- {w}")
    L.append("")
    L.append("## 6. Limits")
    L.append("")
    L.append("- The agent labels, extracts, cites and argues the other side. Scores, rules and verdict checks are plain Python. You made every decision above.")
    L.append("- English only. Indirect politeness varies by culture; second-language speakers may be over-flagged as polite noes.")
    L.append("- Small samples: fewer than 5 people in a segment is an anecdote, not a pattern.")
    return "\n".join(L) + "\n"
