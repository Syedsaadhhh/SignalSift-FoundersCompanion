"""Headless keyless walk of the whole app (T1, T20) and the demo beats from the master prompt, section 8."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "streamlit_app.py")


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")

    def boom(*a, **k):  # any provider call during replay is a failure
        raise AssertionError("API call made during keyless replay")
    monkeypatch.setattr("signalsift.router.LLMRouter._call_provider", boom)


def nav(at: AppTest, i: int) -> AppTest:
    at.session_state["_pending_nav"] = at.session_state["nav"].__class__(f"{i + 1} " + ["Start", "Your rules", "Interviews", "What your questions did", "Evidence", "Decide", "Next move", "Memo"][i])
    return at.run()


def md_text(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def walk(video: bool = False) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    if video:
        at.query_params["video"] = "1"
    at.run()
    assert not at.exception
    at.button(key="try_demo").click().run()
    assert not at.exception
    return at


def decide_h2(at: AppTest) -> AppTest:
    at = nav(at, 5)
    at.selectbox(key="prior_H2").select("Supported").run()
    at.slider(key="conf_H2").set_value(80).run()
    at.button(key="lockprior_H2").click().run()
    t = md_text(at)
    assert "Result: <b>0</b>" in t and "Your own rule says: Drop." in t  # beat 2
    at.radio(key="choice_H2").set_value("Re-test").run()
    at.selectbox(key="seg_H2").select("agency / studio").run()
    at.text_area(key="reason_H2").input("Only agency owners came close; re-test with them using past-behaviour questions.").run()
    assert "going against your own rule" in md_text(at)
    at.text_area(key="onote_H2").input("Every yes was prompted, so the rule measured my questions, not demand. One more round.").run()
    at.button(key="save_H2").click().run()
    assert not at.exception
    d = at.session_state["sess"]["decisions"]["H2"]
    assert d["saved"] and d["override"] and d["against_rule"] and d["prior"] == "Supported" and d["confidence"] == 80  # beat 6
    return at


def test_T1_keyless_demo_full_flow_to_memo():
    at = walk()
    for i in range(1, 8):
        at = nav(at, i)
        assert not at.exception, f"step {i}"
    at = decide_h2(at)
    at = nav(at, 7)
    assert not at.exception
    t = md_text(at)
    assert "11 AI calls when the run was built (Groq free tier), 0 in this session" in t  # beat 8
    assert "Active review time" in t
    assert at.session_state["sess"]["session_calls"] == 0


def test_demo_beats_grey_out_stress_polite_no():
    at = walk()
    at = nav(at, 3)
    assert "7 answers said yes." in md_text(at)
    at.toggle(key="show_qeffect").set_value(True).run()
    assert "7 of 7 yeses came right after a question" in md_text(at)  # beat 1
    at = nav(at, 4)
    at.toggle(key="strangers_H1").set_value(True).run()
    t = md_text(at)
    assert "strangers only: Inconclusive" in t and "different from Supported" in t  # beat 3 (strangers-only flip)
    at.session_state["ev_h"] = "H2"
    at.run()
    assert "polite no?" in md_text(at)  # beat 5


def test_T8_next_move_reject_edit_approve_and_T9_accept_moves_to_committed():
    at = decide_h2(walk())
    at = nav(at, 6)
    asks = at.session_state["sess"]["asks"]
    assert len(asks) >= 3
    a1, a2, a3 = asks[0]["ask_id"], asks[1]["ask_id"], asks[2]["ask_id"]
    at.button(key=f"reject_{a2}").click().run()
    at.text_area(key=f"msg_{a3}").input("Hi, could we do 15 minutes next week? Edited by Amina.").run()
    at.button(key=f"edit_{a3}").click().run()
    at.button(key=f"approve_{a1}").click().run()
    at.button(key=f"rel_copy_{a1}").click().run()
    s = at.session_state["sess"]
    st_ = {a["ask_id"]: a["status"] for a in s["asks"]}
    assert st_[a1] == "released" and st_[a2] == "rejected" and st_[a3] == "planned"
    assert [a["ask_id"] for a in s["asks"] if a["status"] == "released"] == [a1]
    events = [(e["event"], e["ask_id"]) for e in s["action_log"]]
    assert events.index(("approved", a1)) < events.index(("release_logged", a1))
    at.button(key=f"out_Accepted_{a1}").click().run()
    assert "now has 1 Committed person" in md_text(at)  # beat 7
    assert at.session_state["sess"]["decisions"]["H2"].get("questions_now")
    ev = at.session_state["state"]["evidence"]["H2"]
    assert sum(1 for c in ev["cells"].values() if c.get("support_level") == 4) == 1


def test_T20_video_mode_hides_dev_expanders():
    at = walk(video=True)
    at = nav(at, 2)
    labels = [e.label for e in at.expander]
    assert not any(l.startswith("Run log") for l in labels)
    at = nav(at, 4)
    assert not any(l.startswith("Matrix view") for l in [e.label for e in at.expander])
    assert not at.exception


def test_T12_empty_one_line_and_unlabelled_inputs_do_not_crash():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.button(key="use_own").click().run()
    at.text_area(key="hyp_text").input("Founders spend hours on investor updates.").run()
    at.button(key="r_skip_H1").click().run()
    at = nav(at, 2)
    seen = []
    for txt in ["", "just one line", "I spent hours on updates last month.\nWould you use a tool for that?\nYes I would."]:
        at.text_area(key="paste_text").input(txt).run()
        at.button(key="paste_add").click().run()
        assert not at.exception
        seen.append(" ".join(w.value for w in at.warning) + " " + " ".join(i.value for i in at.info))
    assert "empty" in seen[0]
    assert "only one line" in seen[1]
    assert "could not find speaker labels" in seen[2]
    at.text_area(key="paste_text").input("Speaker 1: What did you do last month?\nSpeaker 2: I wrote the update in two hours.\nSpeaker 1: Then what?\nSpeaker 2: I sent it.").run()
    at.button(key="paste_add").click().run()
    assert not at.exception and len(at.session_state["pending"]) == 1
