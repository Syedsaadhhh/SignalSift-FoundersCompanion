"""Single light visual system for SignalSift. No component-level theme override lives elsewhere."""
from __future__ import annotations

CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root {
  --font-sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --bg: #FAFAF7; --surface: #FFFFFF; --surface-2: #F3F2EE;
  --border: #E6E4DD; --border-strong: #C9C6BC;
  --text: #14161A; --text-2: #4A4F57; --text-3: #6B7079;
  --accent: #B4690E; --accent-text: #9A5609; --accent-soft: #FDF3E3;
  --good: #1F7A4D; --good-soft: #E8F5EE;
  --danger: #B42318; --danger-soft: #FDECEA; --info: #2F5FA7;
  --radius: 14px; --shadow: 0 1px 2px rgba(20,22,26,.06);
}
* { box-sizing: border-box; }
html, body, .stApp { background: var(--bg) !important; color: var(--text) !important; }
.stApp, .stMarkdownContainer, .stMarkdownContainer *, .ss-hero, .ss-hero *, .ss-title, .ss-title *, .ss-brand, .ss-brand *, button, input, textarea, select, [data-baseweb] { font-family: var(--font-sans) !important; }
[data-testid="stHeader"] { background: transparent !important; height: 0 !important; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none !important; }
[data-testid="stMainBlockContainer"], .block-container { max-width: 1180px !important; padding: 28px 28px 64px !important; }
p, li, .ss-small, .ss-sub, .ss-how { font-size: 16px; line-height: 1.5; }
.ss-sub, .ss-how { max-width: 68ch; color: var(--text-2); }
.ss-muted, .stCaptionContainer { color: var(--text-3) !important; }
.ss-small { color: var(--text-2); }
h1, h2, h3, .ss-title, .ss-hero { color: var(--text); letter-spacing: -.02em; line-height: 1.1; margin: 0; }
h1, .ss-title { font-size: 40px; font-weight: 700; }
h2 { font-size: 22px; font-weight: 650; }
.ss-hero { font-size: 56px; font-weight: 700; margin: 48px 0 20px; max-width: 20ch; }
.ss-hero em { color: var(--accent); font-style: normal; }
.ss-kicker { color: var(--accent-text); font-size: 14px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; margin: 0 0 10px; }
.ss-topbar { display:flex; justify-content:space-between; align-items:center; gap:20px; padding: 8px 0 18px; border-bottom:1px solid var(--border); }
.ss-brand { display:flex; align-items:center; gap:12px; }
.ss-brand-mark { width:38px; height:38px; display:grid; place-items:center; color:var(--text); }
.ss-brand-mark svg { width:38px; height:38px; }
.ss-brand-name { font-size:22px; line-height:1.1; font-weight:700; letter-spacing:-.02em; }
.ss-brand-tag { color:var(--text-3); font-size:14px; margin-top:2px; }
.ss-chips { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.ss-pill, .ss-chip { display:inline-flex; align-items:center; border-radius:999px; padding:4px 10px; font-size:14px; font-weight:600; border:1px solid var(--border); background:var(--surface-2); color:var(--text-2); }
.ss-pill-ok, .ss-chip-g { background:var(--good-soft); color:var(--good); border-color:#B8DDC9; }
.ss-pill-warn { background:var(--accent-soft); color:var(--accent-text); border-color:#E8C997; }
.ss-pill-neutral, .ss-chip-n { background:var(--surface-2); color:var(--text-2); }
.ss-card, .ss-qcard, .ss-opt3, .ss-card-quiet, div[data-testid="stVerticalBlockBorderWrapper"] > div { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); box-shadow:var(--shadow); padding:24px; }
.ss-card, .ss-qcard, .ss-opt3, .ss-rule, .ss-saved { margin:0 0 24px; }
.ss-card-quiet { background:var(--surface-2); box-shadow:none; }
.ss-rule { background:var(--accent-soft); color:var(--text); border:1px solid #E8C997; border-radius:var(--radius); padding:24px; }
.ss-kill-rule b { display:inline-block; color:var(--accent); font-size:28px; line-height:1.15; margin-top:8px; }
.ss-banner { border:1px solid var(--border); border-radius:var(--radius); padding:18px 20px; margin:16px 0 24px; color:var(--text-2); background:var(--surface); }
.ss-banner-info { border-color:#BDD0EC; background:#EDF3FB; color:#244B82; }
.ss-banner-warn { border-color:#E8C997; background:var(--accent-soft); color:#754308; }
.ss-saved { background:var(--good-soft); border:1px solid #B8DDC9; border-radius:var(--radius); padding:20px; }
.ss-good-txt { color:var(--good); font-weight:700; }
.ss-prior { display:inline-flex; background:var(--surface-2); border:1px solid var(--border); border-radius:999px; padding:6px 12px; color:var(--text-2); margin-bottom:18px; }
.ss-quote { background:var(--surface); border:1px solid var(--border); border-left:4px solid var(--good); border-radius:10px; padding:18px 20px; margin:10px 0; }
.ss-quote-against { border-left-color:var(--danger); background:var(--danger-soft); }
.ss-quote-prompted { border-left-color:var(--accent); border-style:dashed; background:var(--surface-2); }
.ss-quote-text { font-size:18px; line-height:1.5; color:var(--text); }
.ss-quote-meta, .ss-qmeta { color:var(--text-3); font-size:14px; line-height:1.45; margin-top:8px; }
.ss-grey { color:var(--text-3) !important; text-decoration:line-through; text-decoration-color:var(--text-3); }
.ss-yes { border:1px solid var(--border); border-radius:10px; padding:14px 16px; margin:10px 0; background:var(--surface); }
.ss-yes.ss-prompted { opacity:1; border-style:dashed; border-color:#D7A85D; background:var(--surface); }
.ss-yes.ss-prompted::before { content:"prompted"; display:inline-flex; color:var(--accent-text); background:var(--accent-soft); border-radius:999px; padding:2px 8px; margin-right:8px; font-size:12px; font-weight:700; text-decoration:none; }
.ss-rewrite { background:var(--surface-2); color:var(--text-2); border-left:3px solid var(--accent); padding:12px 14px; margin-top:10px; border-radius:0 8px 8px 0; }
.ss-qtext { font-size:18px; line-height:1.45; color:var(--text); margin-top:10px; }
.ss-levels { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:10px; margin:18px 0 24px; }
.ss-levels > div { background:var(--surface-2); border:1px solid var(--border); border-radius:10px; padding:14px 10px; text-align:center; }
.ss-levels .n { font-size:28px; font-weight:700; font-variant-numeric:tabular-nums; }
.ss-levels .l { color:var(--text-2); font-size:14px; margin-top:4px; }
.ss-levels .strong .n { color:var(--good); }
.ss-steps8 { display:flex; gap:6px; margin:20px 0 8px; }
.ss-steps8 div { flex:1; height:5px; border-radius:3px; background:var(--border); }
.ss-steps8 div.done { background:#B9B7AF; }
.ss-steps8 div.on { background:var(--text); }
.ss-stepname { color:var(--text-3); font-size:14px; margin-bottom:36px; }
.ss-stepname b { color:var(--text); }
.ss-how { margin:28px 0 36px; }
.ss-opt3 { height:100%; }
.ss-opt3 h4 { font-size:18px; margin:0 0 12px; }
.ss-source-inline { margin:8px 0 2px; color:var(--text-2); font-size:14px; }
.ss-source-inline summary { cursor:pointer; color:var(--info); font-weight:600; }
.ss-source-inline div { background:var(--surface-2); border-radius:8px; padding:12px; margin-top:8px; }
.ss-turn { display:grid; grid-template-columns:34px 1fr; gap:10px; border-bottom:1px solid var(--border); padding:12px 0; color:var(--text-2); }
.ss-turn-id { color:var(--text-3); font-variant-numeric:tabular-nums; }
.ss-turn-role { color:var(--text); font-weight:700; }
.ss-turn-int { background:var(--surface-2); }
.ss-turn-hi { background:var(--accent-soft); }
.ss-tbl { width:100%; border-collapse:collapse; font-size:14px; }
.stMarkdown table { display:block; max-width:100%; overflow-x:auto; }
.ss-tbl th, .ss-tbl td { border-bottom:1px solid var(--border); padding:10px; text-align:left; }
.ss-tbl th { color:var(--text-2); font-weight:700; }
mark { background:#F8DFB8; color:var(--text); padding:1px 2px; }
button[kind="primary"], [data-testid="stBaseButton-primary"] { background:var(--text) !important; border-color:var(--text) !important; color:#fff !important; }
button[kind="primary"] *, [data-testid="stBaseButton-primary"] * { color:#fff !important; }
button[kind="secondary"], [data-testid="stBaseButton-secondary"] { background:var(--surface) !important; border:1px solid var(--border-strong) !important; color:var(--text) !important; }
button { border-radius:10px !important; min-height:42px; font-weight:600 !important; }
.st-key-nav [data-testid="stPills"] button, div[class*="st-key-nav"] button { background:var(--surface) !important; border:1px solid var(--border) !important; color:var(--text-2) !important; }
.st-key-nav [data-testid="stPills"] button *, div[class*="st-key-nav"] button * { color:var(--text-2) !important; }
.st-key-nav [data-testid="stPills"] button[aria-checked="true"], div[class*="st-key-nav"] button[aria-checked="true"] { background:var(--text) !important; color:#fff !important; border-color:var(--text) !important; }
.st-key-nav [data-testid="stPills"] button[aria-checked="true"] *, div[class*="st-key-nav"] button[aria-checked="true"] * { color:#fff !important; }
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div, textarea, input { background:var(--surface) !important; color:var(--text) !important; border-color:var(--border-strong) !important; border-radius:10px !important; }
[data-testid="stFileUploaderDropzone"], [data-testid="stExpander"] { background:var(--surface) !important; border:1px solid var(--border) !important; border-radius:var(--radius) !important; box-shadow:var(--shadow); }
[data-testid="stExpander"] summary { font-size:16px; font-weight:600; }
[data-testid="stMetricValue"], .ss-stat-num, .ss-levels .n { font-variant-numeric:tabular-nums; }
[data-testid="stRadioOption"]:focus-within { outline:2px solid var(--accent); outline-offset:2px; border-radius:8px; }
@media (prefers-reduced-motion: reduce) { *,*::before,*::after { animation:none !important; transition:none !important; } }
@media (max-width:720px) {
  [data-testid="stMainBlockContainer"], .block-container { padding:18px 16px 48px !important; }
  .ss-hero { font-size:40px; margin-top:28px; }
  h1,.ss-title { font-size:28px; }
  .ss-brand-tag { display:none; }
  .ss-topbar { align-items:flex-start; flex-wrap:wrap; }
  .ss-levels { grid-template-columns:repeat(2,1fr); }
  .ss-tbl { min-width:580px; }
}
</style>
"""
