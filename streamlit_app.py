"""SignalSift: the decision step after your discovery calls.

8 steps: Start, Your rules, Interviews, What your questions did, Evidence, Decide, Next move, Memo.
The demo replays demo_data/cached_run.json (built live on Groq free tier, 0 API calls on replay).
The model labels, extracts, cites and argues the other side. Rules, scores and verdict checks are
plain Python. The founder decides. The app never sends messages.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import html
import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# No .env loading here: a visitor's run only ever uses keys pasted in this session.

st.set_page_config(page_title="SignalSift: did you ask them to say yes?", page_icon="◒", layout="wide", initial_sidebar_state="collapsed")

from signalsift.checkpoint import ALL_SEGMENTS, decision_check, options, socratic_questions  # noqa: E402
from signalsift.constants import LEAN_NO_EVIDENCE, QUOTE_THRESHOLD, VERSION  # noqa: E402
from signalsift.demo import DEMO_RULE_TIME, demo_rules, load_demo_state, prepare_state, rescore_state  # noqa: E402
from signalsift.intake import check_transcript  # noqa: E402
from signalsift.labels import LEVEL_HELP, LEVEL_NAMES, SOURCES, STRANGER_SOURCES, level_name, question_name  # noqa: E402
from signalsift import ledger as ledger_mod  # noqa: E402
from signalsift.memo import memo_to_pdf  # noqa: E402
from signalsift.memo_final import build_final_memo  # noqa: E402
from signalsift import nextmove as nm  # noqa: E402
from signalsift.pipeline import build_interview, finalize_next_round, run_pipeline  # noqa: E402
from signalsift.preprocess import extract_text_from_bytes, parse_hypotheses  # noqa: E402
from signalsift.router import LLMRouter  # noqa: E402
from signalsift.rules import ACTIONS, ANY_SEGMENT, edit_rule, evaluate_rule, make_rule, rule_sentence, skipped_rule  # noqa: E402
from signalsift.stress import stress_test  # noqa: E402
from signalsift.theme import CSS  # noqa: E402
from signalsift.trust import trust_report  # noqa: E402

STEPS = ["Start", "Your rules", "Interviews", "What your questions did", "Evidence", "Decide", "Next move", "Memo"]
NAV = [f"{i + 1} {s}" for i, s in enumerate(STEPS)]
PRIOR_VERDICTS = ["Supported", "Inconclusive", "Refuted"]
LEAN_TEXT = {"Supported": "Supported", "Refuted": "Refuted", "Inconclusive": "Inconclusive", LEAN_NO_EVIDENCE: "No behavioural evidence"}
LEAN_PILL = {"Supported": "ss-pill-ok", "Refuted": "ss-pill-warn", "Inconclusive": "ss-pill-warn", LEAN_NO_EVIDENCE: "ss-pill-neutral"}

DARK = r"""
<style>
:root {
  --font-display: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --bg: #0d1526; --surface: #16223a; --surface-2: #1a2843; --surface-3: #22324f;
  --border: #2a3a58; --border-strong: #3a4c6e;
  --text: #e8edf5; --text-2: #9fb0c8; --text-3: #8496b0;
  --accent: #f2b13c; --accent-2: #d99a28; --accent-soft: rgba(242,177,60,.12); --accent-line: rgba(242,177,60,.45);
  --danger: #f2b13c; --danger-soft: rgba(242,177,60,.12); --warn: #f2b13c; --warn-soft: rgba(242,177,60,.12);
  --info: #9fb0c8; --info-soft: rgba(159,176,200,.10); --purple: #9fb0c8; --purple-soft: rgba(159,176,200,.10);
  --good: #7ee0a1;
  --l0: #22324f; --l0-fg: #9fb0c8; --l1: #2f4163; --l1-fg: #e8edf5;
  --l2: rgba(126,224,161,.30); --l2-fg: #e8edf5; --l3: rgba(126,224,161,.62); --l3-fg: #0d1526; --l4: #7ee0a1; --l4-fg: #0d1526;
  --shadow: none; --shadow-sm: none;
}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none !important; }
.ss-title { font-weight: 650; letter-spacing: -0.015em; }
.ss-hero { font-size: 2.6rem; line-height: 1.12; font-weight: 700; letter-spacing: -0.02em; margin: 1.4rem 0 .6rem 0; }
.ss-hero em { font-style: normal; color: var(--accent); }
.ss-how { color: var(--text-2); font-size: .98rem; line-height: 1.8; margin: .8rem 0 1.2rem 0; }
.ss-how b { color: var(--text); }
.ss-steps8 { display: flex; gap: 4px; margin: .4rem 0 .2rem 0; }
.ss-steps8 div { flex: 1; height: 5px; border-radius: 3px; background: var(--surface-3); }
.ss-steps8 div.on { background: var(--accent); }
.ss-steps8 div.done { background: var(--text-2); }
.ss-stepname { font-size: .78rem; color: var(--text-2); margin-bottom: .3rem; }
.ss-stepname b { color: var(--accent); }
.ss-ask { border-left: 3px solid var(--accent); }
.ss-rule { background: var(--accent-soft); border: 1px solid var(--accent-line); border-radius: 10px; padding: .8rem 1rem; margin: .4rem 0 .6rem 0; }
.ss-rule b { color: var(--accent); }
.ss-good-txt { color: var(--good); font-weight: 600; }
.ss-grey { color: var(--text-3) !important; text-decoration: line-through; text-decoration-color: rgba(159,176,200,.6); }
.ss-yes { border: 1px solid var(--border); border-radius: 8px; padding: .5rem .7rem; margin: .3rem 0; font-size: .92rem; }
.ss-yes.ss-prompted { opacity: .55; }
.ss-chip { display: inline-block; font-size: .72rem; padding: 1px 8px; border-radius: 999px; border: 1px solid var(--accent-line); color: var(--accent); margin-left: 6px; }
.ss-chip-g { border-color: rgba(126,224,161,.5); color: var(--good); }
.ss-chip-n { border-color: var(--border-strong); color: var(--text-2); }
.ss-qcard { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: .8rem 1rem; margin: .5rem 0; }
.ss-opt3 { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: .7rem .9rem; height: 100%; }
.ss-opt3 h4 { margin: 0 0 .3rem 0; font-size: 1rem; }
.ss-opt3 li { font-size: .84rem; color: var(--text-2); }
.ss-turn-hi mark, mark { background: rgba(242,177,60,.35); color: var(--text); }
.ss-levels { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin: .4rem 0 .6rem 0; }
.ss-levels > div { background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: .45rem .5rem; text-align: center; }
.ss-levels .n { font-size: 1.3rem; font-weight: 700; }
.ss-levels .l { font-size: .72rem; color: var(--text-2); }
.ss-levels .strong .n { color: var(--good); }
table.ss-tbl { width: 100%; border-collapse: collapse; font-size: .85rem; }
table.ss-tbl td, table.ss-tbl th { padding: 5px 8px; border-bottom: 1px solid var(--border); text-align: left; }
</style>
"""


# --------------------------------------------------------------------------- helpers
def h(s: str) -> None:
    st.markdown("".join(line.strip() for line in s.strip().splitlines()), unsafe_allow_html=True)


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""))


def pill(text: str, cls: str = "ss-pill-neutral") -> str:
    return f'<span class="ss-pill {cls}">{esc(text)}</span>'


def name_of(person: str) -> str:
    parts = (person or "").split("·", 1)
    n = parts[1] if len(parts) == 2 else parts[0]
    return n.split("(")[0].strip() or person


def video_mode() -> bool:
    try:
        return st.query_params.get("video") == "1"
    except Exception:
        return False


def fmt_time(s: float) -> str:
    s = int(s or 0)
    return f"{s // 60} min {s % 60:02d} s"


IDLE_CAP_S = 90  # gaps longer than this between interactions are not counted as active time


def go(step: int) -> None:
    st.session_state["_pending_nav"] = NAV[step]
    st.rerun()


def new_sess() -> dict[str, Any]:
    return {"rules": {}, "rule_changes": [], "sources": {}, "decisions": {}, "asks": [], "action_log": [],
            "corrections": [], "baseline": {}, "review_time_s": 0.0, "timer_started": False, "timer_last": 0.0,
            "timer_frozen": False, "prev_round": None, "session_calls": 0}


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("state", None)
    ss.setdefault("sess", new_sess())
    ss.setdefault("nav", NAV[0])
    ss.setdefault("flow", None)  # "demo" | "own"
    ss.setdefault("pending", [])
    ss.setdefault("ingested", [])
    ss.setdefault("next_uid", 1)
    ss.setdefault("hyp_text", "")
    ss.setdefault("run_mode", "Live run (free tiers)")
    ss.setdefault("gemini_key_in", "")
    ss.setdefault("groq_key_in", "")
    ss.setdefault("focus", {})
    ss.setdefault("show_qeffect", False)
    ss.setdefault("released", {})


def sess() -> dict[str, Any]:
    return st.session_state["sess"]


def start_timer() -> None:
    s = sess()
    if not s["timer_started"]:
        s["timer_started"] = True
        s["timer_last"] = time.time()


def tick() -> None:
    s = sess()
    if s["timer_started"] and not s["timer_frozen"]:
        now = time.time()
        gap = now - s["timer_last"]
        if 0 < gap <= IDLE_CAP_S:
            s["review_time_s"] += gap
        s["timer_last"] = now


def mark_export() -> None:
    """Record the active time at memo export. The timer keeps running afterwards."""
    tick()
    sess()["exported_at_s"] = round(sess()["review_time_s"], 1)


def load_demo() -> None:
    st.session_state["state"] = load_demo_state(ROOT)
    s = new_sess()
    s["rules"] = demo_rules()
    from signalsift.demo import DEMO_SOURCES
    s["sources"] = dict(DEMO_SOURCES)
    s["baseline"] = ledger_mod.summarize(st.session_state["state"])
    st.session_state["sess"] = s
    st.session_state["flow"] = "demo"
    st.session_state["focus"] = {}
    st.session_state["show_qeffect"] = False
    st.session_state["released"] = {}
    for k in list(st.session_state.keys()):
        if k.startswith(("prior_", "conf_", "choice_", "seg_", "reason_", "onote_", "msg_", "strangers_", "src_")):
            del st.session_state[k]
    start_timer()


def stress_all(state: dict) -> dict[str, dict]:
    return {hh["id"]: stress_test(state["evidence"][hh["id"]], sess()["sources"]) for hh in state["hypotheses"]}


def current_trust(state: dict) -> dict:
    return trust_report(state, stress_all(state), session_calls=sess().get("session_calls", 0))


def apply_sources(state: dict) -> None:
    for iv in state["interviews"]:
        iv["source_tag"] = sess()["sources"].get(iv["id"], "Unknown")
    rescore_state(state)


def rule_time(ts: str) -> str:
    try:
        d = dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        return d.strftime("%a %d %b, %H:%M UTC")
    except Exception:
        return ts


# --------------------------------------------------------------------------- shared renderers
def level_chip(u: dict) -> str:
    lvl = int(u.get("ladder", 0))
    cls = "ss-chip ss-chip-g" if lvl >= 2 and not u.get("contaminated") else "ss-chip ss-chip-n"
    return f'<span class="{cls}">{esc(level_name(lvl))}</span>'


def counts_text(u: dict) -> str:
    if u.get("outcome"):
        return "recorded outcome, counts in full"
    if u.get("contaminated"):
        return "prompted by your question, counts 0" if int(u.get("ladder", 0)) < 2 else "prompted by your question, counts half"
    return "counts in full"


def quote_html(u: dict) -> str:
    grey = bool(u.get("contaminated")) and not u.get("outcome")
    qcls = "ss-quote-text ss-grey" if grey else "ss-quote-text"
    chips = level_chip(u)
    if u.get("polite_no") and not u.get("polite_no_overruled"):
        chips += f'<span class="ss-chip">polite no? "{esc(u["polite_no"])}"</span>'
    if u.get("outcome"):
        chips += '<span class="ss-chip ss-chip-g">recorded by you</span>'
    pc = u.get("price_check")
    price = ""
    if pc:
        price = f'<div class="ss-quote-meta">Price check: {esc(pc["note"])}{(" Source: " + esc(pc.get("source", ""))) if pc.get("hypothetical") else ""}</div>'
    verified = "recorded outcome" if u.get("outcome") else f"quote found in transcript ({float(u.get('verify_score', 100)):.0f}% match), line {u.get('turn_id', '?')}"
    reason = f' · {esc(u.get("contamination_reason", ""))}' if grey else ""
    return (f'<div class="ss-quote"><div class="{qcls}">&ldquo;{esc(u.get("quote", ""))}&rdquo;</div>'
            f'<div class="ss-quote-meta">{esc(name_of(u.get("person", "")))} · {chips} · {esc(counts_text(u))} · {verified}{reason}</div>{price}</div>')


def transcript_html(iv: dict, focus: dict | None = None) -> str:
    q_by = {a["turn_id"]: a for a in iv.get("audits", [])}
    out = []
    for t in iv.get("turns", []):
        text = t.get("text", "")
        cls = "ss-turn " + ("ss-turn-int" if t.get("speaker") == "interviewer" else "ss-turn-ee")
        body = esc(text)
        tag = ""
        if t.get("speaker") == "interviewer":
            a = q_by.get(t["turn_id"])
            if a and a.get("human_unflagged"):
                tag = " " + pill("you un-flagged this", "ss-pill-neutral")
            elif a and a.get("label") != "OK":
                tag = " " + pill(question_name(a["label"]), "ss-pill-warn")
        if focus and focus.get("turn_id") == t["turn_id"] and t.get("speaker") == "interviewee":
            q = focus.get("quote", "")
            i = text.find(q)
            if i >= 0:
                body = esc(text[:i]) + f"<mark>{esc(q)}</mark>" + esc(text[i + len(q):])
            cls += " ss-turn-hi"
        role = "Interviewer" if t.get("speaker") == "interviewer" else name_of(iv.get("person", "Participant"))
        out.append(f'<div class="{cls}"><div class="ss-turn-id">{t["turn_id"]}</div><div><span class="ss-turn-role">{esc(role)}</span>{tag}<br>{body}</div></div>')
    urls = iv.get("source_urls") or []
    links = " · ".join(f'<a href="{esc(u)}" target="_blank">{esc(u.split("//")[-1][:60])}</a>' for u in urls)
    foot = f'<div class="ss-muted" style="margin-top:.4rem">{esc(iv.get("provenance_label") or iv.get("provenance", ""))}</div>'
    if links:
        foot += f'<div class="ss-muted">Public sources: {links}</div>'
    return "".join(out) + foot


def show_source(state: dict, key: str) -> None:
    f = st.session_state["focus"].get(key)
    if not f:
        return
    iv = next((x for x in state["interviews"] if x["id"] == f["interview_id"]), None)
    if iv is None or f.get("turn_id") is None:
        return
    with st.container(border=True):
        h(f'<div class="ss-kicker">Source: {esc(iv["id"])} · {esc(iv.get("person", ""))}</div>')
        h(transcript_html(iv, f))


def quote_row(state: dict, u: dict, key: str, allow_polite: bool = True) -> None:
    c1, c2 = st.columns([1, 0.2])
    with c1:
        h(quote_html(u))
        if u.get("turn_id") is not None:
            h(f'<details class="ss-source-inline"><summary>Source transcript line {u.get("turn_id")}</summary><div><mark>{esc(u.get("quote", ""))}</mark></div></details>')
    with c2:
        if allow_polite and u.get("polite_no"):
            lbl = "Not a polite no" if not u.get("polite_no_overruled") else "Mark polite no"
            if st.button(lbl, key=f"pn_{key}_{u['unit_id']}", width="stretch", help="Overrule the polite-no cap. Saved in your ledger."):
                toggle_polite(state, u["unit_id"])


def toggle_polite(state: dict, unit_id: str) -> None:
    for iv in state["interviews"]:
        for u in iv.get("units", []):
            if u.get("unit_id") == unit_id:
                u["polite_no_overruled"] = not u.get("polite_no_overruled", False)
                sess()["corrections"].append({"kind": "polite_no", "interview_id": iv["id"], "unit_id": unit_id,
                                              "overruled": u["polite_no_overruled"], "phrase": u.get("polite_no", ""),
                                              "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    rescore_state(state)
    st.rerun()


def locked(msg: str, step: int, button: str) -> None:
    h(f'<div class="ss-card ss-lock"><div class="ss-title" style="font-size:1.4rem">{esc(msg)}</div></div>')
    if st.button(button, type="primary", key=f"lock_{step}_{button}"):
        go(step)


def header(title: str, sub: str = "") -> None:
    h(f'<div style="margin-top:.4rem"><div class="ss-title" style="font-size:1.7rem">{esc(title)}</div>'
      + (f'<div class="ss-sub">{sub}</div>' if sub else "") + "</div>")


def next_button(step: int, label: str) -> None:
    st.markdown("")
    if st.button(label, type="primary", key=f"next_{step}"):
        go(step)


# --------------------------------------------------------------------------- trust panel
def trust_panel(state: dict, compact: bool = False) -> None:
    tr = current_trust(state)
    prov = ", ".join(p.capitalize() for p in tr["providers"]) or "none"
    if tr["mode"] == "cached":
        where = f"Replay of a live run: {tr['build_calls']} free AI calls on {prov} free tier when it was built. {tr['session_calls']} AI calls in this session."
    elif tr["heuristic"]:
        where = "Offline rule-based mode: no AI model was called."
    else:
        where = f"Live run: {tr['build_calls']} free AI calls ({prov})."
    rep = tr["schema_repairs"]
    rep_txt = "not recorded in this cached run" if rep is None else str(rep)
    with st.container(border=True):
        h(f'<div class="ss-kicker">Trust panel</div><div style="font-size:.95rem">{esc(where)}</div>'
          f'<div class="ss-muted" style="margin-top:.25rem">Tokens {tr["prompt_tokens"]:,} in, {tr["completion_tokens"]:,} out · retries {tr["retries"]} · '
          f'provider fallbacks {tr["fallbacks"]} · schema repairs {esc(rep_txt)} · quotes found in transcript {tr["quotes_verified"]} · '
          f'<b>quotes rejected {tr["quotes_rejected"]}</b> (must match the participant\'s words at {QUOTE_THRESHOLD}% or more) · injection lines blocked {tr["injection_blocked"]}</div>')
        if tr["warnings"]:
            h('<div class="ss-kicker" style="margin-top:.6rem;color:var(--accent)">Don\'t trust this run if any of these is true:</div>'
              + "".join(f'<div class="ss-small">• {esc(w)}</div>' for w in (tr["warnings"][:3] if compact else tr["warnings"])))
        else:
            h('<div class="ss-small" style="margin-top:.4rem">No warning rule fired.</div>')
        if not compact and not video_mode():
            calls = state.get("run_log", {}).get("calls", [])
            with st.expander(f"Run log: every model call ({len(calls)})"):
                if calls:
                    st.dataframe([{k: c.get(k) for k in ("step", "interview_id", "provider", "model", "ok", "attempts", "latency_ms", "prompt_tokens", "completion_tokens", "fallback_from", "error")} for c in calls], hide_index=True)
                st.caption("This table excludes API keys, prompts and transcript text. The exported live-run log may include short rejected-quote and injection excerpts for audit.")


# --------------------------------------------------------------------------- 1 Start
def screen_start() -> None:
    h('<div class="ss-hero">Your customers said yes.<br><em>Did you ask them to?</em></div>')
    h('<div class="ss-sub" style="max-width:760px">SignalSift holds you to the rules you set before you saw the data. It discounts the yeses your own questions caused, '
      "checks every quote against the transcript (90% fuzzy match), and warns you when a conclusion rests on one friendly person. Then it helps you get a real commitment instead of another compliment.</div>")
    c1, c2, _ = st.columns([1.5, 1.2, 2])
    with c1:
        if st.button("Try with demo data, no key needed", type="primary", key="try_demo", width="stretch"):
            load_demo()
            go(1)
    with c2:
        if st.button("Use my own interviews", key="use_own", width="stretch"):
            st.session_state["state"] = None
            st.session_state["sess"] = new_sess()
            st.session_state["flow"] = "own"
            st.session_state["pending"] = []
            go(1)
    h('<div class="ss-how"><b>1. Write your rule first.</b> "If fewer than 3 of 10 show past behaviour, I drop it."<br>'
      "<b>2. Add your call transcripts.</b> Every quote is checked against the transcript; answers your questions prompted count less.<br>"
      "<b>3. You decide, then ask for a real commitment.</b> The agent asks you questions and drafts the asks. Nothing is sent for you.</div>")
    with st.expander("Advanced: run mode and free API keys (only for your own interviews)"):
        st.radio("Run mode", ["Live run (free tiers)", "Offline rules (no AI)"], key="run_mode", horizontal=True)
        k1, k2 = st.columns(2)
        k1.text_input("Gemini API key (free tier, optional)", key="gemini_key_in", type="password")
        k2.text_input("Groq API key (free tier, optional)", key="groq_key_in", type="password")
        st.caption("Keys are kept in this app's server-side memory for this session. They are never written to disk, logs or exports. With no key entered here, your run uses offline rules; server environment keys are never used for a visitor's run. "
                   "Free tiers may use your data for training: use offline mode for sensitive calls.")


# --------------------------------------------------------------------------- 2 Your rules
def hypotheses_for_rules() -> list[dict]:
    state = st.session_state.get("state")
    if state is not None:
        return state["hypotheses"]
    return st.session_state.get("hyps") or []


def screen_rules() -> None:
    header("Your rules, before you see the data.",
           "Write one rule per hypothesis: what result would make you drop it, narrow it or re-test it. It is locked and hashed when you save. "
           "You can change it later, but the change is shown in your memo.")
    flow = st.session_state.get("flow")
    if flow is None:
        locked("Start with the demo or your own interviews.", 0, "Go to start")
        return
    state = st.session_state.get("state")
    if flow == "own" and state is None:
        st.text_area("Your hypotheses, one per line (1 to 5). Phrase each as a claim about behaviour.", key="hyp_text", height=120,
                     placeholder="Seed-stage founders spend more than 2 hours a month writing investor updates.")
        lines = [x.strip() for x in st.session_state["hyp_text"].splitlines() if x.strip()][:5]
        if lines:
            st.session_state["hyps"] = parse_hypotheses(lines)
    hyps = hypotheses_for_rules()
    if not hyps:
        h('<div class="ss-card-quiet"><div class="ss-small">Add at least one hypothesis above.</div></div>')
        return
    if flow == "demo":
        h(f'<div class="ss-banner ss-banner-info">Demo: {esc(state.get("founder", "the founder"))} is building {esc(state.get("product", "this product"))}. '
          f"They wrote these rules on {esc(rule_time(DEMO_RULE_TIME))}, before analysing {len(state.get('interviews', []))} calls.</div>")
    segs = sorted({iv.get("segment", "general") for iv in (state or {}).get("interviews", [])}) or []
    rules = sess()["rules"]
    for hy in hyps:
        hid = hy["id"]
        r = rules.get(hid)
        with st.container(border=True):
            h(f'<div style="margin-bottom:.3rem">{pill(hid)} <b>{esc(hy["text"])}</b></div>')
            editing = st.session_state.get(f"edit_rule_{hid}", False)
            if r and not editing:
                if r.get("skipped"):
                    h('<div class="ss-small">No rule set (skipped). The checkpoint will say so.</div>')
                else:
                    h(f'<div class="ss-rule">{esc(rule_sentence(r))}<div class="ss-muted" style="margin-top:.2rem">Locked {esc(rule_time(r["created_at"]))} · sha256 {esc(r["sha256"][:12])}</div></div>')
                for ch in [c for c in sess()["rule_changes"] if c["hypothesis_id"] == hid]:
                    h(f'<div class="ss-small"><span class="ss-chip">{esc(ch["label"])}</span> before: {esc(ch["before"])} · after: {esc(ch["after"])}</div>')
                if st.button("Change this rule", key=f"edit_btn_{hid}"):
                    st.session_state[f"edit_rule_{hid}"] = True
                    st.rerun()
                continue
            base = r if (r and not r.get("skipped")) else {"threshold": 3, "denominator": max(len((state or {}).get("interviews", [])), 10), "segment": ANY_SEGMENT, "min_level": 2, "deadline": "", "action": "Drop"}
            c = st.columns([0.8, 0.8, 1.6, 1.6, 1.3, 1.1])
            thr = c[0].number_input("Fewer than", 1, 50, int(base["threshold"]), key=f"r_thr_{hid}")
            den = c[1].number_input("of", 1, 100, int(base["denominator"]), key=f"r_den_{hid}")
            seg_opts = [ANY_SEGMENT] + segs
            seg = c[2].selectbox("people in", seg_opts, index=seg_opts.index(base["segment"]) if base["segment"] in seg_opts else 0, key=f"r_seg_{hid}")
            lvl = c[3].selectbox("show at least", [2, 3, 4], index=[2, 3, 4].index(int(base["min_level"])) if int(base["min_level"]) in (2, 3, 4) else 0, format_func=level_name, key=f"r_lvl_{hid}")
            try:
                deadline_value = dt.date.fromisoformat(base.get("deadline", ""))
            except (TypeError, ValueError):
                deadline_value = dt.date.today() + dt.timedelta(days=14)
            dl = c[4].date_input("by", value=deadline_value, key=f"r_dl_{hid}")
            act = c[5].selectbox("I will", ACTIONS, index=ACTIONS.index(base["action"]), key=f"r_act_{hid}")
            b1, b2, _ = st.columns([1, 1, 3])
            if b1.button("Lock rule", type="primary", key=f"r_lock_{hid}"):
                if r and not r.get("skipped"):
                    new, entry = edit_rule(r, {"threshold": thr, "denominator": den, "segment": seg, "min_level": lvl, "deadline": str(dl), "action": act},
                                           after_data=state is not None)
                    sess()["rule_changes"].append(entry)
                    rules[hid] = new
                else:
                    if r and r.get("skipped") and state is not None:
                        new = make_rule(hid, thr, den, seg, lvl, str(dl), act)
                        sess()["rule_changes"].append({"hypothesis_id": hid, "changed_at": new["created_at"], "after_data": True,
                                                        "label": "Rule changed after seeing data", "before": "No rule set.", "after": rule_sentence(new),
                                                        "before_sha256": "", "after_sha256": new["sha256"]})
                    rules[hid] = make_rule(hid, thr, den, seg, lvl, str(dl), act) if not (r and r.get("skipped") and state is not None) else new
                st.session_state[f"edit_rule_{hid}"] = False
                st.rerun()
            if b2.button("Skip", key=f"r_skip_{hid}", disabled=bool(r and not r.get("skipped")), help="A locked rule cannot be silently removed. Change it instead."):
                rules[hid] = skipped_rule(hid)
                st.session_state[f"edit_rule_{hid}"] = False
                st.rerun()
    if all(hy["id"] in rules for hy in hyps):
        next_button(2, "Continue to interviews")
    else:
        h('<div class="ss-muted">Lock or skip a rule for every hypothesis to continue.</div>')


# --------------------------------------------------------------------------- 3 Interviews
def screen_interviews() -> None:
    state = st.session_state.get("state")
    flow = st.session_state.get("flow")
    if flow is None:
        locked("Start with the demo or your own interviews.", 0, "Go to start")
        return
    if state is not None:
        header("What the agent read.", "Tag where each person came from. Friends and warm intros tend to be polite, so the stress test can recount without them.")
        if state.get("mode") == "cached":
            h(f'<div class="ss-banner ss-banner-warn"><b>Reconstructed, not live interviews.</b> {esc(state.get("corpus_label", ""))}</div>')
        for iv in state["interviews"]:
            c1, c2 = st.columns([3, 1.2])
            with c1:
                with st.expander(f"{iv['id']} · {iv.get('person', '')} · {iv.get('segment', '')} · {len(iv['turns'])} lines"):
                    h(transcript_html(iv))
            with c2:
                cur = sess()["sources"].get(iv["id"], "Unknown")
                val = st.selectbox("Source", SOURCES, index=SOURCES.index(cur) if cur in SOURCES else 0, key=f"srcsel_{iv['id']}", label_visibility="collapsed")
                if val != cur:
                    sess()["sources"][iv["id"]] = val
                    apply_sources(state)
                    st.rerun()
        st.caption("Unknown counts as not a stranger in the stress test.")
        trust_panel(state)
        next_button(3, "See what your questions did")
        return
    header("Add your call transcripts.", "Text, Markdown, VTT or DOCX, one file per call, with a speaker label per line (Interviewer: / Participant:).")
    tabs = st.tabs(["Upload files", "Paste one interview"])
    with tabs[0]:
        files = st.file_uploader("Transcripts (up to 20)", type=["txt", "md", "vtt", "docx"], accept_multiple_files=True, key="uploader")
        for f in files or []:
            token = f"{f.name}:{f.size}"
            if token in st.session_state["ingested"]:
                continue
            st.session_state["ingested"].append(token)
            try:
                text = extract_text_from_bytes(f.getvalue(), f.name)
            except Exception:
                st.warning(f"{f.name}: we could not read this file. Save it as .txt or .md and try again.")
                continue
            add_pending(f.name.rsplit(".", 1)[0], text)
    with tabs[1]:
        txt = st.text_area("Transcript", key="paste_text", height=160, placeholder="Interviewer: Walk me through the last update you sent.\nParticipant: Last month I spent about 3 hours on it...")
        if st.button("Add this interview", key="paste_add"):
            add_pending("Pasted interview", txt)
    pend = st.session_state["pending"]
    for i, rec in enumerate(pend):
        with st.container(border=True):
            c1, c2, c3 = st.columns([2.4, 1.2, 0.6])
            c1.markdown(f"**{rec['iid']} · {rec['title']}**")
            rec["source_tag"] = c2.selectbox("Source", SOURCES, key=f"psrc_{rec['iid']}", label_visibility="collapsed")
            if c3.button("Remove", key=f"prm_{rec['iid']}"):
                pend.pop(i)
                st.rerun()
            rec["segment"] = st.text_input("Segment (optional)", value=rec.get("segment", ""), key=f"pseg_{rec['iid']}")
            if rec.get("needs_confirmation"):
                st.info("We could not tell who asked the questions. Pick the interviewer.")
                labels = rec.get("labels") or ["Speaker 1"]
                rec["interviewer_label"] = st.selectbox("Interviewer is", labels, key=f"prole_{rec['iid']}")
    if not pend:
        h('<div class="ss-card-quiet"><div class="ss-small">No transcripts yet. Upload files or paste one interview.</div></div>')
        return
    if st.button("Run the audit", type="primary", key="run_btn"):
        run_own()


def add_pending(title: str, text: str) -> None:
    chk = check_transcript(text)
    if not chk["ok"]:
        st.warning(chk["message"])
        return
    uid = st.session_state["next_uid"]
    st.session_state["next_uid"] = uid + 1
    p = chk.get("parsed") or {}
    st.session_state["pending"].append({"iid": f"U{uid}", "title": title or f"Interview {uid}", "text": text, "segment": "",
                                        "source_tag": "Unknown", "needs_confirmation": chk["needs_confirmation"],
                                        "labels": p.get("speaker_labels") or [], "interviewer_label": None})
    start_timer()
    if chk["needs_confirmation"]:
        st.info(chk["message"])


def run_own() -> None:
    hyps = st.session_state.get("hyps") or []
    if not hyps:
        st.warning("Add your hypotheses on the Your rules step first.")
        return
    offline = st.session_state.get("run_mode", "").startswith("Offline")
    router = LLMRouter(mode="offline") if offline else LLMRouter(mode="auto", gemini_key=st.session_state.get("gemini_key_in", ""), groq_key=st.session_state.get("groq_key_in", ""))
    if not offline and not router.providers:
        st.info("No API key found, so this run uses the offline rules. Results are lower quality and the Trust panel says so.")
    bar = st.progress(0.0, text="Scrubbing personal details locally...")
    try:
        ivs = [build_interview(r["iid"], r["title"], r["text"], segment=r.get("segment") or "general", person=f"Participant {i + 1}",
                               provenance="your upload", interviewer_label=r.get("interviewer_label")) for i, r in enumerate(st.session_state["pending"])]

        def cb(stage, i, n, info):
            bar.progress(min(0.95, 0.05 + 0.85 * (i / max(1, n))), text=f"{stage} {i}/{n}")

        state = run_pipeline(hyps, ivs, router, progress_cb=cb)
        finalize_next_round(state, router)
        srcs = {r["iid"]: r.get("source_tag", "Unknown") for r in st.session_state["pending"]}
        sess()["sources"] = srcs
        sess()["session_calls"] += int(state.get("run_log", {}).get("totals", {}).get("calls_ok", 0))
        prepare_state(state, srcs)
        st.session_state["state"] = state
        sess()["baseline"] = ledger_mod.summarize(state)
        st.session_state["pending"] = []
        go(2)
    except Exception:
        st.error("The run stopped on an unexpected input. Your transcripts are still queued. Try offline mode, or remove the last file you added.")
        if not video_mode():
            with st.expander("Technical details"):
                st.code(traceback.format_exc())


# --------------------------------------------------------------------------- 4 What your questions did
def prompted_summary(state: dict) -> tuple[str, int, int]:
    best = ("", 0, 0)
    for hy in state["hypotheses"]:
        ev = state["evidence"][hy["id"]]
        n, k = ev["total_support_units"], ev["contaminated_support_units"]
        if n >= 3 and (k / n, k) > ((best[1] / best[2]) if best[2] else 0, best[1]):
            best = (hy["id"], k, n)
    return best


def screen_questions() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked("Run the demo or add interviews first.", 0, "Go to start")
        return
    header("What your questions did.", "A question that suggests the answer, asks about the future or pitches your idea gets a polite yes. "
           "Those answers stay on record but count for less. If a flag is wrong, un-flag it: the scores update at once, with no AI call.")
    hid, k, n = prompted_summary(state)
    if hid:
        hy = next(x for x in state["hypotheses"] if x["id"] == hid)
        ev = state["evidence"][hid]
        h(f'<div class="ss-card"><div class="ss-kicker">{esc(hid)} · {esc(hy["text"])}</div>'
          f'<div style="font-size:1.35rem;font-weight:650;margin:.2rem 0">{len(ev["support_units"])} answers said yes.</div></div>')
        st.toggle("Show what my questions did", key="show_qeffect")
        if st.session_state["show_qeffect"]:
            h(f'<div class="ss-rule"><b>{k} of {n} yeses came right after a question that suggested the answer or asked about the future.</b> They count 0 at Compliment and Opinion level.</div>')
        for u in ev["support_units"]:
            grey = st.session_state["show_qeffect"] and u.get("contaminated")
            cls = "ss-yes ss-prompted" if grey else "ss-yes"
            tcls = "ss-grey" if grey else ""
            extra = f'<div class="ss-quote-meta">{esc(u.get("contamination_reason", ""))}</div>' if grey else ""
            h(f'<div class="{cls}"><span class="{tcls}">&ldquo;{esc(u["quote"])}&rdquo;</span> <span class="ss-muted">· {esc(name_of(u["person"]))}</span>{extra}</div>')
    st.markdown("")
    h('<div class="ss-kicker">Every flagged question, and the answers it affected</div>')
    units_by = {}
    for iv in state["interviews"]:
        for u in iv.get("units", []):
            if u.get("answering_question_id") is not None:
                units_by.setdefault((iv["id"], u["answering_question_id"]), []).append(u)
    for iv in state["interviews"]:
        for a in iv.get("audits", []):
            if a.get("label") == "OK":
                continue
            unfl = bool(a.get("human_unflagged"))
            with st.container(border=True):
                c1, c2 = st.columns([1, 0.22])
                with c1:
                    lab = "You un-flagged this" if unfl else question_name(a["label"])
                    h(f'<div>{pill(lab, "ss-pill-neutral" if unfl else "ss-pill-warn")} <span class="ss-muted">{esc(iv["id"])} · {esc(name_of(iv.get("person", "")))} · line {a["turn_id"]}</span></div>'
                      f'<div class="ss-qtext">&ldquo;{esc(a["text"])}&rdquo;</div>'
                      f'<div class="ss-qmeta"><b>Why:</b> {esc(a.get("reason", ""))}</div>'
                      + (f'<div class="ss-rewrite"><b>Better:</b> {esc(a["rewrite"])}</div>' if a.get("rewrite") else ""))
                    aff = units_by.get((iv["id"], a["turn_id"]), [])
                    if aff:
                        h('<div class="ss-small" style="margin-top:.3rem"><b>Answers it affected:</b></div>' + "".join(
                            f'<div class="ss-small {"ss-grey" if u.get("contaminated") else ""}">&ldquo;{esc(u["quote"][:160])}&rdquo; · {esc(level_name(u.get("ladder", 0)))}</div>' for u in aff))
                    else:
                        h('<div class="ss-muted">No extracted answer followed this question.</div>')
                with c2:
                    if st.button("Restore flag" if unfl else "Un-flag", key=f"unflag_{iv['id']}_{a['turn_id']}", width="stretch"):
                        a["human_unflagged"] = not unfl
                        rescore_state(state)
                        sess()["corrections"].append({"kind": "question", "interview_id": iv["id"], "turn_id": a["turn_id"], "from_label": a["label"],
                                                      "to_label": "OK" if a["human_unflagged"] else a["label"], "text": a["text"],
                                                      "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                        st.rerun()
    next_button(4, "See the evidence")


# --------------------------------------------------------------------------- 5 Evidence
def level_counts_html(ev: dict) -> str:
    counts = {k: 0 for k in range(5)}
    for c in ev["cells"].values():
        if c.get("support_level") is not None:
            counts[c["support_level"]] += 1
    cells = "".join(f'<div class="{"strong" if k >= 2 else ""}" title="{esc(LEVEL_HELP[k])}"><div class="n">{counts[k]}</div><div class="l">{esc(LEVEL_NAMES[k])}</div></div>' for k in range(5))
    return f'<div class="ss-levels">{cells}</div>'


def segment_table(ev: dict) -> str:
    rows = {}
    for c in ev["cells"].values():
        seg = c.get("segment") or "general"
        r = rows.setdefault(seg, [0, 0, 0, 0])
        r[0] += 1
        if c.get("support_level") is not None and c["support_level"] >= 2:
            r[1] += 1
        if c.get("contaminated_only"):
            r[2] += 1
        if c.get("contradict_level") is not None and c["contradict_level"] >= 2:
            r[3] += 1
    body = "".join(f"<tr><td>{esc(s)}</td><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td></tr>" for s, r in sorted(rows.items()))
    return ('<table class="ss-tbl"><tr><th>Segment</th><th>People</th><th>Past behaviour or more, for</th><th>Only prompted yeses</th><th>Against</th></tr>' + body + "</table>")


def stress_block(state: dict, hid: str, st_: dict) -> None:
    ev = state["evidence"][hid]
    if st_["fragile_on"]:
        p = st_["fragile_on"][0]
        h(f'<div class="ss-rule"><b>One-person check:</b> {esc(hid)} rests on <b>{esc(name_of(p["person"]))}</b> ({esc(p["source_tag"])}) alone. Without them: {esc(LEAN_TEXT.get(p["lean_without"], p["lean_without"]))}.</div>')
    else:
        h('<div class="ss-small"><b>One-person check:</b> removing any single person does not change this lean.</div>')
    on = st.toggle("Count strangers only", key=f"strangers_{hid}", help="Only Cold outreach, Community and Referral. Friends, warm intros and Unknown are left out.")
    if on:
        changed = st_["strangers_flip"]
        msg = (f"Counting {st_['strangers_count']} strangers only: {LEAN_TEXT.get(st_['strangers_only_lean'])}. "
               + (f"That is different from {LEAN_TEXT.get(st_['full_lean'])} with everyone." if changed else "Same as with everyone."))
        if len(st_.get("strangers_fragile_on") or []) == 1:
            msg += f" Among strangers it rests on {name_of(st_['strangers_fragile_on'][0]['person'])} alone."
        h(f'<div class="{"ss-rule" if changed else "ss-card-quiet"}"><div class="ss-small">{esc(msg)}</div>'
          f'<div class="ss-muted">Left out: {esc(", ".join(st_["excluded_non_strangers"]) or "nobody")}. Unknown sources count as not strangers.</div></div>')


def screen_evidence() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked("Run the demo or add interviews first.", 0, "Go to start")
        return
    header("The evidence, one card per hypothesis.", "Counter-evidence first. Each person counts once, at the highest level they reached. Grey answers were prompted by your question.")
    hyps = state["hypotheses"]
    ids = [x["id"] for x in hyps]
    if st.session_state.get("ev_h") not in ids:
        st.session_state["ev_h"] = ids[0]
    hid = st.pills("Hypothesis", ids, key="ev_h", format_func=lambda x: f"{x} · {LEAN_TEXT[state['evidence'][x]['lean']]}", label_visibility="collapsed") or ids[0]
    hy = next(x for x in hyps if x["id"] == hid)
    ev = state["evidence"][hid]
    st_ = stress_all(state)[hid]
    with st.container(border=True):
        h(f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">{pill(hid)}<span style="font-size:1.2rem;font-weight:650">{esc(hy["text"])}</span>'
          f'{pill(LEAN_TEXT[ev["lean"]], LEAN_PILL[ev["lean"]])}</div>'
          f'<div class="ss-small" style="margin-top:.3rem">{esc(ev["lean_reason"])}</div>')
        h(level_counts_html(ev))
        if ev["lean"] == LEAN_NO_EVIDENCE:
            h('<div class="ss-rule"><b>No behavioural evidence.</b> Nobody described doing this in the past without being prompted. Polite interest is shown below, but it is not demand.</div>')
        stress_block(state, hid, st_)
        con = [u for u in ev["units"] if u["relation"] == "contradicts"]
        sup = [u for u in ev["support_units"] if not u.get("contaminated")]
        pro = [u for u in ev["support_units"] if u.get("contaminated")]
        h(f'<div class="ss-kicker" style="margin-top:.7rem">Against ({len(con)})</div>')
        if ev.get("counter_case"):
            h(f'<div class="ss-small" style="margin-bottom:.3rem"><b>Strongest case against:</b> {esc(ev["counter_case"])}</div>')
        for u in con:
            quote_row(state, u, f"ev{hid}")
        if not con:
            h('<div class="ss-muted">No one described behaviour against it.</div>')
        h(f'<div class="ss-kicker" style="margin-top:.7rem">For, unprompted ({len(sup)})</div>')
        for u in sorted(sup, key=lambda x: -x["ladder"]):
            quote_row(state, u, f"ev{hid}")
        if pro:
            h(f'<div class="ss-kicker" style="margin-top:.7rem">For, but prompted by your question ({len(pro)})</div>')
            for u in pro:
                quote_row(state, u, f"ev{hid}")
        show_source(state, f"ev{hid}")
        with st.expander("Segment split"):
            h(segment_table(ev))
        if not video_mode():
            with st.expander("Matrix view: every person by hypothesis"):
                rows = []
                for hh in hyps:
                    e2 = state["evidence"][hh["id"]]
                    cells = "".join(f"<td>{esc(level_name(c.get('support_level')) if c.get('support_level') is not None else ('prompted only' if c.get('contaminated_only') else ('against' if c.get('contradict_level') is not None else '')))}</td>" for c in e2["cells"].values())
                    rows.append(f"<tr><td>{esc(hh['id'])}</td>{cells}</tr>")
                head = "".join(f"<th>{esc(name_of(iv.get('person', iv['id'])))}</th>" for iv in state["interviews"])
                h(f'<table class="ss-tbl"><tr><th></th>{head}</tr>{"".join(rows)}</table>')
    trust_panel(state, compact=True)
    next_button(5, "Decide")


# --------------------------------------------------------------------------- 6 Decide
def get_dec(hid: str) -> dict:
    return sess()["decisions"].setdefault(hid, {"prior": "", "confidence": None, "prior_locked": False, "saved": False})


def screen_decide() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked("Run the demo or add interviews first.", 0, "Go to start")
        return
    header("You decide. The agent asks first.", "Lock your prior before you see the evidence. Then read your own rule, the stress test and the counter-evidence, answer two questions, and pick one of three options.")
    hyps = state["hypotheses"]
    stress = stress_all(state)
    saved = sum(1 for x in hyps if get_dec(x["id"]).get("saved"))
    st.progress(saved / max(1, len(hyps)), text=f"{saved} of {len(hyps)} decided")
    for hy in hyps:
        hid = hy["id"]
        ev = state["evidence"][hid]
        d = get_dec(hid)
        rr = evaluate_rule(sess()["rules"].get(hid), ev)
        stt = stress[hid]
        with st.container(border=True):
            h(f'<div style="margin-bottom:.3rem">{pill(hid)} <b style="font-size:1.1rem">{esc(hy["text"])}</b></div>')
            if not d["prior_locked"]:
                h('<div class="ss-small"><b>Step 1.</b> Before you see what the evidence shows: what do you believe now, and how sure are you?</div>')
                c1, c2, c3 = st.columns([1.2, 1.4, 1.2])
                pv = c1.selectbox("Your prior", PRIOR_VERDICTS, index=None, placeholder="Your prior...", key=f"prior_{hid}")
                cf = c2.slider("Confidence", 50, 95, 70, 5, key=f"conf_{hid}", format="%d%%")
                if c3.button("Lock prior and show evidence", key=f"lockprior_{hid}", type="primary", disabled=pv is None):
                    d.update({"prior": pv, "confidence": int(cf), "prior_locked": True, "prior_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                    st.rerun()
                continue
            h(f'<div class="ss-prior">Your prior, locked before seeing this: <b>{esc(d["prior"])}, {d["confidence"]}% sure</b></div>')
            r = sess()["rules"].get(hid)
            if rr["set"]:
                verdict_txt = f"<b>Your own rule says: {esc(rr['action'])}.</b>" if rr["action"] else "Your rule holds."
                h(f'<div class="ss-rule">Your rule, set {esc(rule_time(r["created_at"]))}: {esc(rule_sentence(r))}<br>Result: <b>{esc(rr["value_text"])}</b>. {verdict_txt}</div>')
            else:
                h('<div class="ss-card-quiet"><div class="ss-small">No rule set for this hypothesis.</div></div>')
            warns = []
            if stt["fragile_on"]:
                warns.append(f"Don't trust this lean: it depends on one person ({name_of(stt['fragile_on'][0]['person'])}).")
            if stt["strangers_flip"]:
                warns.append(f"Counting only strangers: {LEAN_TEXT[stt['strangers_only_lean']]} instead of {LEAN_TEXT[stt['full_lean']]}.")
            elif len(stt.get("strangers_fragile_on") or []) == 1:
                warns.append(f"Counting only strangers, the lean rests on {name_of(stt['strangers_fragile_on'][0]['person'])} alone.")
            for w in warns:
                h(f'<div class="ss-small" style="color:var(--accent)">Stress test: {esc(w)}</div>')
            h(f'<div class="ss-small" style="margin-top:.4rem"><b>The evidence shows:</b> {esc(LEAN_TEXT[ev["lean"]])}. {esc(ev["lean_reason"])}</div>')
            if ev.get("top_counter"):
                h('<div class="ss-kicker" style="margin-top:.4rem">Strongest counter-evidence</div>' + quote_html(ev["top_counter"]))
            elif ev.get("counter_case"):
                h(f'<div class="ss-small"><b>Strongest case against:</b> {esc(ev["counter_case"])}</div>')
            if ev.get("top_support"):
                h('<div class="ss-kicker" style="margin-top:.4rem">Strongest support</div>' + quote_html(ev["top_support"]))
            qs = socratic_questions(hy, ev, rr, stt)
            h('<div class="ss-kicker" style="margin-top:.6rem">Two questions for you</div>' + "".join(f'<div class="ss-qcard">{esc(q)}</div>' for q in qs))
            if d.get("saved"):
                h(f'<div class="ss-saved"><b>Decision saved:</b> {esc(d["choice"])} ({esc(d["segment"])}) · {esc(d["reason"])}'
                  + (f'<br><b>You decided differently from {"your own rule" if d.get("against_rule") else "the evidence"}:</b> {esc(d["override_note"])}' if d.get("override") else "")
                  + "</div>")
                if st.button("Change decision", key=f"edit_{hid}"):
                    d["saved"] = False
                    st.rerun()
                continue
            opts = options(hy, ev, rr, stt)
            cols = st.columns(3)
            for c, o in zip(cols, opts):
                with c:
                    h(f'<div class="ss-opt3"><h4>{esc(o["title"])}</h4><ul>' + "".join(f"<li>{esc(x)}</li>" for x in o["evidence"]) + "</ul></div>")
            choice = st.radio("Your decision", [o["choice"] for o in opts], index=None, horizontal=True, key=f"choice_{hid}",
                              format_func=lambda x: {"Build": "Build", "Re-test": "Re-test", "Drop": "Drop"}[x])
            segs = [ALL_SEGMENTS] + sorted({iv.get("segment", "general") for iv in state["interviews"]})
            seg = ALL_SEGMENTS
            if choice in ("Build", "Re-test"):
                seg = st.selectbox("For which segment?", segs, key=f"seg_{hid}")
            reason = st.text_area("Your reason, in one line (required)", key=f"reason_{hid}", height=70)
            chk = decision_check(choice, seg, ev, rr) if choice else {"override": False}
            onote = ""
            if chk.get("override"):
                h(f'<div class="ss-rule"><b>{esc(chk["prompt"])}</b><div class="ss-small">{esc(chk["note"])}. You can still decide this. Your reason goes in the memo.</div></div>')
                onote = st.text_area("Your reason (required)", key=f"onote_{hid}", height=70, placeholder=chk["prompt"])
            errs = []
            if not choice:
                errs.append("pick an option")
            if len((reason or "").strip()) < 10:
                errs.append("write a one-line reason")
            if chk.get("override") and len((onote or "").strip()) < 10:
                errs.append("say why you are going against it")
            if st.button("Save decision", key=f"save_{hid}", type="primary", disabled=bool(errs)):
                d.update({"choice": choice, "segment": seg, "verdict": chk["verdict"], "reason": reason.strip(), "override": chk["override"],
                          "against_rule": chk.get("against_rule", False), "override_note": onote.strip(), "override_flag": chk.get("note", ""),
                          "questions": qs, "rule_sha256": rr.get("sha256", ""), "saved": True, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                st.rerun()
            if errs:
                h(f'<div class="ss-muted">To save: {esc(", ".join(errs))}.</div>')
    if saved:
        next_button(6, "Plan the next move")


# --------------------------------------------------------------------------- 7 Next move
def sync_asks(state: dict) -> None:
    s = sess()
    plan = nm.plan_asks(state, s["decisions"])
    existing = {a["ask_id"]: a for a in s["asks"]}
    out = [existing.get(p["ask_id"], p) for p in plan]
    ids = {a["ask_id"] for a in out}
    out += [a for a in s["asks"] if a["ask_id"] not in ids and a["status"] != nm.PLAN]
    s["asks"] = out


def screen_next() -> None:
    state = st.session_state.get("state")
    if state is None or not any(d.get("saved") for d in sess()["decisions"].values()):
        locked("Decide at least one hypothesis first.", 5, "Go to decide")
        return
    header("Next move: turn a polite yes into a real commitment.",
           "For each person whose best answer was a compliment or an opinion, SignalSift drafts the smallest real ask and a message. "
           "You approve, edit or reject each one. Approved asks are logged first, then you copy them or open them in your own email app. SignalSift never sends messages.")
    sync_asks(state)
    s = sess()
    asks = s["asks"]
    if not asks:
        h('<div class="ss-card-quiet"><div class="ss-small">No one to ask: nobody on a Build or Re-test hypothesis stopped at a compliment or an opinion.</div></div>')
    for a in asks:
        with st.container(border=True):
            h(f'<div>{pill(a["hypothesis_id"])} <b>{esc(name_of(a["person"]))}</b> <span class="ss-muted">· {esc(a["segment"])} · best answer: {esc(level_name(a["best_level"]))}</span> '
              f'<span class="ss-chip">{esc(a["ask_type"])}</span> <span class="ss-chip ss-chip-n">{esc(nm.STATUS_WORDS.get(a["status"], a["status"]))}{" · edited" if a.get("edited") else ""}</span></div>')
            if a["status"] == nm.PLAN:
                msg = st.text_area("Draft", value=a["message"], key=f"msg_{a['ask_id']}", height=130, label_visibility="collapsed")
                c1, c2, c3, _ = st.columns([1, 1, 1, 2])
                if c1.button("Approve", key=f"approve_{a['ask_id']}", type="primary"):
                    if msg != a["message"]:
                        nm.edit(a, msg, s["action_log"])
                    nm.approve(a, s["action_log"])
                    st.rerun()
                if c2.button("Save edit", key=f"edit_{a['ask_id']}"):
                    nm.edit(a, msg, s["action_log"])
                    st.rerun()
                if c3.button("Reject", key=f"reject_{a['ask_id']}"):
                    nm.reject(a, s["action_log"])
                    st.rerun()
            elif a["status"] == nm.APPROVED:
                h(f'<div class="ss-small" style="white-space:pre-wrap">{esc(a["message"])}</div>')
                c1, c2, _ = st.columns([1.3, 1.3, 2])
                if c1.button("Log and copy", key=f"rel_copy_{a['ask_id']}", type="primary"):
                    st.session_state["released"][a["ask_id"]] = nm.release(a, s["action_log"], via="copy")
                    st.rerun()
                if c2.button("Log and open email", key=f"rel_mail_{a['ask_id']}"):
                    st.session_state["released"][a["ask_id"]] = nm.release(a, s["action_log"], via="mailto")
                    st.rerun()
            elif a["status"] == nm.RELEASED:
                rel = st.session_state["released"].get(a["ask_id"]) or {"text": a["message"], "mailto": nm.mailto(a), "logged_at": a.get("released_at", "")}
                h(f'<div class="ss-muted">Logged at {esc(rel["logged_at"])}, before release. Copy it below or open it in your email app. You send it, not SignalSift.</div>')
                st.code(rel["text"], language=None, wrap_lines=True)
                st.link_button("Open in my email app", rel["mailto"])
                h('<div class="ss-small" style="margin-top:.3rem"><b>What happened?</b></div>')
                cols = st.columns(4)
                for col, oc in zip(cols, nm.OUTCOMES):
                    if col.button(oc + (" ✓" if a.get("outcome") == oc else ""), key=f"out_{oc}_{a['ask_id']}"):
                        nm.record_outcome(state, a, oc, s["action_log"])
                        rescore_state(state)
                        hid = a["hypothesis_id"]
                        hy = next(hh for hh in state["hypotheses"] if hh["id"] == hid)
                        rr = evaluate_rule(s["rules"].get(hid), state["evidence"][hid])
                        stt = stress_test(state["evidence"][hid], s["sources"])
                        if hid in s["decisions"]:
                            s["decisions"][hid]["questions_now"] = socratic_questions(hy, state["evidence"][hid], rr, stt)
                        st.rerun()
                if a.get("outcome") == "Accepted":
                    eff = nm.outcome_effect(a["ask_type"], "Accepted")
                    if eff and eff[0] == 4:
                        ev = state["evidence"][a["hypothesis_id"]]
                        n4 = sum(1 for c in ev["cells"].values() if c.get("support_level") == 4)
                        h(f'<div class="ss-good-txt">{esc(a["hypothesis_id"])} now has {n4} Committed {"person" if n4 == 1 else "people"}.</div>')
                    else:
                        h(f'<div class="ss-good-txt">Call booked. It counts as Past behaviour, not a commitment.</div>')
            else:
                h('<div class="ss-muted">Rejected. Not released.</div>')
    st.markdown("")
    h('<div class="ss-kicker">Decision ledger</div><div class="ss-small">Your rules, decisions, asks, outcomes and corrections in one file. There is no shared database: the ledger stays in this server-side session memory until you download it.</div>')
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download ledger.json", data=ledger_mod.dumps(ledger_mod.build_ledger(state, s)).encode("utf-8"),
                           file_name="signalsift_ledger.json", mime="application/json", key="dl_ledger")
    with c2:
        up = st.file_uploader("Load last round's ledger", type=["json"], key="ledger_up")
        if up is not None and st.button("Load ledger", key="ledger_load"):
            import_ledger(state, up.getvalue())
    if s.get("prev_round"):
        h('<div class="ss-card"><div class="ss-kicker">What changed since last round</div>' + "".join(f'<div class="ss-small">• {esc(x)}</div>' for x in s["prev_round"]["changes"]) + "</div>")
    if not video_mode():
        with st.expander(f"Action log ({len(s['action_log'])} entries)"):
            for e in s["action_log"]:
                st.text(f"{e['at']}  {e['event']:<15} {e['ask_id']}  {e.get('outcome', '') or e.get('via', '')}")
    next_button(7, "Open the memo")


def import_ledger(state: dict, raw: bytes) -> None:
    try:
        led = ledger_mod.loads(raw)
    except ValueError as exc:
        st.warning(str(exc))
        return
    res = ledger_mod.apply_ledger(state, led)
    s = sess()
    s.update({"rules": res["rules"] or s["rules"], "rule_changes": res["rule_changes"], "sources": res["sources"] or s["sources"],
              "asks": res["asks"], "action_log": res["action_log"], "corrections": res["corrections"], "decisions": res["decisions"]})
    s["prev_round"] = {"changes": res["changes"], "decisions": res["prev_decisions"]}
    rescore_state(state)
    st.rerun()


# --------------------------------------------------------------------------- 8 Memo
def screen_memo() -> None:
    state = st.session_state.get("state")
    if state is None or not any(d.get("saved") for d in sess()["decisions"].values()):
        locked("Decide at least one hypothesis first.", 5, "Go to decide")
        return
    s = sess()
    tick()
    tr = current_trust(state)
    memo_md = build_final_memo(state, s, stress_all(state), tr)
    run_id = state.get("run_log", {}).get("run_id", "run")
    header("Your decision memo.", f"Active time in this session (idle gaps over 90 s excluded): {fmt_time(s['review_time_s'])}. "
           f"{tr['build_calls']} AI calls when the run was built ({', '.join(p.capitalize() for p in tr['providers']) or 'none'} free tier), {tr['session_calls']} in this session.")
    undecided = [x["id"] for x in state["hypotheses"] if not get_dec(x["id"]).get("saved")]
    if undecided:
        h(f'<div class="ss-banner ss-banner-warn">Not decided yet: {esc(", ".join(undecided))}. They are listed as open in the memo.</div>')
    log_json = json.dumps({"app_version": VERSION, "mode": state.get("mode"), "run_id": run_id, "settings": state.get("settings"),
                           "run_log": state.get("run_log"), "trust": tr, "review_time_s": round(s["review_time_s"], 1),
                           "note": "Contains no API keys or prompts. A live-run audit log can include short rejected-quote or injection excerpts."}, indent=1, ensure_ascii=False)
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("Memo (.md)", memo_md.encode("utf-8"), file_name=f"signalsift_memo_{run_id}.md", mime="text/markdown", type="primary", key="dl_md", on_click=mark_export)
    pdf = None
    try:
        tmp = Path(tempfile.gettempdir()) / f"signalsift_memo_{hashlib.md5(memo_md.encode('utf-8')).hexdigest()[:10]}.pdf"
        memo_to_pdf(memo_md, str(tmp))
        pdf = tmp.read_bytes()
    except Exception:
        pdf = None
    if pdf:
        c2.download_button("Memo (.pdf)", pdf, file_name=f"signalsift_memo_{run_id}.pdf", mime="application/pdf", key="dl_pdf", on_click=mark_export)
    else:
        c2.button("PDF unavailable", disabled=True, key="dl_pdf_na")
    c3.download_button("Run log (.json)", log_json.encode("utf-8"), file_name=f"signalsift_run_log_{run_id}.json", mime="application/json", key="dl_log")
    c4.download_button("Ledger (.json)", ledger_mod.dumps(ledger_mod.build_ledger(state, s)).encode("utf-8"), file_name="signalsift_ledger.json", mime="application/json", key="dl_ledger_memo")
    with st.container(border=True):
        st.markdown(memo_md)


# --------------------------------------------------------------------------- shell
def topbar(state: dict | None) -> None:
    s = sess()
    chips = ""
    if state is not None:
        chips += pill("Demo replay · 0 AI calls" if state.get("mode") == "cached" else ("Offline rules" if state.get("mode") == "heuristic" else "Live run"), "ss-pill-neutral")
        chips += " " + pill(f"Active time {fmt_time(s['review_time_s'])}", "ss-pill-neutral")
    h(f'<div class="ss-topbar"><div class="ss-brand"><div class="ss-brand-mark" style="background:var(--accent)"></div>'
      f'<div><div class="ss-brand-name">SignalSift</div><div class="ss-brand-tag">The decision step after your discovery calls</div></div></div>'
      f'<div class="ss-chips">{chips}</div></div>')


def progress(cur: int) -> None:
    bars = "".join(f'<div class="{"on" if i == cur else ("done" if i < cur else "")}"></div>' for i in range(len(STEPS)))
    h(f'<div class="ss-steps8">{bars}</div><div class="ss-stepname">Step {cur + 1} of {len(STEPS)}: <b>{esc(STEPS[cur])}</b></div>')


def footer() -> None:
    st.markdown("---")
    c1, c2, c3 = st.columns([5, 1.1, 1.1])
    c1.caption(f"SignalSift v{VERSION} · every quote is checked against its transcript · the model never writes your verdict · nothing is sent for you · MIT licence")
    if c2.button("Reset demo", key="reset_demo"):
        load_demo()
        go(1)
    if c3.button("Start over", key="reset_btn"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()


def main() -> None:
    init_state()
    if "_pending_nav" in st.session_state:
        st.session_state["nav"] = st.session_state.pop("_pending_nav")
    tick()
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(DARK, unsafe_allow_html=True)
    state = st.session_state.get("state")
    topbar(state)
    cur_label = st.pills("Steps", NAV, key="nav", label_visibility="collapsed") or NAV[0]
    cur = NAV.index(cur_label)
    progress(cur)
    try:
        [screen_start, screen_rules, screen_interviews, screen_questions, screen_evidence, screen_decide, screen_next, screen_memo][cur]()
    except Exception:
        st.error("Something went wrong on this step. Your work is kept. Try Reset demo, or go back one step.")
        if not video_mode():
            with st.expander("Technical details"):
                st.code(traceback.format_exc())
    footer()


if __name__ == "__main__":
    main()
