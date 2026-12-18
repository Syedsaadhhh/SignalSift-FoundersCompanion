# 07 — Judge Scorecard and Final Audit

## Rubric scores (harsh, for the plan as specified, before build)

| Criterion | Weight | Our evidence | Score /10 | Weakness | Fix before submit |
|---|---|---|---|---|---|
| Business value & time saved | 25% | 48 Reddit threads; P-A scored 125/125; documented losses ($12k R9, ~$50k R7); time baseline 30 min–3 h per interview (R20, R22) | 7 | Time saving is still an estimate; the persona is a student founder, which judges may see as "toy" | Measure the manual baseline with a stopwatch (06 §4). If at all possible, run Plan A real calls. Quote 1–2 real founders who tried it |
| Human judgment by design | 20% | Forced prior, counter-evidence first, override challenge, correction loop (P16, P17, P18) | 9 | Could feel heavy-handed (P16: users like forcing functions less) | Keep the checkpoint to ≤ 3 clicks + 1 sentence per hypothesis; show it in the video as the hero moment |
| Agent design & reliability | 20% | Deterministic verifier, schema repair, provider fallback, heuristic mode, 11 acceptance tests incl. injection | 7 | Unbuilt; ladder-label accuracy unknown; speaker split on messy notes is fragile | Ship T1–T11 as an automated test script; publish the measured agreement numbers in the README |
| Frugality & accessibility | 15% | ~11 calls/run, free tiers, offline mode, MIT repo, HF Space | 8 | Groq's free limits were cut this week; a judge-test spike could exhaust the demo key | Gemini primary + BYOK field + "Load cached demo run" button that replays a saved run log with zero API calls |
| User experience | 10% | 7 screens, demo corpus button | 6 | Streamlit looks generic; the evidence matrix may confuse | One-screen "How to read this" legend; default to demo corpus; test with one non-team founder |
| Documentation & responsible AI | 10% | 04 Responsible AI section, AI disclosure via run log, "what we do NOT claim" | 8 | Must actually be written into Devpost sections | Paste 04 §Responsible AI and 06 §4 directly into Devpost; add the architecture diagram PNG from the Mermaid |

**Weighted:** 0.25×7 + 0.20×9 + 0.20×7 + 0.15×8 + 0.10×6 + 0.10×8 = **7.55 / 10**

## Top 5 risks

| # | Risk | Likelihood | Mitigation |
|---|---|---|---|
| 1 | **Eligibility: solo entry** (rules require 2–4 students) | High if solo | Recruit an eligible teammate today; their job is Plan A calls + manual baseline timing (helps the score too) |
| 2 | **Scope overrun**: 30 h is tight for one builder | High | Build the deterministic core first (verifier, scorer, heuristics); every LLM step has a fallback; cut list in 05 §8 is final |
| 3 | **Free-tier exhaustion** during the judging period (19 Dec–8 Jan) | Medium | Cached demo replay, BYOK, Gemini primary, Groq secondary; README explains how to get a free key in 2 min |
| 4 | **"Synthetic data" criticism** if Plan B is used | Medium | Verbatim public text with URLs; label it clearly; add even 3 real calls if possible |
| 5 | **Judge thinks "Dovetail already does this"** | Medium | Line in the video: "Repositories summarise what customers said. SignalSift checks *how you asked* and *whether anyone committed*." Show the contaminated-yes moment |

## Quality gates (honest answers)

| # | Gate | Answer |
|---|---|---|
| 1 | Could a zero-research person have generated this idea? | "AI that summarises interviews": yes, which is why it's not the idea. The **contamination linking + commitment ladder + verified quotes + forced-prior checkpoint** combination comes from specific evidence (R30's fabricated quotes, R3/R32 leading questions, P4/P5 hypothetical bias, P16 cognitive forcing). **Pass, narrowly.** The judge will test this; lead with the contaminated-yes moment. |
| 2 | Every pain claim ≥ 3 independent links? | Yes for P-A to P-J (02). P-F's price evidence partly relies on vendor/comparison pages. |
| 3 | Existing product check; what's unsolved? | Done (1D, 03). Unsolved: interviewer-bias discounting + commitment grading + verified quotes + decision record, for free. Caveat: momtest.io unverifiable (domain down). |
| 4 | Demo fully in 3 min? | Yes (06 script). Tight; rehearse. |
| 5 | ≥ 3 real sub-issues, each evidenced? | Yes, four (A–D), each mapped to ≥ 3 sources in 03. |
| 6 | Checkpoint is a real decision? | Yes: verdict per hypothesis with reasons, prior, counter-evidence and override challenge. |
| 7 | Free AI only? Rate limits? | Yes. Groq now ~100 RPD; Gemini primary; offline and cached-replay fallbacks. |
| 8 | Time saving measured or honestly estimated? | Currently estimated (06 §4). **Must be measured before submission.** |
| 9 | Uncertainties marked? | Yes: ladder weights flagged as design choice; Reddit numbers flagged as anecdotal; scores in ledger are archive snapshots; HN not mined. |
| 10 | Would a Visa/Yelp/AWS/YC agent builder find this believable? | Likely, if the build shows the deterministic verifier and the fallback chain working live, and the README has real agreement numbers. They will discount it if the demo looks like a prompt wrapper. |

## Immediate next steps (in order)
1. Confirm team eligibility (≥ 2 students).
2. Start the deterministic core (pre-processor, schemas, verifier, heuristics, scorer) with tests T3–T7.
3. In parallel, a teammate books 4–6 short founder calls (Plan A) or assembles the Plan B corpus.
4. Extraction prompt + router; then screens; then the checkpoint.
5. Measure: T1 agreement, manual baseline time, tool time. Put the numbers in the README and Devpost.
