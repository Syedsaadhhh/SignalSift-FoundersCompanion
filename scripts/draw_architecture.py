"""Draws docs/architecture.png with Pillow (installed with Streamlit). Run: python scripts/draw_architecture.py"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H = 1600, 980
BG, CARD, TEXT, MUTED, AMBER, GREEN, LINE = "#0d1526", "#16223a", "#e8edf5", "#9fb0c8", "#f2b13c", "#7ee0a1", "#3a4c6e"


def font(size: int, bold: bool = False):
    for name in (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


F_T, F_B, F_S = font(30, True), font(19, True), font(15)
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)


def box(x, y, w, h, title, lines, edge=LINE, tag=""):
    d.rounded_rectangle((x, y, x + w, y + h), 12, fill=CARD, outline=edge, width=3 if edge != LINE else 2)
    d.text((x + 14, y + 10), title, fill=TEXT, font=F_B)
    for i, ln in enumerate(lines):
        d.text((x + 14, y + 40 + i * 21), ln, fill=MUTED, font=F_S)
    if tag:
        tw = d.textlength(tag, font=F_S)
        d.rounded_rectangle((x + w - tw - 26, y + 10, x + w - 10, y + 32), 10, outline=edge, width=1)
        d.text((x + w - tw - 18, y + 12), tag, fill=edge, font=F_S)
    return (x, y, w, h)


def arrow(a, b, color=MUTED, label=""):
    (x1, y1), (x2, y2) = a, b
    d.line((x1, y1, x2, y2), fill=color, width=3)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    for s in (-0.45, 0.45):
        d.line((x2, y2, x2 - 14 * math.cos(ang + s), y2 - 14 * math.sin(ang + s)), fill=color, width=3)
    if label:
        d.text(((x1 + x2) / 2 + 6, (y1 + y2) / 2 - 20), label, fill=color, font=F_S)


d.text((40, 26), "SignalSift architecture: the model labels and cites, plain Python scores, the founder decides", fill=TEXT, font=F_T)
d.text((40, 66), "Amber = founder decides or approves. Green = deterministic check. Grey = AI step (free tier) with a no-AI fallback.", fill=MUTED, font=F_S)

b1 = box(40, 110, 330, 150, "1. Kill Criteria Lock", ["Founder writes a rule per hypothesis", "before seeing the data", "sha256 hash, edits logged", "as 'changed after data'"], AMBER, "founder")
b2 = box(40, 300, 330, 150, "2. Intake (no AI)", ["Upload or paste transcripts", "Speaker check, friendly errors", "PII scrub, injection lines flagged", "Source tag per interview"], GREEN, "rules")
b3 = box(430, 300, 360, 170, "3. Router (free tiers only)", ["Gemini free tier -> Groq free tier", "-> offline heuristics", "Strict JSON schemas, extra=forbid", "1 repair retry, 429 fallback banner", "Transcript passed as delimited data"], LINE, "AI")
b4 = box(850, 300, 330, 150, "4. Quote verifier", ["Quote must match the participant's", "words (fuzzy >= 90%) or it is dropped", "Injection text never becomes evidence"], GREEN, "rules")
b5 = box(1240, 300, 320, 170, "5. Scorer", ["Ladder: Compliment .. Committed", "People count once per level", "Prompted answers: 0 or x0.5", "Polite-no capped at Opinion", "Price reality check"], GREEN, "rules")
b6 = box(1240, 520, 320, 150, "6. Stress Test", ["Leave-one-out over people", "Strangers-only recount", "Reuses the scorer's lean rule"], GREEN, "rules")
b7 = box(850, 520, 330, 170, "7. Trust panel", ["Calls, tokens, retries, repairs", "Quotes rejected, heuristic mode", "Don't trust this run if: n<5,", ">50% prompted, >10% rejected,", "one person, strangers flip"], GREEN, "rules")
b8 = box(430, 520, 360, 190, "8. Decision checkpoint", ["Prior + confidence locked first", "Your rule result banner", "Stress warnings, counter-evidence first", "2 questions back to the founder", "3 options with evidence", "Override reason if against rule/evidence"], AMBER, "founder")
b9 = box(40, 520, 330, 190, "9. Next Move gate", ["Plan cheapest commitment ask", "Founder approves / edits / rejects", "Log entry BEFORE release", "Release = copy or mailto: only", "App never sends anything", "Outcome -> Committed or counter"], AMBER, "founder")
b10 = box(40, 760, 520, 150, "10. Decision Ledger (per session JSON)", ["Rules + hashes, sources, priors, verdicts, overrides,", "asks, outcomes, corrections. Export, re-import next round,", "'What changed since last round'. No shared server file."], AMBER, "founder")
b11 = box(620, 760, 420, 150, "11. Memo + run log", ["memo.md / .pdf, run_log.json", "Review time from the in-app timer", "AI calls and tokens from the run log"], GREEN, "rules")
b12 = box(1100, 760, 460, 150, "Devil's advocate (AI, cite-checked)", ["Strongest case against each lean", "Cited unit IDs must exist or the claim", "is discarded; heuristic fallback"], LINE, "AI")

arrow((205, 260), (205, 300))
arrow((370, 375), (430, 375))
arrow((790, 380), (850, 380))
arrow((1180, 380), (1240, 380))
arrow((1400, 470), (1400, 520))
arrow((1240, 600), (1180, 600))
arrow((850, 610), (790, 610))
arrow((430, 615), (370, 615))
arrow((205, 710), (205, 760))
arrow((560, 835), (620, 835))
arrow((1150, 760), (1150, 690), MUTED)
d.text((1160, 715), "counter-case feeds the cards", fill=MUTED, font=F_S)
d.line((370, 185, 820, 185), fill=AMBER, width=3)
d.line((820, 185, 820, 495), fill=AMBER, width=3)
d.line((820, 495, 700, 495), fill=AMBER, width=3)
arrow((700, 495), (700, 520), AMBER)
d.text((420, 160), "your rule is checked at the checkpoint", fill=AMBER, font=F_S)
arrow((205, 760), (205, 710), AMBER)
img.save(ROOT / "docs" / "architecture.png")
print("wrote docs/architecture.png")
