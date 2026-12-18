# SignalSift final build report

Written 18 Dec 2026, about 18:45 UTC (23:45 PKT). Repo: https://github.com/Syedsaadhhh/SignalSift-FoundersCompanion, branch `main`. Nothing was deployed and no Devpost action was taken.

## Status at a glance

- Tests: `python -m pytest -q`: **36 passed** (includes a headless keyless walk of the whole app that fails on any API call).
- Eval: `python -m signalsift.eval`: numbers below, exit 0.
- CI (GitHub Actions, no keys): secrets scan, tests, eval on every push. The P5 run was green; check the latest run on the Actions tab.
- Secrets scan (tree and full git history) ran before every push: 0 findings each time.

## Features and the demo beats (screens in `docs/screens/`, taken with `?video=1`)

| # | Beat (master prompt section 8) | Status | Screen | How it is checked |
|---|---|---|---|---|
| 1 | Grey-out on H2: "7 of 7 yeses came right after a question that suggested the answer or asked about the future" | Works | `03_greyout.png` | `test_demo_beats_grey_out_stress_polite_no` |
| 2 | Her own rule: "Result: 0. Your own rule says: Drop." (rule set Mon 14 Dec, 10:14 UTC) | Works | `05_rule_banner.png` | `decide_h2` in tests/test_app.py, T14 |
| 3 | One friendly person / strangers-only flip | **Partly.** Strangers-only flips H1 from Supported to Inconclusive. The one-person check does not fire on H1: 5 people show spent time or money, so no single person carries it. With strangers only, H3 rests on Sam alone, which the app and Trust panel say | `04_strangers_flip.png` | T15 |
| 4 | Price reality check on a hypothetical price | **Not in the demo data.** No demo answer states a hypothetical number ("a small monthly fee" only). The check works (T16, eval 1/1) and shows the $200 accountant spend unchanged on I8. To show it on camera, a priced line must be added to the corpus and the cache rebuilt, which changes the headline numbers: your call | n/a | T16 |
| 5 | Polite no caught | Works on the real phrase "I'd probably ..." (4 answers). "Let me know when it's ready" is not in the corpus; it is covered in tests and the eval | Evidence card H2 | T17 |
| 6 | Prior Supported 80% to "Re-test, agency / studio" with reason, logged against her own rule | Works | `06_questions_options.png`, `07_override.png` | `decide_h2` |
| 7 | Next Move: approve 1, edit 1, reject 1, mark Accepted, H2 gains 1 Committed person | Works. H2 has 6 planned asks (one per person who only said a polite yes); the video acts on three | `08_next_move_plan.png`, `09_accepted_committed.png` | T8, T9 |
| 8 | Memo with review time and "11 AI calls when the run was built (Groq free tier), 0 in this session" | Works | `10_memo.png` | T1 |

Other items from the build order: Start screen with two buttons and a three-line "How it works" (`01_start.png`); "Your rules" step with lock, skip, hash and "Rule changed after seeing data" (`02_rules.png`); plain-language labels everywhere in the UI; hypothesis cards with counter-evidence first, people per level, segment split and the matrix in an expander; click-to-source on every quote; Trust panel with the "Don't trust this run if" rules; review timer; per-session Decision Ledger export, import and "What changed since last round"; Reset demo; `?video=1`.

## Final test and eval numbers

| Check | Result |
|---|---|
| Question labels, LLM (cached Groq gpt-oss-120b run), 40 gold | 37/40 = 92.5%, kappa 0.862 |
| Question labels, offline heuristics, 40 gold | 35/40 = 87.5%, kappa 0.77 |
| Answer ladder, offline heuristics, 50 gold | 35/50 = 70.0%, kappa 0.616; within one level 88.0% |
| Answer ladder, LLM (cached demo run), 35 matched | model only 60.0% (kappa 0.475); after deterministic calibration 82.9% (kappa 0.761) |
| Polite-no detector | 5/5 found; 4 false alarms, all already at Compliment |
| Price check | 1/1 |
| Verifier on 10 fake quotes | 10/10 caught; 10/10 real kept |
| Injection test | Pass |
| Kill-rule and stress checks | 7/7 |

Acceptance tests T1 to T20: all automated and passing, except that T20 checks that the dev expanders are hidden and the beats render via the other app tests, not every beat in video mode.

## Run-log numbers for AI_DISCLOSURE

From `demo_data/cached_run.json`: Groq `openai/gpt-oss-120b`, free tier, 11 calls (8 extract, 1 map, 1 devil's advocate, 1 next round), 20,394 prompt + 16,597 completion tokens, 2 retries, 0 fallbacks, 0 quotes rejected, about 196 s of model latency. Gemini: 0 calls in the demo run. Section 2 of AI_DISCLOSURE.md ("AI used to build") is left for you.

## Known limitations

- Beats 3 (one-person version) and 4 cannot be shown honestly with the current cached run; see the table.
- Answer gold labels (50) were written during the build with AI assistance and are not second-reviewed. Please have a teammate review `eval/answers.jsonl` before quoting the numbers.
- The review timer counts active time with idle gaps over 5 minutes dropped. The 6-minute figure in `10_memo.png` came from the scripted browser run, not from a human, so it is not a time-saved measurement.
- TIME_SAVED_REPORT.md has empty tables for the stopwatch baseline and the human timer run.
- The demo has 4 hypotheses (H1 to H4), not 3, because the cached run was built with 4.
- Transcript quotes keep their original dashes, because the verifier needs verbatim text. All other UI and doc text is dash-free.
- Ollama is documented as an option and not wired into the router.
- The legacy `signalsift/memo.py` is still used only for PDF rendering; `signalsift/corrections.py` is kept for its old test, and the app no longer writes the shared `demo_data/corrections.json`.
- Rotate the Groq key that was once hardcoded in `scripts/_env.py`: it was redacted, never committed, but it appeared in a tool log.

## Exact deploy steps

See [docs/DEPLOY.md](DEPLOY.md). In short: Streamlit Community Cloud, repo `Syedsaadhhh/SignalSift-FoundersCompanion`, branch `main`, file `streamlit_app.py`, Python 3.13, no secrets. Check it logged out, then record with `?video=1` and use Reset demo between takes.
