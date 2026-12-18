"""Design tokens + global CSS for SignalSift (calm-workspace direction, ink-green accent).

Tokens live here; components use var(--...) only. No external CSS framework.
"""
from __future__ import annotations

CSS = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,500&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
  --font-sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-display: "Newsreader", Georgia, "Times New Roman", serif;
  --font-mono: "JetBrains Mono", ui-monospace, "Cascadia Mono", Consolas, monospace;

  --bg: #fbfaf8;
  --surface: #ffffff;
  --surface-2: #f5f4f1;
  --surface-3: #eeece8;
  --border: #e7e4de;
  --border-strong: #d6d2ca;

  --text: #1f1e1c;
  --text-2: #5b5953;
  --text-3: #8b8880;

  --accent: #1f6f5c;
  --accent-2: #175a4a;
  --accent-soft: #e2f0eb;
  --accent-line: #b9d9cf;

  --danger: #b4462f;
  --danger-soft: #fbe8e2;
  --warn: #96610f;
  --warn-soft: #fbf0d8;
  --info: #2c5c8c;
  --info-soft: #e4eef8;
  --purple: #6f4694;
  --purple-soft: #f0e8f8;

  --l0: #d9dee5; --l0-fg: #1f1e1c;
  --l1: #f3c969; --l1-fg: #1f1e1c;
  --l2: #8fc1e3; --l2-fg: #10222e;
  --l3: #4f9f86; --l3-fg: #ffffff;
  --l4: #1f6f5c; --l4-fg: #ffffff;

  --radius-sm: 6px;
  --radius: 10px;
  --radius-lg: 16px;
  --shadow: 0 1px 2px rgba(31,30,28,.04), 0 6px 20px rgba(31,30,28,.06);
  --shadow-sm: 0 1px 2px rgba(31,30,28,.05);
}

/* ---------- app shell ---------- */
html, body, .stApp { background: var(--bg) !important; color: var(--text); }
.stApp { font-family: var(--font-sans); }
[data-testid="stHeader"] { background: transparent !important; height: 0 !important; }
[data-testid="stToolbar"] { right: 12px; top: 8px; }
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 1180px !important;
  padding-top: 1.1rem !important;
  padding-bottom: 3rem !important;
  padding-left: 1.6rem !important;
  padding-right: 1.6rem !important;
}
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"], .block-container { padding-left: .8rem !important; padding-right: .8rem !important; }
}

/* ---------- typography ---------- */
h1, h2, h3, .ss-display { font-family: var(--font-display) !important; color: var(--text); letter-spacing: -0.01em; }
h1 { font-size: 2.6rem !important; font-weight: 500 !important; line-height: 1.08 !important; }
h2 { font-size: 1.72rem !important; font-weight: 500 !important; line-height: 1.18 !important; }
h3 { font-size: 1.22rem !important; font-weight: 500 !important; }
p, li, label, .stMarkdown { font-family: var(--font-sans); }
code, .ss-mono { font-family: var(--font-mono) !important; font-size: .82em; }
a { color: var(--accent); text-decoration: none; border-bottom: 1px solid var(--accent-line); }
a:hover { border-bottom-color: var(--accent); }

.ss-kicker { font-family: var(--font-sans); font-size: .69rem; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; color: var(--text-3); margin: 0 0 .35rem 0; }
.ss-em { font-style: italic; color: var(--accent); }
.ss-title { font-family: var(--font-display); font-weight: 500; font-size: clamp(1.9rem, 3.4vw, 2.7rem); line-height: 1.08; letter-spacing: -0.01em; margin: 0 0 .45rem 0; color: var(--text); }
.ss-sub { font-size: .98rem; color: var(--text-2); max-width: 62ch; line-height: 1.55; margin: 0 0 1.1rem 0; }
.ss-muted { color: var(--text-3); font-size: .82rem; }
.ss-small { font-size: .82rem; color: var(--text-2); line-height: 1.5; }
.ss-mono { font-family: var(--font-mono); font-size: .8rem; }

