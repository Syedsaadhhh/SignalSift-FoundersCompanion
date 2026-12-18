"""Checkpoint helpers: two questions back to the founder (templates, no LLM), three options
with their evidence, and the override check against the evidence and the founder's own rule."""
from __future__ import annotations

from typing import Any

from .constants import LEAN_NO_EVIDENCE
from .scoring import check_override

CHOICES = ["Build", "Re-test", "Drop"]
CHOICE_TO_VERDICT = {"Build": "Supported", "Re-test": "Inconclusive", "Drop": "Refuted"}
ALL_SEGMENTS = "all segments"


def _name(person: str) -> str:
    parts = (person or "").split("·", 1)
    n = parts[1] if len(parts) == 2 else parts[0]
    return n.split("(")[0].strip() or person


def segment_support(ev: dict[str, Any]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for c in (ev.get("cells") or {}).values():
        seg = c.get("segment") or "general"
        d = out.setdefault(seg, {"people": 0, "past_plus": 0, "prompted_only": 0, "against": 0})
        d["people"] += 1
        if c.get("support_level") is not None and c["support_level"] >= 2:
            d["past_plus"] += 1
        if c.get("contaminated_only"):
            d["prompted_only"] += 1
        if c.get("contradict_level") is not None and c["contradict_level"] >= 2:
            d["against"] += 1
    return out


def best_segment(ev: dict[str, Any]) -> str:
    segs = segment_support(ev)
    if not segs:
        return ALL_SEGMENTS
    return sorted(segs.items(), key=lambda kv: (-kv[1]["past_plus"], kv[1]["against"], kv[0]))[0][0]


def socratic_questions(hyp: dict[str, Any], ev: dict[str, Any], rule_res: dict[str, Any], stress: dict[str, Any]) -> list[str]:
    hid = hyp["id"]
    qs: list[str] = []
    if rule_res.get("set") and rule_res.get("passed") is False:
        qs.append(f"Before the calls you wrote: \"{rule_res['sentence']}\" The result is {rule_res['value_text']}. What has changed since you wrote it, apart from wanting it to be true?")
    if stress.get("fragile_on"):
        p = stress["fragile_on"][0]
        qs.append(f"{hid} rests on {_name(p['person'])} alone. Would you still believe it without them?")
    if stress.get("strangers_flip"):
        qs.append(f"Counting only strangers, {hid} goes from {stress['full_lean']} to {stress['strangers_only_lean']}. Will your customers be people who know you, or strangers?")
    elif len(stress.get("strangers_fragile_on") or []) == 1:
        p = stress["strangers_fragile_on"][0]
        qs.append(f"Counting only strangers, {hid} rests on {_name(p['person'])} alone. Would you still believe it without {_name(p['person'])}?")
    tot = ev.get("total_support_units", 0)
    cont = ev.get("contaminated_support_units", 0)
    if tot and cont / tot > 0.5:
        qs.append(f"{cont} of {tot} supporting answers came right after a question that suggested the answer or asked about the future. What would they have said to a neutral question about last month?")
    segs = segment_support(ev)
    with_past = [s for s, d in segs.items() if d["past_plus"]]
    if len(with_past) == 1 and len(segs) > 1:
        others = ", ".join(s for s in segs if s != with_past[0])
        qs.append(f"Only {with_past[0]} people showed past behaviour. Is your customer {with_past[0]}, or {others}?")
    if ev.get("lean") == LEAN_NO_EVIDENCE:
        qs.append("No one described actually doing this. What is the smallest real thing you could ask one of them to do this week?")
    if ev.get("contradict_people_l2plus"):
        qs.append(f"{ev['contradict_people_l2plus']} people described doing the opposite. What would have to be true for them to be customers too?")
    if not qs:
        qs.append("What evidence would make you change your mind on this one?")
    if len(qs) < 2:
        qs.append("If a stranger read only these quotes, what would they conclude?")
    return qs[:2]


def options(hyp: dict[str, Any], ev: dict[str, Any], rule_res: dict[str, Any], stress: dict[str, Any]) -> list[dict[str, Any]]:
    seg = best_segment(ev)
    segs = segment_support(ev)
    sd = segs.get(seg, {"past_plus": 0, "people": 0})
    if not sd["past_plus"]:
        seg = ALL_SEGMENTS  # never show a segment label that has no evidence behind it
    build_ev = [f"{ev.get('support_people_l2plus', 0)} people showed past behaviour or more, unprompted."]
    if sd["past_plus"]:
        build_ev.append(f"Strongest segment: {seg} ({sd['past_plus']} of {sd['people']} people).")
    else:
        build_ev.append("No segment has past behaviour behind it yet.")
    if ev.get("top_support"):
        build_ev.append(f"Best quote: \u201c{ev['top_support']['quote'][:120]}\u201d")
    retest_ev = [f"{ev.get('contaminated_support_units', 0)} of {ev.get('total_support_units', 0)} supporting answers were prompted by your question."]
    if stress.get("fragile_on") or stress.get("strangers_flip"):
        retest_ev.append("The lean is fragile in the stress test.")
    retest_ev.append("Next round: ask about last month, not about the future.")
    drop_ev = [f"{ev.get('contradict_people_l2plus', 0)} people showed behaviour against it."]
    if rule_res.get("set"):
        drop_ev.append(f"Your rule: {rule_res['explanation']}")
    if ev.get("top_counter"):
        drop_ev.append(f"Strongest counter: \u201c{ev['top_counter']['quote'][:120]}\u201d")
    return [
        {"choice": "Build", "title": f"Build for {seg}" if seg != ALL_SEGMENTS else "Build (no segment supported yet)", "segment": seg, "evidence": build_ev},
        {"choice": "Re-test", "title": "Re-test with new questions", "segment": seg, "evidence": retest_ev},
        {"choice": "Drop", "title": "Drop it", "segment": ALL_SEGMENTS, "evidence": drop_ev},
    ]


def decision_check(choice: str, segment: str, ev: dict[str, Any], rule_res: dict[str, Any]) -> dict[str, Any]:
    """Return whether an override reason is required, and why."""
    verdict = CHOICE_TO_VERDICT[choice]
    if ev.get("lean") == LEAN_NO_EVIDENCE and choice in ("Re-test", "Drop"):
        ev_flag, ev_note = False, ""  # with no behavioural evidence, re-testing or dropping matches the evidence
    else:
        ev_flag, ev_note = check_override(verdict, ev)
    against_rule = False
    rule_note = ""
    act = rule_res.get("action") if rule_res.get("set") else None
    if act:
        narrowed = segment not in (ALL_SEGMENTS, "", None)
        ok = (act == "Drop" and choice == "Drop") or (act == "Re-test" and choice == "Re-test") or (act == "Narrow" and narrowed and choice != "Drop")
        if not ok:
            against_rule = True
            rule_note = f"Your own rule says {act}, and you chose {choice}"
    notes = [n for n in (rule_note, ev_note) if n]
    return {"verdict": verdict, "override": bool(ev_flag or against_rule), "against_rule": against_rule,
            "against_evidence": bool(ev_flag), "note": "; ".join(notes),
            "prompt": "You're going against your own rule. Why?" if against_rule else ("You decided differently from the evidence. Why?" if ev_flag else "")}
