"""Acceptance tests added for the final build (T2, T12, T14 to T19 and helpers)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from signalsift.router import LLMRouter
from signalsift.schemas import ExtractionOut
from signalsift.scoring import person_weight, score_hypotheses

ROOT = Path(__file__).resolve().parents[1]


def _turns(pairs):
    out = []
    for i, (spk, text) in enumerate(pairs, start=1):
        out.append({"turn_id": i, "speaker": spk, "speaker_label": "Interviewer" if spk == "interviewer" else "P", "text": text})
    return out


# ---------------------------------------------------------------- T18 R5 weighting
def test_T18_prompted_past_behaviour_weighs_half():
    assert person_weight(None, 2) == 1.0          # Past behaviour weight 2 x 0.5
    assert person_weight(None, 3) == 1.5          # Spent time or money weight 3 x 0.5
    assert person_weight(None, 1) == 0.0          # prompted Opinion counts nothing
    assert person_weight(None, 0) == 0.0          # prompted Compliment counts nothing
    assert person_weight(2, 3) == 2.0             # clean evidence wins when larger
    hyp = [{"id": "H1", "text": "x", "keywords": []}]
    iv = {"id": "I1", "person": "P1", "segment": "s", "turns": [], "audits": [],
          "units": [{"unit_id": "I1-U1", "interview_id": "I1", "quote": "Last month I did it twice.", "ladder": 2,
                     "hypothesis_id": "H1", "relation": "supports", "verified": True, "contaminated": True}]}
    ev = score_hypotheses({"hypotheses": hyp, "interviews": [iv]})["H1"]
    assert ev["cells"]["I1"]["weight"] == 1.0
    assert ev["evidence_score"] == 1.0
    assert ev["support_people_l2plus"] == 0  # lean rule unchanged: prompted evidence never drives the lean


# ---------------------------------------------------------------- T19 strict schemas
def test_T19_extra_field_is_rejected_then_repaired_once():
    good = {"questions": [], "units": [{"turn_id": 2, "quote": "I spent three hours on it last month.", "ladder": 3}]}
    bad = {"questions": [], "units": [{"turn_id": 2, "quote": "I spent three hours on it last month.", "ladder": 3, "is_committed": True}]}
    with pytest.raises(Exception):
        ExtractionOut.model_validate(bad)
    replies = [json.dumps(bad), json.dumps(good)]
    log: dict = {}
    r = LLMRouter(mode="groq", groq_key="test", run_log=log, sleeper=lambda s: None)
    r._call_provider = lambda name, prompt: (replies.pop(0), 10, 10, "fake-model")
    out, rec = r.call_json("extract", "p", ExtractionOut, interview_id="I1")
    assert out is not None and rec["ok"] and rec["attempts"] == 2
    assert rec.get("schema_repairs") == 1


def test_T19_extra_field_twice_is_skipped_with_note():
    bad = {"questions": [], "units": [], "verdict": "Supported"}
    log: dict = {}
    r = LLMRouter(mode="groq", groq_key="test", run_log=log, sleeper=lambda s: None)
    r._call_provider = lambda name, prompt: (json.dumps(bad), 10, 10, "fake-model")
    out, rec = r.call_json("extract", "p", ExtractionOut, interview_id="I1")
    assert out is None
    assert any("failed validation" in (c.get("error") or "") for c in log["calls"])


# ---------------------------------------------------------------- shared demo fixtures
from signalsift.checks import effective_ladder, polite_no_phrase, price_reality  # noqa: E402
from signalsift.demo import DEMO_SOURCES, demo_rules, load_demo_state, rescore_state  # noqa: E402
from signalsift import ledger as L  # noqa: E402
from signalsift import nextmove as nm  # noqa: E402
from signalsift.rules import edit_rule, evaluate_rule, make_rule, rule_hash, skipped_rule, verify_hash  # noqa: E402
from signalsift.memo_final import build_final_memo  # noqa: E402
from signalsift.stress import stress_test  # noqa: E402
from signalsift.trust import trust_report  # noqa: E402


@pytest.fixture
def demo():
    return load_demo_state(ROOT)


# ---------------------------------------------------------------- T2 fabricated quotes -> Trust panel
def test_T2_three_fabricated_quotes_rejected_and_counted_in_trust_panel():
    from signalsift.pipeline import build_interview, run_pipeline
    text = ("Interviewer: Walk me through the last update you sent.\n"
            "Participant: Last month I spent about three hours pulling numbers from Stripe into a sheet.\n"
            "Interviewer: What did you do after that?\n"
            "Participant: I wrote it in a Google Doc and sent it to nine investors.\n")
    iv = build_interview("I1", "t", text, segment="s", person="P1 · Test")
    fake = {"questions": [], "units": [
        {"turn_id": 2, "quote": "Last month I spent about three hours pulling numbers from Stripe into a sheet.", "ladder": 3},
        {"turn_id": 2, "quote": "I would happily pay 200 euros a month for this tool.", "ladder": 4},
        {"turn_id": 4, "quote": "We already signed a letter of intent with your company.", "ladder": 4},
        {"turn_id": 4, "quote": "My whole team uses a custom dashboard every single day.", "ladder": 2},
    ]}
    r = LLMRouter(mode="groq", groq_key="test", sleeper=lambda s: None)
    r._call_provider = lambda name, prompt: (json.dumps(fake) if "TASK 1" in prompt else json.dumps({"mappings": [], "cases": []}), 5, 5, "fake")
    state = run_pipeline([{"id": "H1", "text": "Founders spend hours on updates", "keywords": ["hours"]}], [iv], r)
    tr = trust_report(state, {})
    assert tr["quotes_rejected"] == 3
    assert tr["quotes_verified"] == 1
    assert any("10% of quotes were rejected" in w for w in tr["warnings"])


# ---------------------------------------------------------------- T14 kill criteria lock
def test_T14_kill_rule_fails_on_demo_and_holds_where_expected(demo):
    rules = demo_rules()
    r2 = evaluate_rule(rules["H2"], demo["evidence"]["H2"])
    assert r2["passed"] is False and r2["action"] == "Drop"
    assert r2["explanation"] == "Result: 0. Your own rule says: Drop."
    r1 = evaluate_rule(rules["H1"], demo["evidence"]["H1"])
    assert r1["passed"] is True and r1["value"] == 5
    assert evaluate_rule(rules["H4"], demo["evidence"]["H4"])["set"] is False  # "no rule set" handled


def test_T14_rule_uses_half_weight_for_prompted_past_behaviour():
    ev = {"cells": {
        "A": {"segment": "x", "support_level": 2, "contaminated_level": None},
        "B": {"segment": "x", "support_level": None, "contaminated_level": 2},
        "C": {"segment": "x", "support_level": None, "contaminated_level": 1},
        "D": {"segment": "y", "support_level": 3, "contaminated_level": None},
    }}
    r = make_rule("H1", 2, 10, "x", 2, "", "Drop", created_at="2026-12-14T10:14:00Z")
    res = evaluate_rule(r, ev)
    assert res["value"] == 1.5 and res["passed"] is False
    assert evaluate_rule(make_rule("H1", 2, 10, "any segment", 2, "", "Drop"), ev)["value"] == 2.5


def test_T14_edit_after_run_is_logged_and_hash_matches_memo(demo):
    rules = demo_rules()
    old = rules["H2"]
    assert verify_hash(old) and old["sha256"] == rule_hash(old)
    new, entry = edit_rule(old, {"threshold": 1}, after_data=True, edited_at="2026-12-18T12:00:00Z")
    assert entry["label"] == "Rule changed after seeing data" and entry["after_data"] is True
    assert entry["before_sha256"] == old["sha256"] and entry["after_sha256"] == new["sha256"] != old["sha256"]
    rules["H2"] = new
    sess = {"rules": rules, "rule_changes": [entry], "decisions": {}, "asks": [], "action_log": [], "review_time_s": 61}
    st = {h["id"]: stress_test(demo["evidence"][h["id"]], DEMO_SOURCES) for h in demo["hypotheses"]}
    memo = build_final_memo(demo, sess, st, trust_report(demo, st))
    assert new["sha256"][:16] in memo and "Rule changed after seeing data" in memo and "hash check ok" in memo
    assert "No rule set." in memo
    assert skipped_rule("H9")["skipped"] is True


# ---------------------------------------------------------------- T15 stress test
def _cells(spec):
    return {"cells": {k: {"person": k, "segment": "s", "has_evidence": True, "support_level": v[0], "contradict_level": v[1], "source_tag": "x"} for k, v in spec.items()}}


def test_T15_leave_one_out_flip():
    ev = _cells({"A": (3, None), "B": (2, None), "C": (None, None)})
    out = stress_test(ev, {"A": "Cold outreach", "B": "Cold outreach", "C": "Cold outreach"})
    assert out["full_lean"] == "Supported"
    assert {p["interview_id"] for p in out["fragile_on"]} == {"A", "B"}


def test_T15_strangers_only_flip_and_unknown_is_not_a_stranger(demo):
    out = stress_test(demo["evidence"]["H1"], DEMO_SOURCES)
    assert out["full_lean"] == "Supported" and out["strangers_only_lean"] == "Inconclusive" and out["strangers_flip"]
    assert out["fragile_on"] == []  # non-fragile: no single person flips H1 with everyone counted
    ev = _cells({"A": (3, None), "B": (3, None), "C": (3, None)})
    out2 = stress_test(ev, {"A": "Unknown", "B": "Cold outreach"})
    assert "A" in out2["excluded_non_strangers"] and "C" in out2["unknown_sources"]
    assert out2["strangers_count"] == 1


def test_T15_non_fragile_case_has_no_warning():
    ev = _cells({k: (3, None) for k in "ABCDE"})
    out = stress_test(ev, {k: "Community" for k in "ABCDE"})
    assert out["fragile_on"] == [] and not out["strangers_flip"]


# ---------------------------------------------------------------- T16 price reality check
def test_T16_hypothetical_price_range_and_spent_price_unchanged():
    p = price_reality("I'd pay 50 a month for that", 0)
    assert p["hypothetical"] and p["low"] == 19 and p["high"] == 37
    p2 = price_reality("We pay an accountant about $200 a month", 3)
    assert not p2["hypothetical"] and p2["low"] == p2["high"] == 200.0
    assert price_reality("I'd pay €50 per month", 1)["currency"] == "€"


# ---------------------------------------------------------------- T17 polite-no detector
def test_T17_polite_no_capped_at_opinion_and_overrulable():
    assert polite_no_phrase("Let me know when it's ready!").lower().startswith("let me know")
    assert polite_no_phrase("Last quarter I spent probably five hours on it") == ""
    u = {"quote": "Let me know when it's ready", "ladder": 2, "polite_no": "Let me know when it's ready"}
    assert effective_ladder(u) == 1
    u["polite_no_overruled"] = True
    assert effective_ladder(u) == 2


# ---------------------------------------------------------------- T8 / T9 next move + ledger
def _decide_h2(state):
    return {"H2": {"saved": True, "choice": "Re-test", "segment": "agency / studio"}}


def test_T8_only_approved_is_released_log_first_nothing_sent(demo):
    asks = nm.plan_asks(demo, _decide_h2(demo))
    assert len(asks) >= 3 and all(a["status"] == nm.PLAN for a in asks)
    log = []
    a, b, c = asks[:3]
    nm.reject(a, log)
    nm.edit(b, "Edited text, please reply.", log)
    nm.approve(c, log)
    with pytest.raises(PermissionError):
        nm.release(a, log)
    with pytest.raises(PermissionError):
        nm.release(b, log)
    out = nm.release(c, log)
    assert out["sent_by_app"] is False and out["mailto"].startswith("mailto:?")
    assert [x["event"] for x in log][-1] == "release_logged"
    assert [x for x in asks if x["status"] == nm.RELEASED] == [c]


def test_T9_accepted_moves_person_to_committed_but_import_is_history_only(demo):
    log = []
    asks = nm.plan_asks(demo, _decide_h2(demo))
    a = asks[0]
    baseline = L.summarize(demo)
    nm.approve(a, log)
    nm.release(a, log)
    nm.record_outcome(demo, a, "Accepted", log)
    rescore_state(demo)
    assert demo["evidence"]["H2"]["cells"][a["interview_id"]]["support_level"] == 4
    led = L.build_ledger(demo, {"rules": demo_rules(), "sources": DEMO_SOURCES, "decisions": _decide_h2(demo), "asks": asks,
                                "action_log": log, "corrections": [], "baseline": baseline})
    text = L.dumps(led)
    fresh = load_demo_state(ROOT)
    res = L.apply_ledger(fresh, L.loads(text))
    assert fresh["evidence"]["H2"]["cells"][a["interview_id"]]["support_level"] != 4
    assert any("not counted as evidence" in x for x in res["changes"])
    with pytest.raises(ValueError):
        L.loads("{not json")


def test_T10_committed_only_from_verified_quote_or_recorded_outcome(demo):
    for iv in demo["interviews"]:
        for u in iv["units"]:
            if u.get("ladder", 0) >= 4:
                assert u.get("outcome") or u.get("verified")


# ---------------------------------------------------------------- T13 secrets scan
def test_T13_secrets_scan_clean():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "secrets_scan.py")], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout
