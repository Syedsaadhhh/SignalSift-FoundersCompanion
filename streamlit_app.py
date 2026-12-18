"""SignalSift — Streamlit app (7 screens, calm-workspace design).

Screens: 1 Setup → 2 Interviews → 3 Run → 4 Question audit → 5 Evidence board →
6 Decision checkpoint (blocking, human) → 7 Memo.

Demo replay uses demo_data/cached_run.json (built live, 0 API calls on replay).
"""
from __future__ import annotations

import copy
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
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="SignalSift — Discovery-call evidence auditor",
    page_icon="◒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from signalsift.constants import (  # noqa: E402
    LADDER_DESCRIPTIONS,
    LADDER_LABELS,
    LADDER_SHORT,
    LEAN_NO_EVIDENCE,
    QUOTE_THRESHOLD,
    VERSION,
)
from signalsift.corrections import save_correction  # noqa: E402
from signalsift.heuristics import heuristic_counter_case  # noqa: E402
from signalsift.memo import build_memo, memo_to_pdf  # noqa: E402
from signalsift.pipeline import (  # noqa: E402
    build_interview,
    compute_quality_score,
    finalize_next_round,
    run_pipeline,
)
from signalsift.preprocess import (  # noqa: E402
    extract_text_from_bytes,
    parse_hypotheses,
    parse_transcript,
)
from signalsift.router import LLMRouter  # noqa: E402
from signalsift.scoring import (  # noqa: E402
    check_override,
    refresh_contamination,
    score_hypotheses,
)
from signalsift.theme import CSS  # noqa: E402

# --------------------------------------------------------------------------- constants
SCREENS = [
    "1 · Setup",
    "2 · Interviews",
    "3 · Run",
    "4 · Question audit",
    "5 · Evidence board",
    "6 · Decision checkpoint",
    "7 · Memo",
]
MODES = ["Demo replay (0 API calls)", "Live run (free tiers)", "Offline heuristics"]
PROVIDER_LABELS = {
    "Auto — Groq first, then Gemini, then rules": "auto",
    "Gemini first, then Groq": "gemini",
    "Groq first, then Gemini": "groq",
}
PROVIDERS = ["Very likely", "Likely", "Unsure", "Unlikely", "Very unlikely"]
VERDICT_OPTIONS = ["Supported", "Refuted", "Inconclusive", LEAN_NO_EVIDENCE]
LABEL_PILL = {
    "OK": "ss-pill-ok",
    "LEADING": "ss-pill-danger",
    "HYPOTHETICAL": "ss-pill-warn",
    "PITCH": "ss-pill-purple",
    "MULTI-PART": "ss-pill-info",
}
LEAN_PILL = {
    "Supported": "ss-pill-ok",
    "Refuted": "ss-pill-danger",
    "Inconclusive": "ss-pill-warn",
    LEAN_NO_EVIDENCE: "ss-pill-neutral",
}
LEAN_COLOR = {
    "Supported": "var(--accent)",
    "Refuted": "var(--danger)",
    "Inconclusive": "var(--warn)",
    LEAN_NO_EVIDENCE: "var(--text-3)",
}
EXTRAS = r"""
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none !important; }
.ss-navwrap { margin: 10px 0 6px 0; }
.st-key-nav button { border-radius: 999px !important; }
.st-key-nav [data-testid="stPills"], .st-key-nav [role="radiogroup"] { flex-wrap: wrap !important; }
.st-key-mode_pick [role="radiogroup"], .st-key-provider_label [role="radiogroup"], .st-key-board_h [role="radiogroup"], .st-key-audit_iv [role="radiogroup"] { flex-wrap: wrap !important; row-gap: 5px !important; }
.ss-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 10px; margin: 1rem 0 .4rem 0; }
.ss-step { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: .8rem .9rem; box-shadow: var(--shadow-sm); }
.ss-step-n { font-family: var(--font-mono); font-size: .7rem; color: var(--accent); font-weight: 600; letter-spacing: .06em; }
.ss-step-t { font-weight: 600; font-size: .9rem; margin: .18rem 0 .15rem 0; }
.ss-step-d { font-size: .79rem; color: var(--text-2); line-height: 1.45; }
.ss-opt { display: flex; gap: 8px; align-items: flex-start; font-size: .84rem; color: var(--text-2); line-height: 1.45; margin: .25rem 0; }
.ss-opt b { color: var(--text); }
.ss-lock { text-align: center; padding: 2.2rem 1rem; }
.ss-lock .ss-title { font-size: 1.7rem; }
.ss-prior { display: inline-flex; align-items: center; gap: 6px; background: var(--surface-2); border: 1px solid var(--border); border-radius: 999px; padding: 3px 11px; font-size: .8rem; color: var(--text-2); margin-bottom: .5rem; }
.ss-prior b { color: var(--text); font-weight: 600; }
.ss-unitrow { border-bottom: 1px dashed var(--border); padding-bottom: .4rem; margin-bottom: .3rem; }
.ss-unitrow:last-child { border-bottom: none; }
.ss-bigquote { font-family: var(--font-display); font-size: 1.12rem; line-height: 1.44; color: var(--text); }
.ss-evcard { background: var(--surface-2); border: 1px solid var(--border); border-radius: var(--radius); padding: .9rem 1rem; margin: .55rem 0 .7rem 0; }
.ss-evcard-first { background: #fffaf5; border-color: #f0dfc8; }
.ss-cite { display: inline-block; font-family: var(--font-mono); font-size: .7rem; background: var(--surface); border: 1px solid var(--border); border-radius: 5px; padding: 1px 5px; margin: 2px 3px 0 0; color: var(--text-2); }
.ss-saved { background: var(--accent-soft); border: 1px solid var(--accent-line); border-radius: var(--radius); padding: .75rem .95rem; margin-top: .5rem; }
.ss-arrow { color: var(--text-3); padding: 0 .3rem; }
.ss-reset-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.ss-runrow { display: flex; align-items: center; gap: 9px; padding: .45rem .2rem; border-bottom: 1px dashed var(--border); font-size: .87rem; }
.ss-runrow:last-child { border-bottom: none; }
.ss-runrow .ss-dim { color: var(--text-3); font-size: .79rem; }
.ss-mark { background: #ffe58a; padding: 1px 2px; border-radius: 3px; }
.ss-legend-note { font-size: .76rem; color: var(--text-3); margin-top: .1rem; }
mark { background: #ffe58a; color: var(--text); padding: 1px 2px; border-radius: 3px; }
details { border-radius: var(--radius) !important; }
[data-testid="stExpander"] { margin-bottom: .5rem; }
.stTextArea textarea:focus, .stTextInput input:focus { border-color: var(--accent) !important; box-shadow: 0 0 0 1px var(--accent) !important; }
</style>
"""

# --------------------------------------------------------------------------- small helpers


def h(html_str: str) -> None:
    """Render trusted HTML built in this file as one line (no indentation breakage)."""
    st.markdown("".join(line.strip() for line in html_str.strip().splitlines()), unsafe_allow_html=True)


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""))


def pill(text: str, cls: str) -> str:
    return f'<span class="ss-pill {cls}">{esc(text)}</span>'


def short_person(person: str) -> str:
    p = (person or "").split("·")[0].strip()
    return p or (person or "P")


def person_name(person: str) -> str:
    parts = (person or "").split("·", 1)
    if len(parts) == 2:
        name = parts[1].strip()
        return name.split("(")[0].strip() or name
    return person or "Participant"


def collapse_state_line(s: str) -> str:
    return " ".join((s or "").split())


def go(screen: str) -> None:
    st.session_state["_pending_nav"] = screen
    st.rerun()


def default_hyp_text() -> str:
    try:
        c = json.loads((ROOT / "demo_data" / "demo_corpus.json").read_text(encoding="utf-8"))
        return "\n".join(x["text"] for x in c["hypotheses"])
    except Exception:
        return (
            "Seed-stage founders spend more than 2 hours a month writing investor updates.\n"
            "Founders would pay for a tool that writes investor updates for them.\n"
            "Founders waste time pulling metrics from scattered tools before they can write the update."
        )


def demo_corpus() -> dict:
    return json.loads((ROOT / "demo_data" / "demo_corpus.json").read_text(encoding="utf-8"))


