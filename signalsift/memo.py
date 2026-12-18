"""Decision memo builder (FR10) + Markdown/PDF export."""
from __future__ import annotations

import os
import textwrap
from datetime import datetime, timezone
from typing import Any

from .constants import LADDER_LABELS, LADDER_SHORT, LEAN_NO_EVIDENCE, VERDICTS


def _cell(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ").strip()


def _dec(state: dict[str, Any], hid: str) -> dict[str, Any]:
    return (state.get("decisions") or {}).get(hid, {})


def build_memo(state: dict[str, Any], decisions: dict[str, Any] | None = None) -> str:
    if decisions is not None:
        state = dict(state)
        state["decisions"] = decisions
    hyp = state["hypotheses"]
    ivs = state["interviews"]
    ev = state["evidence"]
    log = state.get("run_log", {})
    q = state.get("quality_overview", {})
    L: list[str] = []
    now = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    mode = state.get("mode", "live")
    mode_label = {
        "cached": "Cached replay (0 API calls)",
        "heuristic": "Offline / heuristic (no LLM)",
        "live": "Live run",
    }.get(mode, mode)

    L.append("# SignalSift — Discovery Decision Memo")
    L.append("")
    L.append(f"**Generated:** {now} · **Run mode:** {mode_label} · **Agent version:** {state.get('app_version','1.0.0')}")
    if state.get("corpus_label"):
        L.append(f"**Corpus:** {state['corpus_label']}")
    L.append("")
    L.append("> SignalSift separates the polite *yes* from real customer evidence. Every quote below was checked against the source transcript by a deterministic verifier; the verdicts and reasons are the founder's, not the model's.")
    L.append("")

    # ---- Headline decisions
    L.append("## 1. Decisions at a glance")
    L.append("")
    L.append("| # | Hypothesis | Your prior | **Final verdict** | Evidence lean (rule) | L3+ supporters | Override? |")
    L.append("|---|---|---|---|---|---|---|")
    for i, h in enumerate(hyp, start=1):
        hid = h["id"]
        e = ev[hid]
        d = _dec(state, hid)
        L.append(
            f"| {i} | {_cell(h['text'])} | {_cell(d.get('prior','—'))} | **{_cell(d.get('verdict','—'))}** | "
            f"{_cell(e['lean'])} | {e['support_people_l3plus']} | {'Yes — logged' if d.get('override') else 'No'} |"
        )
    L.append("")

    # ---- Founder reasoning
    L.append("## 2. Founder reasoning (required for every verdict)")
    L.append("")
    for i, h in enumerate(hyp, start=1):
        hid = h["id"]
        d = _dec(state, hid)
        e = ev[hid]
        L.append(f"### {i}. {h['text']}")
        L.append("")
        L.append(f"- **Prior (recorded before seeing the evidence):** {d.get('prior','—')}")
        L.append(f"- **Final verdict:** **{d.get('verdict','—')}**")
        L.append(f"- **Founder's reason:** {d.get('reason','—')}")
        L.append(f"- **Agent's evidence lean (deterministic rule, not an LLM verdict):** {e['lean']} — {e['lean_reason']}")
        if d.get("override"):
            L.append(f"- **Override logged:** {d.get('override_note','')}")
        L.append("")
        if e["lean"] == LEAN_NO_EVIDENCE:
            L.append("> **No behavioural evidence.** No uncontaminated L2+ unit was found for this hypothesis. Polite interest and hypothetical answers are shown below but carry weight 0.")
            L.append("")
        # Counter-evidence first
        L.append("**Counter-evidence first**")
        if e.get("counter_case"):
            cited = ", ".join(e.get("counter_case_cited_ids", []))
            L.append(f"- {e['counter_case']} _(cited: {cited}; source: {e.get('counter_source','—')})_")
        else:
            L.append("- None found in this round.")
        if e.get("counter_case_discarded"):
            L.append("- _(An uncited or invalid devil's-advocate claim was discarded by the citation checker.)_")
        if e.get("top_counter"):
            tc = e["top_counter"]
            L.append(f"- Strongest contrary unit: \u201c{tc['quote']}\u201d — {tc['person']} ({tc['segment']}), {LADDER_SHORT[tc['ladder']]}, line {tc['turn_id']}")
        L.append("")
        # Counts
        L.append("**Evidence summary**")
        L.append(f"- Support: {e['support_people']} participant(s) with uncontaminated evidence; **L2+ = {e['support_people_l2plus']}**, **L3+ = {e['support_people_l3plus']}**.")
        L.append(f"- Contradict: {e['contradict_people']} participant(s); L2+ = {e['contradict_people_l2plus']}.")
        L.append(f"- Contaminated share of support units: {int(round(e['contaminated_share']*100))}% ({e['contaminated_support_units']} of {e['total_support_units']} kept-weight 0).")
        sat = e.get("saturation", {})
        if sat:
            seg_txt = "; ".join(
                f"{seg}: {len(s['rows'])} call(s), new codes in last 2 = {s['new_codes_last2']} ({'saturated' if s['saturated'] else 'still open'})"
                for seg, s in sat.get("segments", {}).items()
            )
            L.append(f"- Saturation: {seg_txt}.")
        L.append("")
        # Evidence table
        L.append("**Evidence trail (verified quotes only)**")
        L.append("")
        if e["units"]:
            L.append("| Unit | Person (segment) | Ladder | Relation | Weight | Quote | Source | Verified |")
            L.append("|---|---|---|---|---|---|---|---|")
            for u in sorted(e["units"], key=lambda x: (-x["ladder"], x["interview_id"], x["turn_id"])):
                weight = "0 (contaminated)" if u["contaminated"] else str(LADDER_SHORT[u["ladder"]])
                rel = u["relation"] + (" (EXCLUDED)" if u["contaminated"] else "")
                src = f"{u['interview_id']} line {u['turn_id']}"
                if u.get("source_url"):
                    src += " · " + "; ".join(u["source_url"][:1])
                L.append(
                    f"| {u['unit_id']} | {_cell(u['person'])} ({_cell(u['segment'])}) | {LADDER_SHORT[u['ladder']]} | {rel} | "
                    f"{weight} | \u201c{_cell(u['quote'])}\u201d | {src} | {u.get('verify_score', 100)}% |"
                )
            L.append("")
        else:
            L.append("_No verified units mapped to this hypothesis._")
            L.append("")
        cont = [u for u in e["units"] if u["contaminated"]]
        if cont:
            L.append("**Contaminated units (shown for transparency, weight 0)**")
            for u in cont:
                L.append(f"- {u['unit_id']} · {u['person']} · {LADDER_SHORT[u['ladder']]} · \u201c{u['quote']}\u201d — {u['contamination_reason']}")
            L.append("")

    # ---- Interview quality
    L.append("## 3. Interview-quality report (question audit)")
    L.append("")
    L.append(f"**Overall quality score: {q.get('overall_score', 100)}% OK questions** · {q.get('total_questions', 0)} questions audited · {q.get('total_flagged', 0)} flagged")
    L.append("")
    L.append("| Interview | Person (segment) | Score | Questions | Flagged | L | H | P | M |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for iv in ivs:
        audits = [a for a in iv.get("audits", []) if not a.get("human_unflagged")]
        counts = {lab: sum(1 for a in audits if a["label"] == lab) for lab in ["LEADING", "HYPOTHETICAL", "PITCH", "MULTI-PART"]}
        L.append(
            f"| {iv['id']} | {_cell(iv.get('person', iv['id']))} ({_cell(iv.get('segment',''))}) | {iv.get('quality_score', 100)}% | "
            f"{iv.get('question_count', 0)} | {iv.get('flagged_count', 0)} | {counts['LEADING']} | {counts['HYPOTHETICAL']} | {counts['PITCH']} | {counts['MULTI-PART']} |"
        )
    L.append("")
    L.append("### Flagged questions and rewrites")
    L.append("")
    for iv in ivs:
        flagged = [a for a in iv.get("audits", []) if a.get("label") != "OK" and not a.get("human_unflagged")]
        if not flagged:
            continue
        L.append(f"**{iv['id']} — {iv.get('person', iv['id'])}**")
        L.append("")
        for a in flagged:
            L.append(f"- **{a['label']}** (line {a['turn_id']}): \u201c{_cell(a['text'])}\u201d  ")
            L.append(f"  Reason: {_cell(a.get('reason',''))}  ")
            L.append(f"  Rewrite: _{_cell(a.get('rewrite',''))}_")
        L.append("")
    unflagged = [a for iv in ivs for a in iv.get("audits", []) if a.get("human_unflagged")]
    if unflagged:
        L.append("### Founder un-flags (saved to corrections.json)")
        for a in unflagged:
            L.append(f"- {a['interview_id']} line {a['turn_id']} ({a['label']} → OK): founder judged this question fair. Linked answers' weight restored.")
        L.append("")

    # ---- Next round
    L.append("## 4. Next-round plan")
    L.append("")
    nr = state.get("next_round")
    if nr:
        wh = next((h for h in hyp if h["id"] == nr["hypothesis_id"]), {"text": ""})
        L.append(f"**Weakest hypothesis — {nr['hypothesis_id']}: {wh['text']}**")
        L.append("")
        L.append(f"- **Target segment:** {nr.get('target_segment','—')}")
        L.append(f"- **Why:** {nr.get('why','—')}")
        L.append(f"- **Plan source:** {nr.get('source','—')}")
        L.append("")
        L.append("**5 rewritten questions to ask next**")
        for i, qq in enumerate(nr.get("questions", [])[:5], start=1):
            L.append(f"{i}. {qq}")
        L.append("")
        if nr.get("other_gaps"):
            L.append("**Other gaps**")
            for g in nr["other_gaps"]:
                L.append(f"- {g['hypothesis_id']} ({g['lean']}): {g['gap']}")
            L.append("")
    else:
        L.append("_Next-round plan was not generated._")
        L.append("")

    # ---- Run log summary
    L.append("## 5. AI disclosure — run log summary")
    L.append("")
    totals = log.get("totals", {})
    L.append(f"- Mode: **{mode_label}** · Provider(s) used: {', '.join(f'{k} ({v})' for k, v in (totals.get('by_provider') or {}).items()) or ('none — ' + state.get('run_log', {}).get('note', 'no LLM calls'))}")
    L.append(f"- LLM calls: {totals.get('calls_ok', 0)} ok / {totals.get('calls_failed', 0)} failed · retries: {totals.get('retries', 0)} · provider fallbacks: {totals.get('fallbacks', 0)}")
    L.append(f"- Tokens: {totals.get('prompt_tokens', 0)} prompt + {totals.get('completion_tokens', 0)} completion · Prompt version: {log.get('prompt_version','—')} · Temperature: 0")
    L.append(f"- Interviews extracted by LLM: {totals.get('llm_interviews', 0)}/{totals.get('total_interviews', len(ivs))}; heuristic/degraded: {len(totals.get('degraded_interviews', []))}")
    L.append(f"- Quote verifier: {sum(len(iv.get('units', [])) for iv in ivs)} verified, {totals.get('dropped_quotes', q.get('total_dropped', 0))} dropped (fuzzy threshold 90)")
    L.append(f"- Prompt-injection lines blocked: {totals.get('injection_blocks', q.get('injection_blocked', 0))}")
    L.append(f"- Map source: {state.get('map_source','—')} · Devil's advocate source: {state.get('counter_source','—')}")
    if log.get("drop_in_replay_note"):
        L.append(f"- {log['drop_in_replay_note']}")
    L.append("")

    # ---- Provenance and limitations
    L.append("## 6. Provenance, privacy and limitations")
    L.append("")
    provs = {iv.get("provenance", "live") for iv in ivs}
    if "reconstructed" in provs:
        L.append("- **Corpus provenance:** the demo interviews are **reconstructed from public founder posts, newsletters and case studies** about investor updates. Participant answers are adapted from the cited public text (pseudonymised, no real names or handles); interviewer questions were written by the team and several are deliberately leading to exercise the audit. They are **not live interviews** and are labelled as reconstructed in the UI. Sources:")
        urls: list[str] = []
        for iv in ivs:
            for su in iv.get("source_urls", []):
                if su not in urls:
                    urls.append(su)
        for u in urls:
            L.append(f"  - {u}")
    else:
        L.append("- **Corpus provenance:** transcripts supplied by the user; processed locally first.")
    L.append("- **Privacy:** emails, phone numbers, URLs, handles and explicit name introductions are replaced with `[EMAIL]`/`[PHONE]`/`[LINK]`/`[HANDLE]`/`[NAME]` locally before any API call. Free-tier APIs may use data for training — use offline mode for sensitive calls.")
    L.append("- **Ladder weights are a transparent design choice** (L0=0, L1=1, L2=2, L3=3, L4=4). The score never replaces the founder's verdict.")
    L.append("- **Not a verdict machine:** the model labels and cites; it never writes the decision. If no L2+ evidence exists, the memo says so instead of inventing support.")
    L.append("- **Known limitations:** speaker-role detection on messy notes can be wrong (the UI asks you to confirm); saturation codes are approximate; the heuristic fallback is lower quality and is flagged in the run log.")
    L.append("")
    L.append("---")
    L.append("*SignalSift — separates the polite yes from real customer evidence, then makes you decide.*")
    return "\n".join(L)


def _latin1(s: str) -> str:
    s = (s.replace("\u2014", "-").replace("\u2013", "-").replace("\u2019", "'").replace("\u2018", "'")
         .replace("\u201c", '"').replace("\u201d", '"').replace("\u2026", "...").replace("\u20ac", "EUR")
         .replace("\u00b7", "-").replace("\u2192", "->").replace("\u2713", "OK").replace("\u26d4", "!"))
    return s.encode("latin-1", errors="replace").decode("latin-1")


def memo_to_pdf(md_text: str, out_path: str, font_path: str | None = None) -> str:
    """Very small Markdown-to-PDF renderer using fpdf2. Falls back to Helvetica (latin-1)."""
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(16, 16, 16)
    use_unicode = False
    fp = font_path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "DejaVuSans.ttf")
    if os.path.exists(fp):
        try:
            pdf.add_font("Sift", "", fp)
            fpb = fp.replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
            if os.path.exists(fpb):
                pdf.add_font("Sift", "B", fpb)
            use_unicode = True
        except Exception:
            use_unicode = False
    family = "Sift" if use_unicode else "Helvetica"

    def txt(s: str) -> str:
        return s if use_unicode else _latin1(s)

    def write_line(s: str, size: int = 9.5, style: str = "", color=(27, 31, 36), space_after: float = 1.6, indent: float = 0):
        if use_unicode and style == "B" and not os.path.exists(fp.replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")):
            style = ""
        pdf.set_font(family, style, size)
        pdf.set_text_color(*color)
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(0, size * 0.52, txt(s), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(space_after)

    pdf.add_page()
    for raw in md_text.split("\n"):
        line = raw.rstrip()
        if not line:
            pdf.ln(2.2)
            continue
        if line.startswith("# "):
            pdf.ln(1)
            write_line(line[2:], 18, "B", (31, 111, 92), 3)
        elif line.startswith("## "):
            pdf.ln(2)
            write_line(line[3:], 13, "B", (31, 111, 92), 2)
        elif line.startswith("### "):
            pdf.ln(1)
            write_line(line[4:], 11, "B", (27, 31, 36), 1.5)
        elif line.startswith("|"):
            if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            cells = [c.replace("**", "") for c in cells]
            row = "  |  ".join(cells)
            write_line(row, 7.2, "", (60, 68, 76), 0.6)
        elif line.startswith("> "):
            write_line(line[2:].replace("**", "").replace("*", ""), 9.5, "", (110, 70, 20), 2.5, indent=3)
        elif line.startswith("- ") or line.startswith("* "):
            write_line("• " + line[2:].replace("**", "").replace("_", ""), 9.5, "", (27, 31, 36), 1.2, indent=3)
        elif line.startswith("---"):
            pdf.ln(2)
        else:
            s = line.replace("**", "").replace("_", "")
            write_line(s, 9.5, "", (27, 31, 36), 1.8)
    pdf.output(out_path)
    return out_path