/* ---------- top bar ---------- */
.ss-topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 2px 0 12px 0; border-bottom: 1px solid var(--border); margin-bottom: 6px; }
.ss-brand { display: flex; align-items: center; gap: 10px; }
.ss-brand-mark { width: 34px; height: 34px; border-radius: 10px; background: var(--accent); display: grid; place-items: center; box-shadow: var(--shadow-sm); flex: none; }
.ss-brand-name { font-family: var(--font-display); font-size: 1.5rem; font-weight: 600; letter-spacing: -0.01em; line-height: 1; }
.ss-brand-tag { font-size: .74rem; color: var(--text-3); margin-top: 2px; }
.ss-chips { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }

/* ---------- pills / chips ---------- */
.ss-pill { display: inline-flex; align-items: center; gap: 5px; padding: 2px 9px; border-radius: 999px; font-size: .71rem; font-weight: 600; letter-spacing: .01em; white-space: nowrap; line-height: 1.55; }
.ss-pill-ok { background: var(--accent-soft); color: var(--accent-2); }
.ss-pill-neutral { background: var(--surface-3); color: var(--text-2); }
.ss-pill-warn { background: var(--warn-soft); color: var(--warn); }
.ss-pill-danger { background: var(--danger-soft); color: var(--danger); }
.ss-pill-info { background: var(--info-soft); color: var(--info); }
.ss-pill-purple { background: var(--purple-soft); color: var(--purple); }
.ss-pill-l0 { background: var(--l0); color: var(--l0-fg); }
.ss-pill-l1 { background: var(--l1); color: var(--l1-fg); }
.ss-pill-l2 { background: var(--l2); color: var(--l2-fg); }
.ss-pill-l3 { background: var(--l3); color: var(--l3-fg); }
.ss-pill-l4 { background: var(--l4); color: var(--l4-fg); }