def load_cached_state() -> dict:
    data = json.loads((ROOT / "demo_data" / "cached_run.json").read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    data["mode"] = "cached"
    cb = data.get("cached_build") or {}
    tot = cb.get("totals") or {}
    provs = ", ".join((tot.get("by_provider") or {}).keys()) or "n/a"
    data["run_log"]["drop_in_replay_note"] = (
        f"Replay of a live run built on {cb.get('built_at', data.get('created_at', '—'))} "
        f"(elapsed {cb.get('elapsed_s', '—')} s, provider: {provs}); 0 API calls are made when this cached state is replayed."
    )
    data["settings"]["requested_provider"] = "auto (cached replay)"
    return data


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("state", None)
    ss.setdefault("decisions", {})
    ss.setdefault("nav", SCREENS[0])
    ss.setdefault("pending", [])
    ss.setdefault("ingested", [])
    ss.setdefault("next_uid", 1)
    ss.setdefault("selected_cell", {})
    ss.setdefault("focus_unit", {})
    ss.setdefault("corrections_log", [])
    ss.setdefault("board_h", None)
    ss.setdefault("mode_pick", MODES[0])
    ss.setdefault("provider_label", list(PROVIDER_LABELS.keys())[0])
    ss.setdefault("gemini_key_in", "")
    ss.setdefault("groq_key_in", "")
    ss.setdefault("hyp_text", default_hyp_text())
    ss.setdefault("audit_iv", None)


def reset_run_selection() -> None:
    ss = st.session_state
    ss["decisions"] = {}
    ss["selected_cell"] = {}
    ss["focus_unit"] = {}
    ss["board_h"] = None
    ss["audit_iv"] = None


def get_dec(hid: str) -> dict:
    return st.session_state["decisions"].setdefault(
        hid,
        {"prior": "", "prior_locked": False, "verdict": "", "reason": "", "override": False, "override_note": "", "saved": False},
    )


def rescore(state: dict) -> None:
    """Re-score after a founder correction, keeping cite-checked counter-cases when still valid."""
    old = state.get("evidence", {})
    new = score_hypotheses(state)
    for hid, e in new.items():
        o = old.get(hid, {})
        for k in ("counter_case", "counter_case_cited_ids", "counter_case_discarded", "counter_source"):
            if o.get(k):
                e[k] = o[k]
        valid = {u["unit_id"] for u in e["units"]}
        e["counter_case_cited_ids"] = [c for c in e.get("counter_case_cited_ids", []) if c in valid]
        if not e["counter_case_cited_ids"]:
            e["counter_case"] = ""
        if not e.get("counter_case") and e["lean"] != LEAN_NO_EVIDENCE:
            txt, ids = heuristic_counter_case(e)
            if txt:
                e["counter_case"], e["counter_case_cited_ids"], e["counter_source"] = txt, ids, "heuristic"
    state["evidence"] = new
    ivs = state["interviews"]
    q = state.get("quality_overview", {})
    q["overall_score"] = round(sum(iv.get("quality_score", 100.0) for iv in ivs) / len(ivs), 1) if ivs else 100.0
    q["total_flagged"] = sum(1 for iv in ivs for a in iv.get("audits", []) if a.get("label") != "OK" and not a.get("human_unflagged"))
    q["total_contaminated"] = sum(1 for iv in ivs for u in iv.get("units", []) if u.get("contaminated"))
    state["quality_overview"] = q


def mode_chip(state: dict | None) -> str:
    if not state:
        return pill("Not started", "ss-pill-neutral") + " " + pill("Human checkpoint required", "ss-pill-info")
    m = state.get("mode")
    if m == "cached":
        c = pill("Cached replay · 0 API calls", "ss-pill-ok")
    elif m == "heuristic":
        c = pill("Offline · heuristic mode", "ss-pill-warn")
    else:
        provs = state.get("run_log", {}).get("totals", {}).get("by_provider", {}) or {}
        who = " → ".join(provs.keys()) or "no LLM"
        c = pill(f"Live run · {who}", "ss-pill-info")
    q = state.get("quality_overview", {})
    c += " " + pill(f"{len(state.get('interviews', []))} interviews · {q.get('total_questions', 0)} questions", "ss-pill-neutral")
    return c


def topbar(state: dict | None) -> None:
    h(
        f"""
        <div class="ss-topbar">
          <div class="ss-brand">
            <div class="ss-brand-mark"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16l-6 8v5.5l-4-2V13z"/><path d="M9.5 10.5 12 13l2.5-2.5" opacity=".55"/></svg></div>
            <div><div class="ss-brand-name">SignalSift</div><div class="ss-brand-tag">Discovery-call evidence auditor</div></div>
          </div>
          <div class="ss-chips">{mode_chip(state)}</div>
        </div>
        """
    )


def footer() -> None:
    st.markdown("---")
    c1, c2 = st.columns([6, 1.2])
    with c1:
        h(
            f'<div class="ss-muted">SignalSift v{VERSION} · every quote is checked against its source transcript before it counts · '
            "the model labels and cites, it never writes your verdict · MIT licence.</div>"
        )
    with c2:
        if st.button("Start over", key="reset_btn", width="stretch"):
            for k in ("state", "decisions", "pending", "ingested", "selected_cell", "focus_unit", "corrections_log",
                      "board_h", "audit_iv", "next_uid"):
                st.session_state[k] = [] if k in ("pending", "ingested", "corrections_log") else (1 if k == "next_uid" else None)
            st.session_state["decisions"] = {}
            st.session_state["selected_cell"] = {}
            st.session_state["focus_unit"] = {}
            st.session_state["pending"] = []
            st.session_state["ingested"] = []
            st.session_state["corrections_log"] = []
            st.session_state["next_uid"] = 1
            go(SCREENS[0])


def locked_card(title: str, body: str, button: str, target: str) -> None:
    h(
        f"""
        <div class="ss-card ss-lock">
          <div class="ss-kicker">Nothing to show yet</div>
          <div class="ss-title">{esc(title)}</div>
          <div class="ss-sub" style="margin:0 auto 1rem auto">{body}</div>
        </div>
        """
    )
    _, c, _ = st.columns([2, 1.4, 2])
    with c:
        if st.button(button, type="primary", key=f"lock_{target}", width="stretch"):
            go(target)


def stats_html(items: list[tuple[str, str, str]]) -> str:
    cells = "".join(
        f'<div class="ss-stat"><div class="ss-stat-num {cls}">{esc(str(v))}</div><div class="ss-stat-label">{esc(lbl)}</div></div>'
        for v, lbl, cls in items
    )
    return f'<div class="ss-stats">{cells}</div>'


# --------------------------------------------------------------------------- shared evidence renderers

def cell_view(cell: dict | None) -> tuple[str, str]:
    """Return (button label, css class) for one hypothesis x person cell."""
    if not cell:
        return "·", "ss-m-none"
    sup = cell.get("support_level")
    con = cell.get("contradict_level")
    cont_only = cell.get("contaminated_only")
    cl = cell.get("contaminated_level")
    if sup is not None:
        lbl = f"L{sup}"
        if con is not None:
            lbl += " ▼"
        return lbl, f"ss-m-l{sup}"
    if cont_only or (cl is not None and con is None):
        return f"⊘ L{cl if cl is not None else 0}", "ss-m-hatch"
    if con is not None:
        return f"L{con} ▼", f"ss-m-l{con}"
    return "·", "ss-m-none"


def matrix_css(hid: str, cells: dict, selected_iid: str | None) -> str:
    bg_map = {
        "ss-m-none": ("var(--surface-2)", "var(--text-3)"),
        "ss-m-hatch": ("var(--surface-3)", "var(--text-2)"),
        "ss-m-l0": ("var(--l0)", "var(--l0-fg)"),
        "ss-m-l1": ("var(--l1)", "var(--l1-fg)"),
        "ss-m-l2": ("var(--l2)", "var(--l2-fg)"),
        "ss-m-l3": ("var(--l3)", "var(--l3-fg)"),
        "ss-m-l4": ("var(--l4)", "var(--l4-fg)"),
    }
    rules = []
    for iid in cells:
        cell = cells[iid]
        lbl, cls = cell_view(cell)
        bg, fg = bg_map[cls]
        extra = ""
        if cls == "ss-m-none":
            extra += "border: 1px dashed var(--border-strong) !important;"
        if cls == "ss-m-hatch":
            extra += "background-image: repeating-linear-gradient(135deg, rgba(31,30,28,.24) 0 3px, transparent 3px 9px) !important;"
        if cell and cell.get("contradict_level") is not None:
            extra += " box-shadow: inset 0 0 0 2px var(--danger) !important;"
        if iid == selected_iid:
            extra += " outline: 2px solid var(--text) !important; outline-offset: 2px !important;"
        rules.append(
            f'div[class*="st-key-cell_{hid}_{iid}"] button {{ background: {bg} !important; color: {fg} !important; '
            f"border: 1px solid rgba(0,0,0,.07) !important; {extra} }}"
        )
    return "<style>" + " ".join(rules) + "</style>"


def quote_block(u: dict, big: bool = False) -> str:
    contam = bool(u.get("contaminated"))
    cls = "ss-quote ss-quote-contam" if contam else "ss-quote"
    text_cls = "ss-bigquote" if big else "ss-quote-text"
    meta = (
        f"{esc(u.get('unit_id', ''))} · {esc(LADDER_SHORT.get(int(u.get('ladder', 0)), 'L?'))} · "
        f"{esc(u.get('relation', ''))} · {esc(u.get('code', ''))} · verified {float(u.get('verify_score', 100)):.0f}% · line {u.get('turn_id', '?')}"
    )
    if contam:
        meta += f" · WEIGHT 0 — {esc(u.get('contamination_reason', 'contaminated'))}"
    return (
        f'<div class="{cls}"><div class="{text_cls}">&ldquo;{esc(u.get("quote", ""))}&rdquo;</div>'
        f'<div class="ss-quote-meta">{meta}</div></div>'
    )


def transcript_html(iv: dict, focus_unit: dict | None = None) -> str:
    q_by_tid = {a["turn_id"]: a for a in iv.get("audits", [])}
    out = []
    for t in iv.get("turns", []):
        text = t.get("text", "")
        cls = "ss-turn " + ("ss-turn-int" if t.get("speaker") == "interviewer" else "ss-turn-ee")
        body = esc(text)
        tag = ""
        if t.get("speaker") == "interviewer":
            a = q_by_tid.get(t["turn_id"])
            if a and a.get("human_unflagged"):
                tag = ' <span class="ss-pill ss-pill-ok">un-flagged by founder</span>'
            elif a and a.get("label") != "OK":
                tag = f' <span class="ss-pill {LABEL_PILL.get(a["label"], "ss-pill-neutral")}">{esc(a["label"])}</span>'
        if focus_unit and focus_unit.get("turn_id") == t["turn_id"] and t.get("speaker") == "interviewee":
            q = focus_unit.get("quote", "")
            idx = text.find(q)
            if idx >= 0:
                body = esc(text[:idx]) + f'<mark>{esc(q)}</mark>' + esc(text[idx + len(q):])
                cls += " ss-turn-hi"
        if focus_unit and focus_unit.get("answering_question_id") == t["turn_id"] and t.get("speaker") == "interviewer":
            cls += " ss-turn-contam"
            tag += ' <span class="ss-pill ss-pill-danger">answer carries weight 0</span>'
        role = "Interviewer" if t.get("speaker") == "interviewer" else person_name(iv.get("person", "Participant"))
        out.append(
            f'<div class="{cls}"><div class="ss-turn-id">L{t["turn_id"]}</div><div>'
            f'<span class="ss-turn-role">{esc(role)}</span>{tag}<br>{body}</div></div>'
        )
    prov = iv.get("provenance_label") or iv.get("provenance") or "live"
    urls = iv.get("source_urls") or []
    links = " · ".join(f'<a href="{esc(u)}" target="_blank">{esc(u.split("//")[-1][:58])}</a>' for u in urls)
    foot = f'<div class="ss-muted" style="margin-top:.4rem">Provenance: {esc(prov)}</div>'
    if links:
        foot += f'<div class="ss-muted">Sources: {links}</div>'
    return "".join(out) + foot


def counter_case_html(e: dict) -> str:
    cc = (e.get("counter_case") or "").strip()
    if not cc:
        return ""
    cites = "".join(f'<span class="ss-cite">{esc(c)}</span>' for c in e.get("counter_case_cited_ids", []))
    return (
        '<div class="ss-evcard ss-evcard-first">'
        '<div class="ss-kicker" style="color:var(--warn)">Strongest case against &mdash; cite-checked</div>'
        f'<div style="font-size:.92rem;line-height:1.55;color:var(--text)">{esc(cc)}</div>'
        f'<div class="ss-quote-meta" style="margin-top:.35rem">Cited: {cites or "—"} · source: {esc(e.get("counter_source", "—"))}'
        + (" · an invalid-citation claim was discarded" if e.get("counter_case_discarded") else "")
        + "</div></div>"
    )


def saturation_html(e: dict) -> str:
    sat = e.get("saturation") or {}
    segs = sat.get("segments") or {}
    if not segs:
        return ""
    cards = []
    for seg, s in segs.items():
        rows = s.get("rows", [])
        mx = max([r.get("new_codes", 0) for r in rows] + [1])
        cols = []
        for r in rows:
            n = int(r.get("new_codes", 0))
            ht = 4 + int(38 * n / mx)
            cls = "ss-sat-bar" + (" ss-zero" if n == 0 else "")
            cols.append(
                f'<div class="ss-sat-col" title="{esc(r.get("interview_id", ""))}: {n} new code(s)">'
                f'<div class="{cls}" style="height:{ht}px"></div><div class="ss-sat-lbl">{esc(short_person(r.get("person", r.get("interview_id", ""))))}</div></div>'
            )
        status = pill("saturated", "ss-pill-ok") if s.get("saturated") else pill("still open", "ss-pill-warn")
        cards.append(
            '<div class="ss-card-flat" style="flex:1;min-width:220px">'
            f'<div style="display:flex;justify-content:space-between;gap:8px;align-items:center"><b style="font-size:.86rem">{esc(seg)}</b>{status}</div>'
            f'<div class="ss-muted" style="margin-top:.15rem">{len(rows)} call(s) · {s.get("total_codes", 0)} code(s) · new codes in last 2 = {s.get("new_codes_last2", 0)}</div>'
            f'<div class="ss-sat">{"".join(cols)}</div></div>'
        )
    return (
        '<div class="ss-kicker">Saturation by segment &mdash; new codes per call (is the pattern still changing?)</div>'
        f'<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:.8rem">{"".join(cards)}</div>'
    )


# --------------------------------------------------------------------------- screen 1: Setup

def screen_setup() -> None:
    state = st.session_state.get("state")
    h(
        """
        <div style="margin-top:.7rem">
          <div class="ss-kicker">For pre-seed founders who just finished 6&ndash;20 discovery calls</div>
          <div class="ss-title">Separate the polite <span class="ss-em">yes</span> from real customer evidence.</div>
          <div class="ss-sub">Upload your call transcripts and your hypotheses. SignalSift audits the questions you asked, verifies every quote against its source, grades answers on a behavioural ladder, argues against its own lean &mdash; then stops at a checkpoint that only you can pass.</div>
        </div>
        """
    )
    left, right = st.columns([1.35, 1], gap="large")
    with left:
        h('<div class="ss-kicker">Step 1 &mdash; your hypotheses</div>')
        st.text_area(
            "Hypotheses (one per line, 1–5). Phrase each as a testable claim about behaviour.",
            key="hyp_text",
            height=168,
            label_visibility="collapsed",
        )
        lines = [ln.strip() for ln in st.session_state["hyp_text"].splitlines() if ln.strip()]
        if not lines:
            st.caption("Add at least one hypothesis.")
        elif len(lines) > 5:
            st.warning(f"{len(lines)} lines found — SignalSift works best with 1–5 hypotheses. The first 5 will be used.")
        else:
            h(
                f'<div class="ss-muted" style="margin-top:.35rem">Parsed as {len(lines)} hypothesis(es): '
                + "".join(f'<span class="ss-cite">H{i} · {esc(t[:64])}{"…" if len(t) > 64 else ""}</span>' for i, t in enumerate(lines[:5], start=1))
                + "</div>"
            )
        h(
            """
            <div class="ss-steps" style="margin-top:1.05rem">
              <div class="ss-step"><div class="ss-step-n">01 · AUDIT</div><div class="ss-step-t">The questions first</div><div class="ss-step-d">Leading, hypothetical and double-barrelled questions are flagged, with a neutral rewrite.</div></div>
              <div class="ss-step"><div class="ss-step-n">02 · VERIFY</div><div class="ss-step-t">Quotes or it didn't happen</div><div class="ss-step-d">Every evidence unit must match the participant's words (fuzzy &ge; 90%) or it is dropped.</div></div>
              <div class="ss-step"><div class="ss-step-n">03 · GRADE</div><div class="ss-step-t">A behavioural ladder</div><div class="ss-step-d">Compliments are L0 and carry weight 0. Workarounds and things already paid for are L3.</div></div>
              <div class="ss-step"><div class="ss-step-n">04 · DECIDE</div><div class="ss-step-t">You, not the model</div><div class="ss-step-d">Counter-evidence first. Overrides are allowed &mdash; and logged in the memo with your reason.</div></div>
            </div>
            """
        )
    with right:
        h('<div class="ss-kicker">Step 2 &mdash; how to run it</div>')
        mode = st.pills("Run mode", MODES, key="mode_pick", label_visibility="collapsed", width="content")
        if mode is None:
            mode = MODES[0]
            st.session_state["mode_pick"] = MODES[0]
        if mode == MODES[0]:
            h(
                '<div class="ss-card-quiet"><div class="ss-small"><b>Demo replay.</b> Loads a finished, live audit of 8 interviews reconstructed from public founder posts '
                "(answers excerpted from cited public sources, interviewer questions written by the team, one turn with fake PII to show scrubbing) "
                "plus 4 hypotheses. <b>Zero API calls</b> &mdash; the checkpoint, memo and any corrections you make are live.</div></div>"
            )
        elif mode == MODES[1]:
            h('<div class="ss-kicker" style="margin-top:.6rem">Provider order (free tiers only)</div>')
            prov_label = st.pills("Provider", list(PROVIDER_LABELS.keys()), key="provider_label", label_visibility="collapsed", width="content")
            if prov_label is None:
                prov_label = list(PROVIDER_LABELS.keys())[0]
                st.session_state["provider_label"] = prov_label
            has_g = bool(os.getenv("GEMINI_API_KEY", "").strip())
            has_q = bool(os.getenv("GROQ_API_KEY", "").strip())
            k1, k2 = st.columns(2)
            with k1:
                st.text_input("Gemini API key (BYOK)", key="gemini_key_in", type="password", placeholder="AIza…")
                st.caption("✓ key detected in this environment" if has_g else "No environment key — paste yours")
            with k2:
                st.text_input("Groq API key (BYOK)", key="groq_key_in", type="password", placeholder="gsk_…")
                st.caption("✓ key detected in this environment" if has_q else "No environment key — paste yours")
            if not (has_g or has_q or st.session_state.get("gemini_key_in") or st.session_state.get("groq_key_in")):
                st.caption("No key at all: the run falls back to the offline rule-based auditor and says so.")
            h(
                '<div class="ss-muted" style="margin-top:.2rem">Keys stay in this browser session only; they are never written to disk, logs or the run-log export. '
                "Models: Gemini Flash-Lite (free tier) and Groq gpt-oss-120b / 20b (free tier).</div>"
            )
        else:
            h(
                '<div class="ss-card-quiet"><div class="ss-small"><b>Offline heuristics.</b> No model is called: a rule-based question auditor, sentence-level evidence extractor '
                "and keyword mapper run locally. Lower quality &mdash; meant as the degraded mode when every API is disabled. You pick transcripts on the next screen.</div></div>"
            )
        h(
            '<div class="ss-banner ss-banner-info" style="margin-top:.7rem"><b>Privacy by default.</b> Emails, phone numbers, links, handles and self-introduced names are scrubbed '
            "locally before any text could reach a model. In demo replay nothing leaves this app. Free-tier APIs may train on data &mdash; use offline mode for sensitive calls.</div>"
        )
        if state is not None:
            h(f'<div class="ss-banner ss-banner-warn">A run is already loaded ({len(state.get("interviews", []))} interviews). Starting again replaces it and clears the checkpoint.</div>')
        label = "Load demo replay  →" if mode == MODES[0] else "Continue to interviews  →"
        if st.button(label, type="primary", key="start_btn", width="stretch"):
            if not lines:
                st.error("Add at least one hypothesis first.")
                return
            lines = lines[:5]
            if mode == MODES[0]:
                st.session_state["state"] = load_cached_state()
                reset_run_selection()
                go(SCREENS[2])
            else:
                st.session_state["hyps"] = parse_hypotheses(lines)
                st.session_state["state"] = None
                reset_run_selection()
                go(SCREENS[1])


# --------------------------------------------------------------------------- screen 2: Interviews

def pending_to_interviews() -> list[dict]:
    out = []
    for rec in st.session_state["pending"]:
        out.append(
            build_interview(
                rec["iid"], rec.get("title") or rec["iid"], rec["text"],
                segment=rec.get("segment") or "general", person=rec.get("person") or rec["iid"],
                provenance=rec.get("provenance", "live"), source_urls=rec.get("source_urls") or [],
                interviewer_label=rec.get("interviewer_label"),
            )
        )
    return out


def add_pending(rec: dict) -> None:
    if any(p["iid"] == rec["iid"] for p in st.session_state["pending"]):
        return
    st.session_state["pending"].append(rec)


def screen_interviews() -> None:
    state = st.session_state.get("state")
    if state is not None:
        h(
            """
            <div style="margin-top:.7rem">
              <div class="ss-kicker">Screen 2 &middot; Interviews in this run</div>
              <div class="ss-title">What the agent read.</div>
              <div class="ss-sub">Every transcript was parsed and scrubbed locally before any model saw it. Nothing here was uploaded to SignalSift &mdash; files are read in your session.</div>
            </div>
            """
        )
        if any(iv.get("provenance") == "reconstructed" for iv in state["interviews"]):
            h(f'<div class="ss-banner ss-banner-warn"><b>Reconstructed demo corpus &mdash; not live interviews.</b> {esc(state.get("corpus_label", ""))}</div>')
        for iv in state["interviews"]:
            pii = iv.get("pii_counts") or {}
            pii_txt = ", ".join(f"{v} {k.lower()}" for k, v in pii.items() if v) or "none"
            role_note = iv.get("role_reason") or ""
            role_pill = pill("roles clear", "ss-pill-ok") if not iv.get("needs_confirmation") else pill("speaker labels need confirmation", "ss-pill-warn")
            inj = len(iv.get("injection_hits") or [])
            with st.expander(f"{iv['id']} · {iv.get('person', iv['id'])} — {iv.get('segment', 'general')} · {len(iv['turns'])} turns · {iv.get('question_count', 0)} questions · {iv.get('extract_source', '?')}"):
                h(
                    f'<div style="margin-bottom:.45rem"><b style="font-family:var(--font-display);font-size:1.08rem">{esc(iv.get("title", iv["id"]))}</b><br>'
                    f'<span class="ss-muted">{esc(iv.get("provenance_label") or iv.get("provenance", "live"))} · PII scrubbed locally: {esc(pii_txt)} · injection lines flagged: {inj}</span> '
                    f'{role_pill} <span class="ss-muted">{esc(role_note)}</span></div>'
                )
                h(f'<div>{transcript_html(iv)}</div>')
        c1, c2 = st.columns([1.4, 5])
        with c1:
            if st.button("Continue to run  →", type="primary", key="iv_continue", width="stretch"):
                go(SCREENS[2])
        return

    h(
        """
        <div style="margin-top:.7rem">
          <div class="ss-kicker">Screen 2 &middot; Interviews</div>
          <div class="ss-title">Add your call transcripts.</div>
          <div class="ss-sub">Text, Markdown, VTT or DOCX &mdash; or paste notes. Each transcript needs a speaker label per turn (Interviewer / Participant, Host / Guest, Speaker 1 / Speaker 2). If roles are ambiguous we ask you to confirm who asked the questions.</div>
        </div>
        """
    )
    mode = st.session_state.get("mode_pick")
    if mode == MODES[1] and not (os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY") or st.session_state.get("gemini_key_in") or st.session_state.get("groq_key_in")):
        h('<div class="ss-banner ss-banner-danger"><b>No API key configured.</b> A live run will fall back to offline heuristics and be flagged as degraded. Go back to Setup to paste a free-tier key, or switch to Offline heuristics.</div>')

    tabs = st.tabs(["Upload files", "Paste a transcript", "Demo corpus (reconstructed)"])
    with tabs[0]:
        files = st.file_uploader(
            "Drop .txt, .md, .vtt or .docx transcripts (3–20 recommended; max 20)",
            type=["txt", "md", "markdown", "vtt", "docx"], accept_multiple_files=True, key="uploader",
        )
        if files:
            for f in files:
                token = f"{f.name}:{f.size}"
                if token in st.session_state["ingested"]:
                    continue
                if len(st.session_state["pending"]) >= 20:
                    st.warning("Limit of 20 interviews reached.")
                    break
                try:
                    text = extract_text_from_bytes(f.getvalue(), f.name)
                except Exception as exc:
                    st.error(f"{f.name}: {exc}")
                    continue
                uid = st.session_state["next_uid"]
                st.session_state["next_uid"] = uid + 1
                title = Path(f.name).stem.replace("_", " ").replace("-", " ")
                add_pending({"iid": f"U{uid}", "title": title, "segment": "", "person": "", "text": text, "provenance": "user upload"})
                st.session_state["ingested"].append(token)
            st.rerun()
    with tabs[1]:
        c1, c2, c3 = st.columns(3)
        p_title = c1.text_input("Title", key="paste_title", placeholder="Call with Priya")
        p_seg = c2.text_input("Segment tag (optional)", key="paste_seg", placeholder="agency / studio")
        p_person = c3.text_input("Participant (optional)", key="paste_person", placeholder="P6 · Sam")
        p_text = st.text_area("Transcript", key="paste_text", height=170, placeholder="Interviewer: Walk me through the last investor update you sent.\nParticipant: Last month I spent about 3 hours preparing it…")
        if st.button("Add this transcript", key="paste_add"):
            if not p_text.strip():
                st.error("Paste a transcript first.")
            elif len(st.session_state["pending"]) >= 20:
                st.error("Limit of 20 interviews reached.")
            else:
                uid = st.session_state["next_uid"]
                st.session_state["next_uid"] = uid + 1
                add_pending({"iid": f"U{uid}", "title": p_title.strip() or f"Pasted transcript {uid}", "segment": p_seg.strip(), "person": p_person.strip(), "text": p_text, "provenance": "user paste"})
                st.rerun()
    with tabs[2]:
        h(
            '<div class="ss-banner ss-banner-warn"><b>Reconstructed, not live interviews.</b> 8 interview-shaped transcripts built from public founder posts and newsletters about investor updates '
            "(sources on every transcript). Participant answers are adapted from the cited public text and pseudonymised; the interviewer questions were written by the team and several are deliberately leading. "
            "Use them to test the auditor end-to-end.</div>"
        )
        if st.button("Add the 8 demo transcripts to this run", key="demo_add"):
            corpus = demo_corpus()
            for it in corpus["interviews"]:
                add_pending({
                    "iid": it["id"], "title": it.get("title", it["id"]), "segment": it.get("segment", "general"),
                    "person": it.get("person", it["id"]), "text": it["text"], "provenance": it.get("provenance", "reconstructed"),
                    "source_urls": it.get("source_urls", []), "provenance_label": it.get("provenance_label", "reconstructed"),
                })
            st.rerun()

    pending = st.session_state["pending"]
    if not pending:
        h('<div class="ss-card-quiet" style="margin-top:.8rem"><div class="ss-small">No transcripts yet. Upload files, paste one, or load the reconstructed demo corpus.</div></div>')
        return

    h(f'<div class="ss-kicker" style="margin-top:1.1rem">Queued &mdash; {len(pending)} transcript(s)</div>')
    for idx, rec in enumerate(pending):
        view = build_interview(rec["iid"], rec.get("title") or rec["iid"], rec["text"], segment=rec.get("segment") or "general",
                               person=rec.get("person") or rec["iid"], provenance=rec.get("provenance", "live"),
                               source_urls=rec.get("source_urls") or [], interviewer_label=rec.get("interviewer_label"))
        pii = view.get("pii_counts") or {}
        pii_txt = ", ".join(f"{v} {k.lower()}" for k, v in pii.items() if v) or "none"
        label_txt = f"{rec['iid']} · {rec.get('title') or rec['iid']} — {len(view['turns'])} turns · {view['question_count']} questions · PII: {pii_txt}"
        with st.expander(label_txt, expanded=bool(view.get("needs_confirmation"))):
            if view.get("needs_confirmation"):
                h('<div class="ss-banner ss-banner-warn"><b>Who is the interviewer?</b> The speaker labels were ambiguous. Here are the first turns:</div>')
                preview = "".join(
                    f'<div class="ss-turn"><div class="ss-turn-id">L{t["turn_id"]}</div><div><span class="ss-turn-role">{esc(t.get("speaker_label", "?"))}</span><br>{esc(t["text"][:200])}</div></div>'
                    for t in view["turns"][:3]
                )
                h(preview)
                labels = view.get("speaker_labels") or []
                c1, c2 = st.columns([2, 1])
                chosen = c1.selectbox("Interviewer speaker label", labels, key=f"rolepick_{rec['iid']}_{idx}", index=labels.index(view["default_interviewer_label"]) if view.get("default_interviewer_label") in labels else 0)
                if c2.button("Use this role mapping", key=f"roleapply_{rec['iid']}_{idx}"):
                    rec["interviewer_label"] = chosen
                    st.rerun()
            else:
                h(f'<div class="ss-muted">Roles: interviewer = <b>{esc(view.get("default_interviewer_label") or "—")}</b> ({esc(view.get("role_reason", ""))}) · PII scrubbed locally: {esc(pii_txt)}</div>')
            # allow segment/person edit before running
            e1, e2, e3 = st.columns([1.2, 1.2, 1])
            rec["segment"] = e1.text_input("Segment tag", value=rec.get("segment", ""), key=f"seg_{rec['iid']}_{idx}", placeholder="e.g. agency / studio")
            rec["person"] = e2.text_input("Participant label", value=rec.get("person", ""), key=f"per_{rec['iid']}_{idx}", placeholder="e.g. P6 · Sam")
            if e3.button("Remove", key=f"rm_{rec['iid']}_{idx}"):
                st.session_state["pending"].pop(idx)
                st.rerun()
            h(f'<div style="margin-top:.5rem">{transcript_html(view)}</div>')

    st.markdown("")
    c1, c2 = st.columns([1.4, 5])
    with c1:
        if st.button("Continue to run  →", type="primary", key="iv_run", width="stretch"):
            go(SCREENS[2])


# --------------------------------------------------------------------------- screen 3: Run

def render_progress_rows(rows: dict) -> str:
    order = list(rows.keys())
    items = []
    for iid in order:
        r = rows[iid]
        stt = r.get("status", "pending")
        dot = {"done": "ss-dot-done", "live": "ss-dot-live"}.get(stt, "")
        dim = ""
        if stt == "done":
            dim = f"{r.get('units', 0)} units · {r.get('dropped', 0)} dropped · " + ("LLM" if not r.get("degraded") else "heuristic (degraded)")
        elif stt == "live":
            dim = "scrubbing → extracting → verifying…"
        else:
            dim = "queued"
        items.append(
            f'<div class="ss-runrow"><span class="ss-dot {dot}"></span><b>{esc(iid)}</b> '
            f'<span>{esc(r.get("title", ""))}</span> <span class="ss-arrow">·</span> <span class="ss-dim">{esc(dim)}</span></div>'
        )
    return "".join(items)


def screen_run() -> None:
    state = st.session_state.get("state")
    if state is None:
        h(
            """
            <div style="margin-top:.7rem">
              <div class="ss-kicker">Screen 3 &middot; Run</div>
              <div class="ss-title">Scrub, extract, verify &mdash; watch every quote.</div>
              <div class="ss-sub">Each interview goes through one extraction call (question audit + evidence units), then a deterministic verifier checks every quote against the participant's turn. A second call maps units to hypotheses; a third argues against the strongest leans. Verdicts are never written by the model.</div>
            </div>
            """
        )
        pending = st.session_state["pending"]
        if not pending:
            locked_card("No transcripts queued", "Add at least one transcript (or load the reconstructed demo corpus) before running the audit.", "Go to interviews", SCREENS[1])
            return
        mode = st.session_state.get("mode_pick") or MODES[0]
        hyps = st.session_state.get("hyps") or []
        h(
            f'<div class="ss-banner ss-banner-info"><b>Ready:</b> {len(pending)} transcript(s) · {len(hyps)} hypothesis(es) · '
            f'mode <b>{esc(mode)}</b>{(" · provider " + esc(st.session_state.get("provider_label", ""))) if mode == MODES[1] else ""}.</div>'
        )
        if st.button("Run audit  ▶", type="primary", key="run_btn", width="content"):
            with st.container():
                h('<div class="ss-kicker">Progress</div>')
                rows_box = st.empty()
                stage_txt = st.empty()
                bar = st.progress(0.0, text="Starting…")
                rows: dict[str, dict] = {}

                def on_progress(stage: str, idx: int, total: int, info: dict[str, Any]) -> None:
                    if stage == "start":
                        for iv in pending:
                            rows[iv["iid"]] = {"title": iv.get("title", iv["iid"]), "status": "pending"}
                        rows_box.markdown(render_progress_rows(rows), unsafe_allow_html=True)
                        stage_txt.markdown('<div class="ss-muted">Scrubbing PII locally, then auditing questions and extracting units…</div>', unsafe_allow_html=True)
                        bar.progress(0.03, text="Scrubbing transcripts locally…")
                    elif stage == "extract":
                        iid = info.get("interview_id", "")
                        if iid in rows:
                            rows[iid]["status"] = "live"
                        rows_box.markdown(render_progress_rows(rows), unsafe_allow_html=True)
                        bar.progress(min(0.72, 0.05 + 0.65 * idx / max(1, total)), text=f"Extracting {iid} ({idx + 1}/{total}) — 1 LLM call…")
                    elif stage == "extracted":
                        iid = info.get("interview_id", "")
                        if iid in rows:
                            rows[iid].update({"status": "done", "units": info.get("units", 0), "dropped": info.get("dropped", 0), "degraded": info.get("degraded", False)})
                        rows_box.markdown(render_progress_rows(rows), unsafe_allow_html=True)
                    elif stage == "map":
                        stage_txt.markdown('<div class="ss-muted">Mapping verified units to hypotheses (1 batched LLM call)…</div>', unsafe_allow_html=True)
                        bar.progress(0.78, text="Mapping units → hypotheses…")
                    elif stage == "score":
                        stage_txt.markdown('<div class="ss-muted">Scoring deterministically: people × ladder weights, contaminated answers carry weight 0…</div>', unsafe_allow_html=True)
                        bar.progress(0.86, text="Scoring (deterministic)…")
                    elif stage == "counter":
                        stage_txt.markdown('<div class="ss-muted">Devil&rsquo;s advocate: strongest cite-checked case against each lean…</div>', unsafe_allow_html=True)
                        bar.progress(0.92, text="Devil's advocate…")
                    elif stage == "done":
                        bar.progress(0.97, text="Writing the run log and next-round plan…")
                        stage_txt.markdown('<div class="ss-muted">Generating the next-round plan for the weakest hypothesis…</div>', unsafe_allow_html=True)

                mode_pick = st.session_state.get("mode_pick") or MODES[0]
                if mode_pick == MODES[2]:
                    router = LLMRouter(mode="offline")
                else:
                    router = LLMRouter(
                        mode=PROVIDER_LABELS.get(st.session_state.get("provider_label", ""), "auto"),
                        gemini_key=st.session_state.get("gemini_key_in", "") or "",
                        groq_key=st.session_state.get("groq_key_in", "") or "",
                    )
                try:
                    interviews = pending_to_interviews()
                    run_state = run_pipeline(hyps, interviews, router, progress_cb=on_progress)
                    finalize_next_round(run_state, router)
                    run_state["corpus_label"] = ""
                    st.session_state["state"] = run_state
                    st.session_state["pending"] = []
                    st.session_state["ingested"] = []
                    reset_run_selection()
                    go(SCREENS[2])
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Run failed: {exc}")
                    with st.expander("Traceback"):
                        st.code(traceback.format_exc())
        return

    # ---------- completed run summary
    st.markdown('<div style="height:.6rem"></div>', unsafe_allow_html=True)
    h(
        """
        <div>
          <div class="ss-kicker">Screen 3 &middot; Run complete</div>
          <div class="ss-title">What the agent just did.</div>
        </div>
        """
    )
    mode = state.get("mode")
    log = state.get("run_log", {})
    tot = log.get("totals", {}) or {}
    q = state.get("quality_overview", {}) or {}
    if mode == "cached":
        h(f'<div class="ss-banner ss-banner-accent"><b>Cached replay &mdash; 0 API calls.</b> {esc(log.get("drop_in_replay_note", ""))} The pipeline output is fixed; the checkpoint, memo and corrections you make are live.</div>')
    elif mode == "heuristic":
        h('<div class="ss-banner ss-banner-warn"><b>Degraded mode: no model was called.</b> Every API was disabled or no key was configured, so the deterministic rule-based auditor ran instead. Question labels, evidence units and mappings are lower quality; the run log records which interviews were degraded.</div>')
    else:
        h('<div class="ss-banner ss-banner-accent"><b>Live run complete.</b> Model calls were made on the free tiers only; every quote below passed the deterministic verifier before it counted.</div>')

    tokens = int(tot.get("prompt_tokens", 0)) + int(tot.get("completion_tokens", 0))
    h(stats_html([
        (q.get("total_questions", 0), "questions audited", ""),
        (q.get("total_flagged", 0), "questions flagged", "ss-bad" if q.get("total_flagged") else ""),
        (q.get("total_units", 0), "quotes verified", "ss-good"),
        (q.get("total_dropped", 0), "fabricated/dropped quotes", ""),
        (q.get("total_contaminated", 0), "answers weight 0 (contaminated)", ""),
        (tot.get("calls_ok", 0), "LLM calls ok", ""),
        (f"{tokens:,}", "tokens (prompt + completion)", ""),
        (f"{state.get('elapsed_s', 0):.1f}s", "build time", ""),
    ]))

    # pipeline steps
    ivs = state.get("interviews", [])
    llm_n = sum(1 for iv in ivs if iv.get("extract_source") == "llm")
    pii_total = sum(sum((iv.get("pii_counts") or {}).values()) for iv in ivs)
    inj = tot.get("injection_blocks", 0)
    nr = state.get("next_round") or {}
    steps = [
        ("Scrub (no AI)", f"{pii_total} PII items replaced locally · {inj} prompt-injection line(s) quarantined before any model call"),
        ("Audit + extract (1 call per interview)", f"{llm_n}/{len(ivs)} interviews by LLM" + (f" · {len(ivs) - llm_n} degraded to heuristics" if len(ivs) - llm_n else "")),
        ("Quote verifier (deterministic)", f"{q.get('total_units', 0)} verified at fuzzy ≥ {QUOTE_THRESHOLD}% · {q.get('total_dropped', 0)} dropped"),
        ("Contamination linker (rules)", f"{q.get('total_contaminated', 0)} answers linked to a flagged question → weight 0"),
        ("Map units → hypotheses", f"source: {state.get('map_source', '—')} · {q.get('total_units', 0)} verified units"),
        ("Score (deterministic rule)", "people-count × ladder weights, never quote-count · saturation per segment"),
        ("Devil's advocate", f"source: {state.get('counter_source', '—')} · citations checked against unit IDs"),
        ("Next-round plan", f"source: {nr.get('source', '—')} · weakest: {nr.get('hypothesis_id', '—')} · target: {nr.get('target_segment', '—')}"),
    ]
    h('<div class="ss-card">' + "".join(
        f'<div class="ss-runrow"><span class="ss-dot ss-dot-done"></span><b style="min-width:230px">{esc(a)}</b><span class="ss-dim">{esc(b)}</span></div>'
        for a, b in steps
    ) + "</div>")

    h('<div class="ss-kicker">Per interview</div>')
    rows_html = []
    for iv in ivs:
        deg = iv.get("degraded")
        rows_html.append(
            f'<div class="ss-runrow"><span class="ss-dot {"ss-dot-live" if deg else "ss-dot-done"}"></span><b>{esc(iv["id"])}</b> '
            f'<span>{esc(iv.get("person", ""))}</span> <span class="ss-arrow">·</span> '
            f'<span class="ss-dim">{len(iv.get("turns", []))} turns · {iv.get("question_count", 0)} questions · {len(iv.get("units", []))} units · {len(iv.get("dropped_quotes", []))} dropped · '
            f'{"heuristic (degraded)" if deg else "LLM"}</span></div>'
        )
    h('<div class="ss-card">' + "".join(rows_html) + "</div>")

    calls = log.get("calls", [])
    with st.expander(f"Run log — every model call ({len(calls)} call(s), {tot.get('retries', 0)} retries, {tot.get('fallbacks', 0)} provider fallbacks)"):
        if calls:
            table = []
            for c in calls:
                table.append({
                    "step": c.get("step", ""),
                    "interview": c.get("interview_id") or "—",
                    "provider": c.get("provider", ""),
                    "model": c.get("model", ""),
                    "ok": bool(c.get("ok")),
                    "attempts": c.get("attempts", 1),
                    "latency_ms": c.get("latency_ms", 0),
                    "tokens_in": c.get("prompt_tokens", 0),
                    "tokens_out": c.get("completion_tokens", 0),
                    "fallback_from": c.get("fallback_from", "") or "—",
                    "error": (c.get("error") or "")[:80],
                })
            st.dataframe(table, width="stretch", hide_index=True)
        else:
            st.caption("No model calls were made in this run.")
        notes = log.get("notes") or []
        if notes:
            st.markdown("**Notes** (deterministic ladder calibrations and heuristic fills)")
            for n in notes:
                st.markdown(f"- {n}")
        h('<div class="ss-muted">The exported run log never contains API keys, prompts or transcript text.</div>')

    c1, c2 = st.columns([1.6, 5])
    with c1:
        if st.button("Continue to question audit  →", type="primary", key="run_continue", width="stretch"):
            go(SCREENS[3])


# --------------------------------------------------------------------------- screen 4: Question audit

def screen_audit() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked_card("No audit yet", "Run the pipeline first &mdash; the question audit is produced during the run.", "Go to run", SCREENS[2])
        return
    q = state.get("quality_overview", {})
    score = float(q.get("overall_score", 100.0))
    color = "var(--accent)" if score >= 70 else ("var(--warn)" if score >= 45 else "var(--danger)")
    deg = score * 3.6
    h(
        """
        <div style="margin-top:.7rem">
          <div class="ss-kicker">Screen 4 &middot; Interview quality</div>
          <div class="ss-title">Your questions were the first problem.</div>
          <div class="ss-sub">Before counting a single answer, SignalSift audits what you asked. A leading or hypothetical question contaminates the answer that follows it: the answer is kept on record but carries weight 0. If you think a flag is wrong, un-flag it &mdash; the linked answers&rsquo; weights update live and the correction is saved for the next run.</div>
        </div>
        """
    )
    if q.get("degraded_interviews"):
        h(f'<div class="ss-banner ss-banner-warn"><b>Degraded mode:</b> {q["degraded_interviews"]} interview(s) were audited by the deterministic regex auditor (no LLM). Its agreement with hand labels is lower and it is flagged in the run log.</div>')
    ivs = state["interviews"]
    h(
        f'<div class="ss-card" style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">'
        f'<div class="ss-ring" style="background:conic-gradient({color} 0deg {deg:.0f}deg, var(--surface-3) {deg:.0f}deg 360deg)"><div class="ss-ring-inner">{score:.0f}%</div></div>'
        f'<div style="flex:1;min-width:240px"><div class="ss-kicker">Overall question-quality score</div>'
        f'<div style="font-family:var(--font-display);font-size:1.35rem;line-height:1.25">Only {score:.0f}% of your interview questions were neutral and non-leading.</div>'
        f'<div class="ss-small" style="margin-top:.25rem">{q.get("total_questions", 0)} questions audited &middot; <b>{q.get("total_flagged", 0)} flagged</b> &middot; {q.get("total_contaminated", 0)} answers carry weight 0 &middot; {q.get("total_units", 0)} verified quotes</div></div>'
        f'<div style="display:flex;gap:6px;flex-wrap:wrap">'
        + "".join(
            pill(f"{lab} {sum(1 for iv in ivs for a in iv['audits'] if a['label'] == lab and not a.get('human_unflagged'))}", LABEL_PILL[lab])
            for lab in ["LEADING", "HYPOTHETICAL", "PITCH", "MULTI-PART"]
        )
        + "</div></div>"
    )

    # interview selector
    opts = [iv["id"] for iv in ivs]
    if st.session_state.get("audit_iv") not in opts:
        st.session_state["audit_iv"] = opts[0]
    labels = {iv["id"]: f"{iv['id']} · {short_person(iv.get('person', iv['id']))} ({iv.get('segment', '')}) — {iv.get('quality_score', 100):.0f}% OK" for iv in ivs}
    h('<div class="ss-kicker">Pick an interview</div>')
    picked = st.pills("Interview", opts, format_func=lambda x: labels.get(x, x), key="audit_iv", label_visibility="collapsed")
    if picked is None:
        picked = opts[0]
        st.session_state["audit_iv"] = opts[0]
    iv = next(x for x in ivs if x["id"] == picked)
    flagged = sum(1 for a in iv["audits"] if a["label"] != "OK" and not a.get("human_unflagged"))
    h(
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin:.55rem 0 .5rem 0">'
        f'<div><b style="font-family:var(--font-display);font-size:1.15rem">{esc(iv.get("person", iv["id"]))}</b> '
        f'<span class="ss-muted">· {esc(iv.get("segment", ""))} · {esc(iv.get("title", ""))}</span></div>'
        f'<div class="ss-muted">{iv.get("question_count", 0)} questions · {flagged} flagged · {iv.get("quality_score", 100):.0f}% OK · {"LLM" if iv.get("extract_source") == "llm" else "heuristic"} · provenance: {esc(iv.get("provenance_label") or iv.get("provenance", "live"))}</div></div>'
    )
    for a in iv["audits"]:
        unflag = bool(a.get("human_unflagged"))
        is_flag = a["label"] != "OK" and not unflag
        left, right = st.columns([1, 0.19])
        with left:
            lab = "OK (un-flagged by you)" if unflag else a["label"]
            cls = "ss-pill-ok" if (a["label"] == "OK" or unflag) else LABEL_PILL.get(a["label"], "ss-pill-neutral")
            row_cls = "ss-qrow ss-qrow-flagged" if is_flag else "ss-qrow ss-qrow-ok"
            body = (
                f'<div class="{row_cls}"><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:.28rem">'
                f'<span class="ss-turn-id" style="padding-top:0">L{a["turn_id"]}</span>{pill(lab, cls)}'
                + (f'<span class="ss-muted">originally {esc(a["label"])} — found by {esc(a.get("source", "llm"))}</span>' if unflag else f'<span class="ss-muted">found by {esc(a.get("source", "llm"))}</span>')
                + "</div>"
                f'<div class="ss-qtext">&ldquo;{esc(a["text"])}&rdquo;</div>'
                f'<div class="ss-qmeta"><b>Why:</b> {esc(a.get("reason", ""))}</div>'
            )
            if a["label"] != "OK" and a.get("rewrite", "").strip():
                body += f'<div class="ss-rewrite"><b>Neutral rewrite:</b> {esc(a["rewrite"])}</div>'
            body += "</div>"
            h(body)
        with right:
            if a["label"] != "OK":
                label_btn = "Restore flag" if unflag else "Looks fair — un-flag"
                if st.button(label_btn, key=f"unflag_{iv['id']}_{a['turn_id']}", width="stretch", help="Un-flagging restores weight to the answer(s) linked to this question and saves a correction for the next run."):
                    a["human_unflagged"] = not unflag
                    iv["flagged_count"] = sum(1 for x in iv["audits"] if x["label"] != "OK" and not x.get("human_unflagged"))
                    iv["quality_score"] = compute_quality_score(iv["audits"])
                    refresh_contamination(state)
                    rescore(state)
                    rec = {
                        "interview_id": iv["id"], "turn_id": a["turn_id"], "from_label": a["label"],
                        "to_label": "OK" if a["human_unflagged"] else a["label"],
                        "text": a["text"],
                        "note": "Founder un-flagged this question in the audit screen." if a["human_unflagged"] else "Founder restored the flag.",
                        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    }
                    saved_ok = save_correction(rec, base_dir=str(ROOT / "demo_data"))
                    rec["persisted"] = bool(saved_ok)
                    state.setdefault("corrections_log", []).append(rec)
                    st.rerun()
    if any(a.get("human_unflagged") for a in iv["audits"]):
        h('<div class="ss-muted">Corrections from this session: ' + "".join(
            f'<span class="ss-cite">{esc(r["interview_id"])} L{r["turn_id"]}: {esc(r["from_label"])} → {esc(r["to_label"])}{"" if r.get("persisted", True) else " (session only)"}</span>'
            for r in state.get("corrections_log", [])
        ) + "</div>")

    st.markdown("")
    c1, c2, c3 = st.columns([1.5, 1.2, 4])
    with c1:
        if st.button("Continue to evidence board  →", type="primary", key="audit_continue", width="stretch"):
            go(SCREENS[4])


# --------------------------------------------------------------------------- screen 5: Evidence board

def screen_board() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked_card("No evidence yet", "Run the pipeline first &mdash; the evidence board is built from verified quotes only.", "Go to run", SCREENS[2])
        return
    ev_all = state["evidence"]
    hyps = state["hypotheses"]
    ivs = state["interviews"]
    h(
        f"""
        <div style="margin-top:.7rem">
          <div class="ss-kicker">Screen 5 &middot; Evidence board</div>
          <div class="ss-title">One cell per person. Behaviour only.</div>
          <div class="ss-sub">Each cell is the highest ladder level one participant reached for one hypothesis, from verified, uncontaminated quotes. A hatched cell is contaminated-only and carries weight 0; a red ring means the person also described contradicting behaviour; &#9660; marks a contrary unit. Click any cell to read the quotes behind it, then press Show on a quote to highlight its source line.</div>
        </div>
        """
    )
    # legend
    legend_bits = [f'<span><i style="background:var(--l0)"></i>L0 · {esc(LADDER_DESCRIPTIONS[0].split(".")[0])}</span>']
    legend_bits = [
        f'<span><i style="background:var(--l0)"></i>L0 compliment</span>',
        f'<span><i style="background:var(--l1)"></i>L1 opinion</span>',
        f'<span><i style="background:var(--l2)"></i>L2 past behaviour</span>',
        f'<span><i style="background:var(--l3)"></i>L3 workaround / spent</span>',
        f'<span><i style="background:var(--l4)"></i>L4 commitment</span>',
        '<span><i style="background:var(--surface-3);background-image:repeating-linear-gradient(135deg, rgba(31,30,28,.3) 0 2px, transparent 2px 5px)"></i>contaminated only · weight 0</span>',
        '<span><i style="background:var(--surface);box-shadow:inset 0 0 0 2px var(--danger)"></i>has contradicting unit (&#9660;)</span>',
    ]
    h('<div class="ss-legend">' + "".join(legend_bits) + "</div>")

    h_opts = [x["id"] for x in hyps]
    if st.session_state.get("board_h") not in h_opts:
        st.session_state["board_h"] = h_opts[0]
    hlabels = {x["id"]: f"{x['id']} · {ev_all[x['id']]['lean']}" for x in hyps}
    h('<div class="ss-kicker">Choose a hypothesis</div>')
    picked = st.pills("Hypothesis", h_opts, format_func=lambda x: hlabels.get(x, x), key="board_h", label_visibility="collapsed")
    if picked is None:
        picked = h_opts[0]
        st.session_state["board_h"] = h_opts[0]
    hid = picked
    e = ev_all[hid]
    hrec = next(x for x in hyps if x["id"] == hid)
    cells = e.get("cells", {})

    h(
        f'<div style="display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:.6rem 0 .55rem 0">'
        f'{pill(hid, "ss-pill-neutral")}<span style="font-family:var(--font-display);font-size:1.28rem;line-height:1.3">{esc(hrec["text"])}</span>{pill(e["lean"], LEAN_PILL.get(e["lean"], "ss-pill-neutral"))}</div>'
    )

    # default selection: strongest clean cell, else contaminated-only, else any with units, else first
    sel = st.session_state["selected_cell"].get(hid)
    if sel not in cells:
        def rank(iid: str):
            c = cells.get(iid) or {}
            return (c.get("support_level") if c.get("support_level") is not None else -1, c.get("contaminated_level") or -1, 1 if c.get("has_evidence") else 0, -ivs.index(next(x for x in ivs if x["id"] == iid)))
        sel = max([iv["id"] for iv in ivs], key=rank)
        st.session_state["selected_cell"][hid] = sel

    # dynamic cell colours
    st.markdown(matrix_css(hid, cells, sel), unsafe_allow_html=True)
    widths = [1.55] + [1.0] * len(ivs)
    cols = st.columns(widths, gap="small")
    with cols[0]:
        h(
            f'<div style="padding-top:.35rem"><div class="ss-kicker" style="margin-bottom:.15rem">{esc(hid)} &middot; {esc(e["lean"])}</div>'
            f'<div class="ss-small">Support L2+: <b>{e["support_people_l2plus"]}</b> · L3+: <b>{e["support_people_l3plus"]}</b><br>Contradict L2+: <b>{e["contradict_people_l2plus"]}</b> · contaminated {int(round(e["contaminated_share"] * 100))}%</div></div>'
        )
    for j, iv in enumerate(ivs):
        cell = cells.get(iv["id"]) or {}
        lbl, _cls = cell_view(cell)
        with cols[j + 1]:
            h(f'<div style="text-align:center;margin-bottom:.15rem"><b style="font-size:.82rem">{esc(short_person(iv.get("person", iv["id"])))}</b><div class="ss-muted" style="font-size:.66rem;line-height:1.1">{esc(iv.get("segment", ""))[:15]}</div></div>')
            if st.button(lbl, key=f"cell_{hid}_{iv['id']}", width="stretch"):
                st.session_state["selected_cell"][hid] = iv["id"]
                st.session_state["focus_unit"].pop(hid, None)
                st.rerun()

    # lean banner
    h(
        f'<div class="ss-banner" style="background:var(--surface);border:1px solid var(--border);margin-top:.7rem">'
        f'<b>Agent lean (rule, not a verdict):</b> {esc(e["lean"])} &mdash; {esc(e["lean_reason"])} '
        f'<span class="ss-muted">Evidence score {e["evidence_score"]:.1f} (sum of ladder weights over clean supporting units; people-counted, never quote-counted).</span></div>'
    )
    if e["lean"] == LEAN_NO_EVIDENCE:
        h('<div class="ss-banner ss-banner-warn"><b>No behavioural evidence (L2+).</b> Every supporting unit is either a compliment/hypothetical (L0/L1), contradicted, or contaminated by a flagged question. Polite interest is shown below with weight 0 &mdash; do not read it as demand.</div>')

    # saturation
    sat_html = saturation_html(e)
    if sat_html:
        h(sat_html)

    # detail for selected cell
    sel_iv = next(x for x in ivs if x["id"] == sel)
    sel_cell = cells.get(sel) or {}
    units_here = [u for u in e["units"] if u["interview_id"] == sel]
    units_here.sort(key=lambda u: (bool(u.get("contaminated")), -int(u.get("ladder", 0)), -int(u.get("turn_id", 0))))
    h('<div class="ss-kicker" style="margin-top:.2rem">Selected cell &mdash; quotes behind it</div>')
    c1, c2 = st.columns([1.05, 2], gap="large")
    with c1:
        rel_pill = ""
        if sel_cell.get("support_level") is not None:
            rel_pill = pill(f"Support {LADDER_SHORT[sel_cell['support_level']]}", "ss-pill-ok")
        elif sel_cell.get("contaminated_only"):
            rel_pill = pill("Contaminated only · weight 0", "ss-pill-neutral")
        elif sel_cell.get("contradict_level") is not None:
            rel_pill = pill(f"Contradicts {LADDER_SHORT[sel_cell['contradict_level']]}", "ss-pill-danger")
        else:
            rel_pill = pill("No evidence for this hypothesis", "ss-pill-neutral")
        h(
            f'<div class="ss-card" style="box-shadow:none"><div style="display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-bottom:.2rem">'
            f'<b style="font-family:var(--font-display);font-size:1.16rem">{esc(sel_iv.get("person", sel_iv["id"]))}</b>{rel_pill}</div>'
            f'<div class="ss-muted">{esc(sel_iv.get("segment", ""))} · {esc(sel_iv.get("id", ""))} · provenance: {esc(sel_iv.get("provenance_label") or sel_iv.get("provenance", "live"))}</div></div>'
        )
        if not units_here:
            h(f'<div class="ss-card-quiet"><div class="ss-small">No unit from {esc(sel_iv["id"])} mapped to {esc(hid)}. That is an empty cell, not weak support.</div></div>')
        focus = st.session_state["focus_unit"].get(hid)
        if units_here and not focus:
            focus = units_here[0]["unit_id"]
        for u in units_here:
            uc1, uc2 = st.columns([1, 0.17])
            with uc1:
                h(quote_block(u))
            with uc2:
                if u.get("turn_id"):
                    is_focus = focus == u["unit_id"]
                    if st.button("Hide" if is_focus else "Show", key=f"show_{hid}_{u['unit_id']}", width="stretch", help="Highlight this quote's line in the source transcript on the right."):
                        st.session_state["focus_unit"][hid] = "" if is_focus else u["unit_id"]
                        st.rerun()
        cc = counter_case_html(e)
        if cc:
            h(cc)
    with c2:
        focus_unit = next((u for u in units_here if u["unit_id"] == st.session_state["focus_unit"].get(hid)), None)
        if focus_unit is None and units_here:
            focus_unit = units_here[0]
        hl_note = "highlighted line = verified quote"
        if focus_unit and focus_unit.get("answering_question_id"):
            hl_note += " · red-tinted question = contaminated the answer (weight 0)"
        h(
            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:.3rem">'
            f'<div><div class="ss-kicker" style="margin:0">Source transcript &middot; {esc(sel_iv["id"])}</div>'
            f'<div class="ss-muted">{esc(sel_iv.get("title", ""))}</div></div>'
            f'<div class="ss-muted">{hl_note}</div></div>'
        )
        focus_for_hl = next((u for u in units_here if u["unit_id"] == (st.session_state["focus_unit"].get(hid) or (focus_unit or {}).get("unit_id"))), None)
        h(f'<div class="ss-card" style="padding:.8rem .9rem">{transcript_html(sel_iv, focus_unit=focus_for_hl)}</div>')
        if sel_iv.get("needs_confirmation"):
            h('<div class="ss-banner ss-banner-warn">Speaker roles for this interview were inferred and need confirmation (Screen 2 in a live run).</div>')

    st.markdown("")
    c1, c2 = st.columns([1.9, 5])
    with c1:
        if st.button("Continue to decision checkpoint  →", type="primary", key="board_continue", width="stretch"):
            go(SCREENS[5])


# --------------------------------------------------------------------------- screen 6: Decision checkpoint

def screen_checkpoint() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked_card("Nothing to decide yet", "Run the pipeline first &mdash; the checkpoint opens on real, verified evidence.", "Go to run", SCREENS[2])
        return
    hyps = state["hypotheses"]
    ev_all = state["evidence"]
    h(
        """
        <div style="margin-top:.7rem">
          <div class="ss-kicker">Screen 6 &middot; Blocking human checkpoint</div>
          <div class="ss-title">The agent does not decide. You do.</div>
          <div class="ss-sub">For every hypothesis: lock your prior before the evidence is revealed, read the strongest case against first, then write your verdict and your reason. If your verdict contradicts the evidence lean &mdash; or claims support without L3+ behaviour &mdash; the override is flagged and your justification is logged in the memo.</div>
        </div>
        """
    )
    saved_n = sum(1 for x in hyps if get_dec(x["id"]).get("saved"))
    h(f'<div class="ss-muted" style="margin-bottom:.25rem">{saved_n} of {len(hyps)} decisions saved · the memo stays locked until every hypothesis has a verdict and a written reason.</div>')
    st.progress(saved_n / max(1, len(hyps)))
    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)

    for hrec in hyps:
        hid = hrec["id"]
        e = ev_all[hid]
        d = get_dec(hid)
        with st.container(border=True):
            h(
                f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:.15rem">{pill(hid, "ss-pill-neutral")}'
                f'<span style="font-family:var(--font-display);font-size:1.2rem;line-height:1.3">{esc(hrec["text"])}</span>'
                + (pill(e["lean"], LEAN_PILL.get(e["lean"], "ss-pill-neutral")) if d.get("prior_locked") else '<span class="ss-pill ss-pill-neutral">evidence hidden until prior is locked</span>')
                + "</div>"
            )
            if not d.get("prior_locked"):
                h('<div class="ss-small" style="margin:.35rem 0 .4rem 0"><b>Step 1.</b> Before you see the evidence: how likely is this hypothesis after the calls you have run so far?</div>')
                p1, p2 = st.columns([1.1, 1])
                with p1:
                    prior = st.selectbox("Your prior", PROVIDERS, index=None, placeholder="Choose your honest prior…", key=f"prior_{hid}", label_visibility="collapsed")
                with p2:
                    if st.button("Lock prior & reveal evidence", key=f"lockprior_{hid}", type="primary", disabled=prior is None, width="stretch"):
                        d["prior"] = prior
                        d["prior_locked"] = True
                        st.rerun()
                continue
            # ---- evidence card (revealed)
            h(f'<div class="ss-prior">Your prior, recorded before seeing this: <b>{esc(d.get("prior", "—"))}</b></div>')
            h(counter_case_html(e))
            if not e.get("counter_case"):
                h('<div class="ss-banner" style="background:var(--surface-2);border:1px solid var(--border);margin:.4rem 0 .5rem 0"><b>Counter-case:</b> none survived citation checks this round.</div>')
            h(stats_html([
                (e["support_people_l2plus"], "supporters at L2+", "ss-good" if e["support_people_l2plus"] else ""),
                (e["support_people_l3plus"], "supporters at L3+", "ss-good" if e["support_people_l3plus"] else ""),
                (e["contradict_people_l2plus"], "contradictors at L2+", "ss-bad" if e["contradict_people_l2plus"] else ""),
                (f"{int(round(e['contaminated_share'] * 100))}%", "of support units contaminated", ""),
                (f"{e['evidence_score']:.1f}", "evidence score", ""),
            ]))
            h(f'<div class="ss-small" style="margin-bottom:.35rem"><b>Agent lean (rule):</b> {esc(e["lean"])} &mdash; {esc(e["lean_reason"])}</div>')
            top = []
            if e.get("top_support"):
                top.append(e["top_support"])
            if e.get("top_counter"):
                top.append(e["top_counter"])
            if e["lean"] == LEAN_NO_EVIDENCE and e.get("top_contaminated"):
                top.append(e["top_contaminated"])
            for u in top:
                h(quote_block(u, big=False))
            b1, b2 = st.columns([1.9, 1.2])
            with b1:
                with st.expander(f"Full evidence trail for {hid} ({len(e['units'])} unit(s)) and interview-quality context"):
                    if e["units"]:
                        for u in sorted(e["units"], key=lambda x: (bool(x.get("contaminated")), -int(x.get("ladder", 0)))):
                            h(quote_block(u))
                    else:
                        st.caption("No verified unit mapped to this hypothesis.")
                    cc = [u for u in e["units"] if u["interview_id"] == (e["units"][0]["interview_id"] if e["units"] else "")]
                    h(f'<div class="ss-muted" style="margin-top:.4rem">Open the evidence board to see every quote in its transcript. Overall question-quality score this round: {state.get("quality_overview", {}).get("overall_score", 100)}% OK.</div>')
            with b2:
                if st.button("Open evidence board for " + hid, key=f"toboard_{hid}", width="stretch"):
                    st.session_state["board_h"] = hid
                    go(SCREENS[4])

            # ---- saved state or form
            if d.get("saved"):
                h(
                    f'<div class="ss-saved"><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:.25rem"><span class="ss-kicker" style="margin:0">Decision saved</span>'
                    f'{pill(d["verdict"], LEAN_PILL.get(d["verdict"], "ss-pill-info"))}'
                    + (pill("override logged", "ss-pill-warn") if d.get("override") else "")
                    + "</div>"
                    f'<div class="ss-small"><b>Your reason:</b> {esc(d["reason"])}</div>'
                    + (f'<div class="ss-small" style="margin-top:.3rem"><b>Override justification:</b> {esc(d.get("override_note", ""))}<br><span class="ss-muted">Flagged because: {esc(d.get("override_flag", ""))}</span></div>' if d.get("override") else "")
                    + "</div>"
                )
                if st.button("Edit verdict", key=f"edit_{hid}"):
                    d["saved"] = False
                    st.rerun()
                continue

            h('<div class="ss-kicker" style="margin-top:.75rem">Step 2 &mdash; your verdict</div>')
            v1, v2 = st.columns([1, 2.2])
            with v1:
                verdict = st.selectbox("Verdict", VERDICT_OPTIONS, index=None, placeholder="Your verdict…", key=f"verdict_{hid}", label_visibility="collapsed")
            flagged, note = check_override(verdict, e) if verdict else (False, "")
            onote = ""
            with v2:
                if flagged:
                    h(
                        f'<div class="ss-banner ss-banner-warn" style="margin-bottom:.3rem"><b>Override check:</b> {esc(note)}. You may still decide this &mdash; the agent is not the authority &mdash; but write why, and it will be logged in the memo.</div>'
                    )
                reason = st.text_area("Your reason (required)", key=f"reason_{hid}", height=86, placeholder="In your own words: what did these calls teach you, and what will you do next?", label_visibility="collapsed")
            if flagged:
                onote = st.text_area("Override justification (required because your verdict differs from the evidence or lacks L3+)", key=f"onote_{hid}", height=64, placeholder="Why are you overriding the agent's lean?")
            errs = []
            if not verdict:
                errs.append("Choose a verdict.")
            if len((reason or "").strip()) < 10:
                errs.append("Write your reason (at least a sentence).")
            if flagged and len((onote or "").strip()) < 10:
                errs.append("Write an override justification (at least a sentence).")
            if st.button("Save decision", key=f"save_{hid}", type="primary", disabled=bool(errs)):
                d.update({
                    "verdict": verdict, "reason": (reason or "").strip(), "override": bool(flagged),
                    "override_note": (onote or "").strip() if flagged else "", "override_flag": note if flagged else "",
                    "saved": True, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                })
                st.rerun()
            if verdict and errs and (reason or onote):
                h(f'<div class="ss-muted">Still needed: {esc("; ".join(errs))}</div>')

    all_saved = all(get_dec(x["id"]).get("saved") for x in hyps)
    st.markdown("")
    if all_saved:
        h('<div class="ss-banner ss-banner-accent"><b>All decisions saved.</b> The memo is unlocked: your verdicts and reasons, the evidence trail, override log, question-quality report and next-round plan.</div>')
        _, c, _ = st.columns([1.6, 1.6, 2])
        with c:
            if st.button("Open decision memo  →", type="primary", key="to_memo", width="stretch"):
                go(SCREENS[6])
    else:
        rem = [x["id"] for x in hyps if not get_dec(x["id"]).get("saved")]
        h(f'<div class="ss-banner ss-banner-warn"><b>Memo locked.</b> Still waiting on: {esc(", ".join(rem))}. A verdict without a written reason is not a decision.</div>')


# --------------------------------------------------------------------------- screen 7: Memo

def _pdf_bytes(md: str) -> bytes | None:
    try:
        tmp = Path(tempfile.gettempdir()) / f"signalsift_memo_{hashlib.md5(md.encode('utf-8')).hexdigest()[:10]}.pdf"
        memo_to_pdf(md, str(tmp))
        return tmp.read_bytes()
    except Exception:
        return None


def screen_memo() -> None:
    state = st.session_state.get("state")
    if state is None:
        locked_card("No memo yet", "Run the pipeline, read the evidence board, then pass the decision checkpoint.", "Go to run", SCREENS[2])
        return
    hyps = state["hypotheses"]
    decisions = st.session_state["decisions"]
    missing = [x["id"] for x in hyps if not get_dec(x["id"]).get("saved")]
    if missing:
        locked_card(
            "The memo is locked until you decide.",
            f"Every hypothesis needs a verdict and a written reason first. Still open: <b>{esc(', '.join(missing))}</b>.",
            "Go to decision checkpoint", SCREENS[5],
        )
        return
    ev_all = state["evidence"]
    memo_md = build_memo(state, decisions)
    run_id = state.get("run_log", {}).get("run_id", "run")
    log_json = json.dumps(
        {"app_version": VERSION, "mode": state.get("mode"), "run_id": run_id, "settings": state.get("settings"),
         "quality_overview": state.get("quality_overview"), "run_log": state.get("run_log"),
         "corrections": state.get("corrections_log", []),
         "note": "Exported from SignalSift. Contains no API keys, no prompts and no transcript text."},
        indent=1, ensure_ascii=False,
    )
    pdf = _pdf_bytes(memo_md)
    h(
        """
        <div style="margin-top:.7rem">
          <div class="ss-kicker">Screen 7 &middot; Decision memo</div>
          <div class="ss-title">Your decision, with its evidence trail.</div>
          <div class="ss-sub">One page per hypothesis: your prior, your verdict, your reason, the counter-evidence first, the verified quote table, override log, question-quality report and the next-round plan with five rewritten questions.</div>
        </div>
        """
    )
    d1, d2, d3 = st.columns([1.3, 1.3, 1.3])
    with d1:
        st.download_button("Download memo (.md)", data=memo_md.encode("utf-8"), file_name=f"signalsift_decision_memo_{run_id}.md", mime="text/markdown", type="primary", key="dl_md", width="stretch")
    with d2:
        if pdf is not None:
            st.download_button("Download memo (.pdf)", data=pdf, file_name=f"signalsift_decision_memo_{run_id}.pdf", mime="application/pdf", key="dl_pdf", width="stretch")
        else:
            st.button("PDF unavailable", disabled=True, key="dl_pdf_na", width="stretch")
    with d3:
        st.download_button("Download run log (.json)", data=log_json.encode("utf-8"), file_name=f"signalsift_run_log_{run_id}.json", mime="application/json", key="dl_log", width="stretch")

    # glance
    rows = []
    for i, hrec in enumerate(hyps, start=1):
        hid = hrec["id"]
        e = ev_all[hid]
        d = decisions.get(hid, {})
        ov_txt = '<span class="ss-pill ss-pill-warn">Yes — logged</span>' if d.get("override") else "No"
        rows.append(
            f'<tr><td style="padding:7px 8px;color:var(--text-3);font-family:var(--font-mono);font-size:.74rem">H{i}</td>'
            f'<td style="padding:7px 8px;font-size:.87rem">{esc(hrec["text"])}</td>'
            f'<td style="padding:7px 8px;font-size:.82rem;color:var(--text-2)">{esc(d.get("prior", "—"))}</td>'
            f'<td style="padding:7px 8px">{pill(d.get("verdict", "—"), LEAN_PILL.get(d.get("verdict"), "ss-pill-info"))}</td>'
            f'<td style="padding:7px 8px;font-size:.82rem">{esc(e["lean"])}</td>'
            f'<td style="padding:7px 8px;text-align:center;font-size:.85rem">{e["support_people_l3plus"]}</td>'
            f'<td style="padding:7px 8px;font-size:.82rem">{ov_txt}</td></tr>'
        )
    h(
        '<div class="ss-card" style="padding:.6rem .5rem"><div class="ss-kicker" style="padding-left:8px">Decisions at a glance</div>'
        '<table style="width:100%;border-collapse:collapse"><thead><tr style="text-align:left;font-size:.7rem;text-transform:uppercase;letter-spacing:.05em;color:var(--text-3)">'
        '<th style="padding:4px 8px">#</th><th style="padding:4px 8px">Hypothesis</th><th style="padding:4px 8px">Your prior</th><th style="padding:4px 8px">Your verdict</th><th style="padding:4px 8px">Evidence lean</th><th style="padding:4px 8px;text-align:center">L3+</th><th style="padding:4px 8px">Override?</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )

    nr = state.get("next_round")
    if nr:
        wh = next((x for x in hyps if x["id"] == nr["hypothesis_id"]), {"text": ""})
        qlist = "".join(f'<li style="margin-bottom:.3rem">{esc(q)}</li>' for q in nr.get("questions", [])[:5])
        gaps = ""
        if nr.get("other_gaps"):
            gaps = '<div class="ss-muted" style="margin-top:.5rem">' + " · ".join(
                f'{esc(g["hypothesis_id"])} ({esc(g["lean"])}): {esc(g["gap"])}' for g in nr["other_gaps"]
            ) + "</div>"
        h(
            f'<div class="ss-card"><div class="ss-kicker">Next-round plan &middot; weakest hypothesis {esc(nr["hypothesis_id"])}</div>'
            f'<div style="font-family:var(--font-display);font-size:1.25rem;line-height:1.3;margin-bottom:.3rem">{esc(wh["text"])}</div>'
            f'<div class="ss-small"><b>Target segment:</b> {esc(nr.get("target_segment", "—"))} &nbsp;·&nbsp; <b>Why:</b> {esc(nr.get("why", "—"))} &nbsp;·&nbsp; <span class="ss-muted">plan source: {esc(nr.get("source", "—"))}</span></div>'
            f'<div class="ss-kicker" style="margin-top:.75rem">5 rewritten questions to ask next</div><ol style="margin:.2rem 0 0 1.1rem;padding:0;font-size:.92rem;line-height:1.55">{qlist}</ol>{gaps}</div>'
        )

    st.markdown('<div class="ss-kicker" style="margin-top:1rem">Full memo preview</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(memo_md)


# --------------------------------------------------------------------------- main

def main() -> None:
    init_state()
    if "_pending_nav" in st.session_state:
        st.session_state["nav"] = st.session_state.pop("_pending_nav")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(EXTRAS, unsafe_allow_html=True)
    state = st.session_state.get("state")
    topbar(state)
    st.markdown('<div class="ss-navwrap"></div>', unsafe_allow_html=True)
    cur = st.pills("Navigation", SCREENS, key="nav", label_visibility="collapsed")
    if cur is None:
        cur = SCREENS[0]
        st.session_state["nav"] = SCREENS[0]
    if cur == SCREENS[0]:
        screen_setup()
    elif cur == SCREENS[1]:
        screen_interviews()
    elif cur == SCREENS[2]:
        screen_run()
    elif cur == SCREENS[3]:
        screen_audit()
    elif cur == SCREENS[4]:
        screen_board()
    elif cur == SCREENS[5]:
        screen_checkpoint()
    else:
        screen_memo()
    footer()


if __name__ == "__main__":
    main()
