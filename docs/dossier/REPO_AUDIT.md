# REPO_AUDIT — SignalSift (Fri 18 Dec 2026, 04:20 PKT / 23:20 UTC Thu)

**Method:** read the dossier (00, 03, 04), all of `signalsift/`, `streamlit_app.py` (1,529 lines), tests and demo data. Ran `pytest` (15/15 green) and a headless keyless `AppTest` walk over all 7 screens in replay mode (0 exceptions). Dossier lives in `SignalSift_Kiro_Dossier/`, not `docs/dossier/`.

## What exists vs R1–R14
| Req | Status | Evidence / gap |
|---|---|---|
| R1 Keyless demo | **Partial** | Replay loads `cached_run.json`, 0 calls, all screens render. Button says "Load demo replay", not "Try with demo data". No Next Move step |
| R2 Ingest | **Done** | txt/md/vtt/docx + paste; speaker-confirm prompt. Empty text → 0 turns + confirm prompt (no crash in parser; UI path unverified) |
| R3 Question audit | **Partial** | Label + reason + rewrite + un-flag. Labels are codes (LEADING…). No "answers this question affected" list |
| R4 Evidence grading | **Done, jargon** | Verifier fuzzy ≥ 90, dropped quotes counted. UI shows L0–L4 |
| R5 Discounting | **Mismatch** | Un-flag → live rescore works (test). Code gives contaminated units weight 0 at **all** levels; R5 says L2+ × 0.5 |
| R6 Hypothesis cards | **Partial** | Matrix is primary; "No behavioural evidence" exists; no per-level people counts card, no counter-first card on the board |
| R7 Checkpoint | **Partial** | Forced prior, verdict + reason, override reason, all logged. Missing 2 Socratic questions and 3 options |
| R8 Next Move | **Missing** | — |
| R9 Ledger | **Missing** | Only `demo_data/corrections.json` (append-only, shared across all visitors on a deployed server) |
| R10 Trust panel | **Partial** | Run screen shows calls, tokens, retries, fallbacks, dropped. No "Don't trust this run if…" rules |
| R11 Timer | **Missing** | — |
| R12 Memo | **Done** | `.md`, `.pdf` (fpdf2) and `run_log.json` downloads. No review time in memo |
| R13 Failure handling | **Mostly** | 429 Gemini→Groq→heuristics tested; 1 schema-repair retry; degraded banner. 1-line/empty transcript UI path not tested |
| R14 Security | **Partial** | Transcript passed as delimited data; injection lines blocked from evidence (test). Pydantic schemas lack `extra="forbid"` |

Existing tests map to the brief's IDs: T2←T3, T3←T4, T4←T5, T5←T7, T6←T9, T7←T8, T10←T10, T11←T11. **Missing:** T1 (AppTest keyless), T8, T9, T12, T13.

## Broken or blocking
1. **No `requirements.txt`, README or LICENSE** → Streamlit Cloud deploy fails.
2. **Not a git repo**, no remote, no CI. T13 can't run until `git init`.
3. **Demo facts differ from the video script.** The cached run used **Groq only** (11 calls, 20,394 + 16,597 tokens, 2 retries) and **0 quotes rejected**. "Gemini free tier · 2 quotes rejected" would be false.
4. Clutter: 17 `scripts/_dbg*.py`, `_patch_router.py`, `_hf*.py`, logs in `demo_data/`.
5. `PROGRESS.md` and `HACKATHON_BRIEF.md` are empty templates. Team size (rule T1: 2–4 students) is unresolved.

## Secrets
- **Yes, found: `scripts/_env.py` line 4 hardcodes a live Groq key (`gsk_…`, 56 chars).** It was also echoed into this session's tool log when I read the file. **Rotate the Groq key.**
- `.env` holds live `GEMINI_API_KEY` and `GROQ_API_KEY`. It is gitignored, but it's loaded by `load_dotenv`, so never deploy the folder as a zip.
- Git history: **none** (no repo), so nothing has been committed yet. Other files, logs and cached JSON scanned clean for `gsk_`, `AIza`, `AQ.`, `sk-`, `hf_`.

## Path chosen: **Path 1** (Reshape + Next Move + Ledger + Eval + Trust panel + Timer)
M1 is about 1 h, well under the 3 h switch trigger, because the memo and downloads already work. The eval has a head start: `demo_data/eval/` already holds 40 gold-labelled questions with LLM and heuristic agreement. Answer ladder labels (≥ 40) still need building.

## Decisions I need from you before "go"
1. **Groq key:** you rotate it. I strip the key from `scripts/_env.py` and gitignore `scripts/_*.py` and `demo_data/*.log` (files kept on disk, not deleted).
2. **R5 weight:** adopt × 0.5 for contaminated L2+ in the evidence score only (lean rule unchanged), or keep weight 0 everywhere? I recommend × 0.5, to match the spec.
3. **Demo cache:** keep the Groq-built cache and make the video say the real numbers (recommended), or rebuild it with Gemini first (about 3 min, uses free quota)?
4. **Repo:** I `git init` locally. Do you want me to create the public GitHub repo with `gh` (it's installed), or will you?
5. I copy the dossier into `docs/dossier/` so paths match the brief. OK?
