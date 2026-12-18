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