/* ---------- cards & banners ---------- */
.ss-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); padding: 1.15rem 1.25rem; box-shadow: var(--shadow); margin-bottom: .9rem; }
.ss-card-flat { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: .85rem 1rem; margin-bottom: .7rem; }
.ss-card-quiet { background: var(--surface-2); border: 1px solid var(--border); border-radius: var(--radius); padding: .85rem 1rem; margin-bottom: .7rem; }
.ss-banner { border-radius: var(--radius); padding: .7rem .95rem; font-size: .87rem; line-height: 1.5; margin-bottom: .85rem; border: 1px solid transparent; }
.ss-banner-info { background: var(--info-soft); border-color: #c9dcef; color: #1f456b; }
.ss-banner-accent { background: var(--accent-soft); border-color: var(--accent-line); color: #144638; }
.ss-banner-warn { background: var(--warn-soft); border-color: #ecd7a8; color: #6b4507; }
.ss-banner-danger { background: var(--danger-soft); border-color: #efc4b8; color: #7d2e1d; }
.ss-banner b { font-weight: 600; }

/* stat tiles */
.ss-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 9px; margin: .2rem 0 1rem 0; }
.ss-stat { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: .75rem .9rem .7rem .9rem; box-shadow: var(--shadow-sm); }
.ss-stat-num { font-family: var(--font-display); font-size: 1.85rem; font-weight: 500; line-height: 1; color: var(--text); }
.ss-stat-num.ss-good { color: var(--accent); }
.ss-stat-num.ss-bad { color: var(--danger); }
.ss-stat-label { font-size: .72rem; color: var(--text-3); margin-top: .3rem; letter-spacing: .02em; }

/* quality ring */
.ss-ring { width: 92px; height: 92px; border-radius: 50%; display: grid; place-items: center; flex: none; }
.ss-ring-inner { width: 72px; height: 72px; border-radius: 50%; background: var(--surface); display: grid; place-items: center; font-family: var(--font-display); font-size: 1.3rem; font-weight: 600; color: var(--text); }

/* ---------- interview quality rows ---------- */
.ss-qrow { border: 1px solid var(--border); border-radius: var(--radius); padding: .7rem .85rem; margin-bottom: .55rem; background: var(--surface); }
.ss-qrow-flagged { border-left: 3px solid var(--danger); }
.ss-qrow-ok { border-left: 3px solid var(--accent-line); }
.ss-qtext { font-size: .92rem; line-height: 1.45; color: var(--text); margin-bottom: .3rem; }
.ss-qmeta { font-size: .8rem; color: var(--text-2); line-height: 1.5; margin: .15rem 0; }
.ss-rewrite { background: var(--accent-soft); border-radius: var(--radius-sm); padding: .35rem .6rem; font-size: .82rem; color: #144638; margin-top: .35rem; line-height: 1.45; }

/* ---------- evidence matrix ---------- */
.ss-matrix { width: 100%; border-collapse: separate; border-spacing: 6px; margin-bottom: .2rem; }
.ss-matrix th { font-size: .7rem; font-weight: 600; color: var(--text-3); text-align: left; padding: 0 2px 4px 2px; letter-spacing: .04em; text-transform: uppercase; }
.ss-matrix td { vertical-align: middle; }
.ss-matrix .hcell { font-size: .78rem; color: var(--text-2); line-height: 1.35; padding-right: 8px; min-width: 150px; }
.ss-mcell { display: flex; align-items: center; justify-content: center; gap: 3px; height: 42px; border-radius: 9px; font-size: .76rem; font-weight: 600; border: 1px solid transparent; }
.ss-m-none { background: var(--surface-2); color: var(--text-3); border: 1px dashed var(--border-strong); font-weight: 500; }
.ss-m-l0 { background: var(--l0); color: var(--l0-fg); }
.ss-m-l1 { background: var(--l1); color: var(--l1-fg); }
.ss-m-l2 { background: var(--l2); color: var(--l2-fg); }
.ss-m-l3 { background: var(--l3); color: var(--l3-fg); }
.ss-m-l4 { background: var(--l4); color: var(--l4-fg); }
.ss-m-hatch { background: repeating-linear-gradient(135deg, var(--l0) 0 5px, #f4f5f7 5px 10px); color: #48505a; }
.ss-m-contra { box-shadow: inset 0 0 0 2px var(--danger); }
.ss-marker-red { color: var(--danger); font-weight: 700; font-size: .7rem; }
.ss-legend { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: .74rem; color: var(--text-2); margin: .1rem 0 .7rem 0; }
.ss-legend i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 4px; vertical-align: -1px; }

/* saturation bars */
.ss-sat { display: flex; align-items: flex-end; gap: 5px; height: 58px; margin-top: 4px; }
.ss-sat-col { display: flex; flex-direction: column; align-items: center; gap: 3px; width: 44px; }
.ss-sat-bar { width: 18px; border-radius: 4px 4px 2px 2px; background: var(--accent); min-height: 3px; }
.ss-sat-bar.ss-zero { background: var(--border-strong); }
.ss-sat-lbl { font-size: .62rem; color: var(--text-3); white-space: nowrap; }

/* quote cards */
.ss-quote { border-left: 3px solid var(--accent-line); padding: .45rem .75rem; margin: .45rem 0; background: var(--surface); border-radius: 0 var(--radius-sm) var(--radius-sm) 0; }
.ss-quote-contam { border-left-color: var(--danger); background: #fffaf8; }
.ss-quote-text { font-family: var(--font-display); font-size: 1.02rem; line-height: 1.42; color: var(--text); }
.ss-quote-meta { font-size: .74rem; color: var(--text-3); margin-top: .25rem; line-height: 1.45; }

/* transcript lines */
.ss-turn { display: grid; grid-template-columns: 42px 1fr; gap: 8px; padding: .32rem .5rem; border-radius: var(--radius-sm); font-size: .86rem; line-height: 1.5; }
.ss-turn-hi { background: #fff3c4; box-shadow: inset 0 0 0 1px #ecd27b; }
.ss-turn-contam { background: #fdf0ec; }
.ss-turn-id { font-family: var(--font-mono); font-size: .7rem; color: var(--text-3); padding-top: 2px; }
.ss-turn-role { font-weight: 600; }
.ss-turn-int .ss-turn-role { color: var(--info); }
.ss-turn-ee .ss-turn-role { color: var(--accent-2); }

/* ---------- Streamlit widget styling ---------- */
.stButton > button, .stDownloadButton > button, .stLinkButton > a {
  font-family: var(--font-sans) !important;
  border-radius: 9px !important;
  font-weight: 600 !important;
  font-size: .86rem !important;
  padding: .42rem .95rem !important;
  border: 1px solid var(--border-strong) !important;
  background: var(--surface) !important;
  color: var(--text) !important;
  transition: all .18s ease-out !important;
  min-height: 0 !important;
  box-shadow: var(--shadow-sm);
}
.stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {
  border-color: var(--accent) !important;
  color: var(--accent-2) !important;
  transform: translateY(-1px);
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: var(--accent) !important;
  border-color: var(--accent) !important;
  color: #fff !important;
  box-shadow: 0 2px 6px rgba(31,111,92,.28);
}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
  background: var(--accent-2) !important; color: #fff !important;
}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible {
  outline: 2px solid var(--accent) !important; outline-offset: 2px !important;
}
.stButton > button:disabled { opacity: .45 !important; }

/* nav pills */
.st-key-nav [data-testid="stPills"] button, div[class*="st-key-nav"] button {
  border-radius: 999px !important; font-size: .8rem !important; padding: .28rem .8rem !important;
  border: 1px solid var(--border) !important; background: var(--surface) !important; color: var(--text-2) !important;
  font-weight: 500 !important; box-shadow: none; min-height: 0 !important;
}
.st-key-nav [data-testid="stPills"] button[aria-checked="true"], div[class*="st-key-nav"] button[aria-checked="true"],
.st-key-nav [data-testid="stPills"] button[kind="pillsActive"], div[class*="st-key-nav"] button[kind="pillsActive"] {
  background: var(--text) !important; color: #fff !important; border-color: var(--text) !important;
}
.st-key-nav [data-testid="stPills"] button:hover { border-color: var(--accent) !important; color: var(--accent-2) !important; }

/* inputs */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
  background: var(--surface) !important; border-radius: 9px !important; border-color: var(--border-strong) !important;
  font-family: var(--font-sans) !important;
}
.stTextArea textarea { border-radius: 10px !important; font-size: .9rem !important; line-height: 1.5 !important; }
.stTextInput input { font-size: .9rem !important; }
[data-testid="stFileUploaderDropzone"] { background: var(--surface) !important; border-radius: var(--radius) !important; border: 1px dashed var(--border-strong) !important; }
[data-testid="stExpander"] { background: var(--surface); border: 1px solid var(--border) !important; border-radius: var(--radius) !important; box-shadow: var(--shadow-sm); }
[data-testid="stExpander"] summary { font-size: .9rem; font-weight: 600; }
[data-testid="stExpander"] summary:hover { color: var(--accent-2); }
.stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--border); }
.stTabs [data-baseweb="tab"] { font-size: .86rem; padding: 8px 12px; }
.stTabs [aria-selected="true"] { color: var(--accent-2) !important; font-weight: 600; }

/* matrix cell buttons */
div[class*="st-key-cell_"] button {
  width: 100%; min-height: 42px !important; border-radius: 9px !important; padding: 2px 4px !important;
  font-weight: 700 !important; font-size: .76rem !important; box-shadow: none !important; line-height: 1.15 !important;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
}
div[class*="st-key-cell_"] { margin-bottom: 0 !important; }
div[class*="st-key-cell_"] button p { font-size: .76rem !important; font-weight: 700 !important; margin: 0 !important; white-space: normal; }
div[class*="st-key-cell_sel"] button { box-shadow: 0 0 0 3px var(--text) !important; }
.ss-cellgap { height: 42px; }

/* progress steps */
.ss-progress-row { display: flex; align-items: center; gap: 10px; padding: .42rem .2rem; border-bottom: 1px dashed var(--border); font-size: .88rem; }
.ss-progress-row:last-child { border-bottom: none; }
.ss-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--border-strong); flex: none; }
.ss-dot-done { background: var(--accent); }
.ss-dot-live { background: var(--warn); box-shadow: 0 0 0 3px var(--warn-soft); }

/* footer */
.ss-footer { margin-top: 2.4rem; padding-top: .9rem; border-top: 1px solid var(--border); display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; font-size: .76rem; color: var(--text-3); }

/* animations */
@keyframes ssFadeUp { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
.ss-anim { animation: ssFadeUp .32s ease-out both; }
.ss-card, .ss-stat, .ss-qrow, .ss-banner { animation: ssFadeUp .28s ease-out both; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}

@media (max-width: 720px) {
  h1 { font-size: 2.05rem !important; }
  .ss-brand-tag { display: none; }
  .ss-matrix .hcell { min-width: 96px; font-size: .7rem; }
  .ss-topbar { flex-wrap: wrap; }
}
</style>
"""
