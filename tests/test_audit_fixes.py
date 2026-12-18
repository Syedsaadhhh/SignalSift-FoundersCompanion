"""Regression tests for the consolidated audit Block 1 fixes."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from signalsift.checkpoint import ALL_SEGMENTS, decision_check, options
from signalsift.demo import DEMO_SOURCES, demo_rules, load_demo_state, rescore_state
from signalsift import ledger as L
from signalsift import nextmove as nm
from signalsift.router import LLMRouter
from signalsift.rules import edit_rule, evaluate_rule, rule_hash, verify_hash
from signalsift.stress import stress_test

ROOT = Path(__file__).resolve().parents[1]


def test_env_keys_are_opt_in(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "server-gemini-secret")
    monkeypatch.setenv("GROQ_API_KEY", "server-groq-secret")
    r = LLMRouter(mode="auto", gemini_key="", groq_key="")
    assert r.providers == []
    assert r.gemini_key == r.groq_key == ""
    owner = LLMRouter(mode="auto", use_env_keys=True)
    assert owner.providers == ["groq", "gemini"]


def test_next_move_templates_are_neutral_and_use_state_persona():
    state = load_demo_state(ROOT)
    asks = nm.plan_asks(state, {"H2": {"saved": True, "choice": "Re-test", "segment": "agency / studio"}})
    assert asks
    combined = "\n".join(a["message"] for a in asks)
    assert "29 EUR" not in combined and "10 early spots" not in combined and "5 founders" not in combined
    assert combined.count("Amina") == len(asks)  # demo founder comes only from state
    own = copy.deepcopy(state)
    own.pop("founder", None)
    own["interviews"][0]["person"] = "U1"
    own["evidence"]["H2"]["cells"]["I1"]["person"] = "U1"
    asks2 = nm.plan_asks(own, {"H2": {"saved": True, "choice": "Re-test", "segment": "all segments"}})
    msg = next(a["message"] for a in asks2 if a["interview_id"] == "I1")
    assert "Hi U1" not in msg and "Amina" not in msg and "Hi Participant 1" in msg


def test_no_evidence_options_and_override_logic():
    state = load_demo_state(ROOT)
    ev = state["evidence"]["H2"]
    h = next(x for x in state["hypotheses"] if x["id"] == "H2")
    rr = evaluate_rule(demo_rules()["H2"], ev)
    st = stress_test(ev, DEMO_SOURCES)
    opts = options(h, ev, rr, st)
    assert opts[0]["title"] == "Build (no segment supported yet)" and opts[0]["segment"] == ALL_SEGMENTS
    retest = decision_check("Re-test", ALL_SEGMENTS, ev, {"set": False})
    drop = decision_check("Drop", ALL_SEGMENTS, ev, {"set": False})
    assert not retest["override"] and not drop["override"]
    against_rule = decision_check("Re-test", ALL_SEGMENTS, ev, rr)
    assert against_rule["against_rule"] and ".;" not in against_rule["note"]


def test_accepted_followup_is_l2_but_pilot_is_committed():
    state = load_demo_state(ROOT)
    iv = state["interviews"][0]
    base = {"ask_id": "H2-I1-x", "hypothesis_id": "H2", "interview_id": iv["id"], "person": iv["person"],
            "segment": iv["segment"], "best_level": 0, "message": "x", "quote": "x", "status": nm.RELEASED,
            "edited": False, "outcome": None, "released_via": "copy"}
    follow = {**base, "ask_type": nm.FOLLOWUP}
    nm.record_outcome(state, follow, "Accepted", [])
    assert next(u for u in iv["units"] if u.get("ask_id") == follow["ask_id"])["ladder"] == 2
    follow["ask_id"] = "H2-I1-pilot"
    follow["ask_type"] = nm.PILOT
    follow["outcome"] = None
    nm.record_outcome(state, follow, "Accepted", [])
    assert next(u for u in iv["units"] if u.get("ask_id") == follow["ask_id"])["ladder"] == 4


def test_rule_edit_preserves_lock_time_deadline_and_hashes_edit_time():
    old = demo_rules()["H2"]
    new, entry = edit_rule(old, {"threshold": 2}, after_data=True, edited_at="2026-12-18T12:00:00Z")
    assert new["created_at"] == old["created_at"]
    assert new["deadline"] == old["deadline"]
    assert new["edited_at"] == "2026-12-18T12:00:00Z"
    assert verify_hash(new) and new["sha256"] == rule_hash(new)
    assert entry["before_sha256"] == old["sha256"]


def _ledger_with_outcome():
    state = load_demo_state(ROOT)
    decisions = {"H2": {"prior": "Supported", "confidence": 80, "prior_locked": True, "saved": True,
                         "choice": "Re-test", "segment": "agency / studio", "verdict": "Inconclusive",
                         "reason": "Test again with neutral questions.", "override": True, "against_rule": True,
                         "override_note": "The yeses were prompted.", "override_flag": "rule", "questions": [],
                         "rule_sha256": demo_rules()["H2"]["sha256"], "saved_at": "2026-12-18T10:00:00Z"}}
    asks = nm.plan_asks(state, decisions)
    a = asks[0]
    a.update(status=nm.RELEASED, outcome="Accepted", released_via="copy", released_at="2026-12-18T10:01:00Z")
    led = L.build_ledger(state, {"rules": demo_rules(), "sources": DEMO_SOURCES, "decisions": decisions, "asks": asks,
                                 "action_log": [], "corrections": [], "baseline": L.summarize(state)})
    return state, decisions, led, a


def test_ledger_validates_restores_decisions_but_does_not_replay_outcomes():
    state, decisions, led, ask = _ledger_with_outcome()
    parsed = L.loads(L.dumps(led))
    fresh = load_demo_state(ROOT)
    res = L.apply_ledger(fresh, parsed)
    assert res["decisions"]["H2"]["prior"] == "Supported"
    assert res["decisions"]["H2"]["confidence"] == 80
    assert fresh["evidence"]["H2"]["cells"][ask["interview_id"]]["support_level"] != 4
    assert any("not counted as evidence" in x for x in res["changes"])
    bad = copy.deepcopy(led)
    bad["asks"] = ["not an ask"]
    with pytest.raises(ValueError, match="invalid field"):
        L.loads(json.dumps(bad))
    extra = copy.deepcopy(led)
    extra["asks"][0]["forged"] = True
    with pytest.raises(ValueError, match="invalid field"):
        L.loads(json.dumps(extra))


def test_orphan_ask_is_dropped_and_cannot_crash_outcome():
    state, _, led, _ = _ledger_with_outcome()
    led["asks"][0]["interview_id"] = "MISSING"
    res = L.apply_ledger(load_demo_state(ROOT), L.loads(L.dumps(led)))
    assert res["orphans"] == 1 and all(a["interview_id"] != "MISSING" for a in res["asks"])
    orphan = {**led["asks"][0], "status": nm.RELEASED, "outcome": None}
    with pytest.raises(LookupError, match="not in the current run"):
        nm.record_outcome(state, orphan, "Accepted", [])
