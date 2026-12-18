# SignalSift build progress

## Current state vs the master prompt (written 18 Dec 2026, 18:05 UTC / 23:05 PKT)
- Done before this session: 7-screen app, keyless cached replay (Groq, 11 calls, 20,394 in + 16,597 out tokens, 0 quotes rejected), un-flag with live re-scoring, forced prior, override reason, Gemini to Groq to heuristics fallback, .md/.pdf/.json memo downloads, 15 tests.
- Headless keyless AppTest walk over all 7 screens: 0 exceptions (run 04:18 PKT).
- Secrets: a live Groq key was hardcoded in `scripts/_env.py`. Redacted in the file at 17:55 UTC; `scripts/_*.py`, `.env`, `demo_data/*.log` are gitignored; there was no git history before this session. The owner should still rotate that key, since it was printed in a tool log.
- Missing at session start: kill criteria lock, stress test, hypothesis cards, "what your questions did", Socratic questions and 3 options, Next Move, ledger, Trust panel rules, timer, price check, polite-no detector, eval harness, CI, docs, R5 weighting, strict schemas.
- Not in the repo on purpose: the judge and event research dossier (`docs/dossier/00..05`, `SignalSift_Kiro_Dossier/`). It profiles named judges, so it stays local.

## Log
### P0 foundation and hygiene (18:10 UTC)
- Passed: existing 15 tests, plus T18 (prompted Past behaviour weighs 0.5), T19 (extra field rejected, repaired once; or skipped with a note). pytest 18 passed.
- Changed: `requirements.txt` (pinned), `LICENSE` (MIT), `.env.example`, `.gitignore`; `extra="forbid"` on all 10 schemas; router records schema repairs; R5 weights in the scorer (lean rule unchanged); plain-language wording in scorer and contamination reasons; `signalsift/labels.py`, `signalsift/checks.py`; `scripts/secrets_scan.py` (T13).
- Next: P1 decision core and the UI rewrite (plain labels land with the new screens).
