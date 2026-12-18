# 03 — Problem Selection

## Five candidate framings

| # | Candidate | Source pains |
|---|---|---|
| K1 | **Post-call evidence audit**: a founder with 6–20 discovery-call notes/transcripts decides, hypothesis by hypothesis, whether the evidence holds, after the agent strips out answers their own leading questions caused | P-A, P-B, P-C, P-D, P-E, P-G |
| K2 | Lead-list cleaner: founder exports 500 leads and wants the stale/wrong ones flagged before an outbound send | P-H |
| K3 | Weekly competitor-change digest: founder gets a reviewed summary of pricing/feature changes for 3 competitors | P-I |
| K4 | Investor-update drafter: founder turns metrics + notes into a monthly update, reviews before sending | P-J |
| K5 | Pre-call question builder: founder gets a Mom-Test-style interview guide before calls | P-B |

## Kill list

| Killed | Evidence-based reason |
|---|---|
| **K2 Lead-list cleaner** | Fails **free-AI rule** in practice: every working fix in the evidence relies on paid verification/enrichment (MillionVerifier, Findymail, ZoomInfo "$10k+/year", R39, R41). An LLM cannot verify that an email is live. The human checkpoint is shallow (keep/drop a row). Crowded (Clay, Apollo, G8). |
| **K3 Competitor digest** | Pain is real (3–6 h/week, R44, R45), but its **value is contested inside the evidence** ("unproductive 99% of the time", R43). Time saved only shows over weeks, which a 3-min demo can't measure. Many existing tools (Google Alerts, Feedly, n8n flows in R44, nbot). Weak decision at checkpoint. |
| **K4 Investor-update drafter** | Evidence is **contradictory on severity**: 3 h (R46) vs ~30 min / "no more than an hour" (R48). Generic "AI writer", banned by the brief's genericness rule. Serves post-raise founders; most HETIC judges' "founder" persona is earlier. |
| **K5 Pre-call question builder** | **Already covered**: momtestify ($7.99/mo, C7), MomTestAI (C8), and ChatGPT do it "70% of the time" well (R4). Small time saving (one guide per round). It also can't fix the bias already baked into calls the founder has done. Kept as a **sub-output** of K1 (next-round questions), not a product. |

## Survivor check for K1

| Condition | Holds? | Evidence |
|---|---|---|
| One workflow moment | ✅ The evening after the last call of a round, notes in hand, decision pending | R5, R19 |
| ≥3 distinct sub-issues | ✅ Four (below) | — |
| Demo end-to-end ≤3 min on free models | ✅ ~10–14 LLM calls for 8 interviews; deterministic verifier | 00 (Groq 100 RPD) |
| Time saved measurable | ✅ Baseline: manual tagging timed on the same corpus vs tool run + review | R20, R22 |
| Meaningful human checkpoint | ✅ Founder chooses Supported / Refuted / Inconclusive per hypothesis, with counter-evidence and a forced prior | P1, P16 |
| Not 80% covered by existing tools | ✅ Repositories (C1–C6) summarise/tag but don't audit interviewer bias or grade commitment; G11/G12 come closest but need paid Claude, are researcher/JTBD-specific, and have no decision step; momtest.io unverifiable | 1D, G11, G12 |
| Someone voices exactly this | ✅ “I've talked to about 30 potential customers … I have no idea what I learned.” (R5) + “point out the errors, the leading questions, the bad summaries” (R32) | R5, R32 |

## Chosen problem statement
> **A pre-seed founder who has just finished a round of 6–20 customer discovery calls has to decide, for each problem hypothesis, whether to build, pivot, or keep testing. Today they spend 2–3 hours per call re-reading and tagging notes (R20). Even then they count polite, hypothetical "yes" answers, many of them prompted by their own leading questions, as validation, and often build things nobody buys (R1, R2, R3). Outcome: in under 15 minutes of review, the founder records a verdict per hypothesis that rests only on verified quotes, with contaminated answers discounted and counter-evidence shown.**

## Requirements map

### Functional requirements (testable)
- **FR1** Accept 3–20 interviews as `.txt`/`.md`/`.docx`/`.vtt`/pasted text, plus 1–5 founder hypotheses in plain English.
- **FR2** Separate interviewer turns from interviewee turns (speaker labels or heuristics). Ask the user to confirm when unsure.
- **FR3** Classify every interviewer question as `OK` / `LEADING` / `HYPOTHETICAL` / `PITCH` / `MULTI-PART`, with a one-line reason and a suggested rewrite.
- **FR4** Extract interviewee evidence units, each graded on the **commitment ladder**: L0 compliment/hypothetical · L1 stated opinion/pain · L2 specific past behaviour · L3 workaround or money/time already spent · L4 forward commitment (intro, pilot, pre-order, LOI).
- **FR5** Every evidence unit carries a **verbatim quote that the verifier finds in the source** (fuzzy match ≥ 0.9). Units that fail are dropped and counted.
- **FR6** Mark any unit that answers a flagged question as **contaminated** and down-weight it.
- **FR7** Map units to hypotheses as `supports` / `contradicts` / `unrelated`, and show per-hypothesis: counts by ladder level, by segment, contaminated share, strongest support, strongest counter-evidence.
- **FR8** Show a saturation indicator: new codes per successive interview, per segment.
- **FR9** **Checkpoint:** before showing the agent's lean, ask the founder for their own prior verdict per hypothesis. Then show the evidence. The founder records the final verdict and a one-line reason. Overrides are logged.
- **FR10** Output a decision memo (Markdown/PDF): verdicts, the evidence trail, the founder's reasoning, interview-quality score, and a next-round plan (who to talk to and 5 rewritten questions).
- **FR11** "No evidence" is a valid answer: if a hypothesis has no L2+ units, the agent says so instead of inventing support.

### Non-functional
- **NF1 Free-only:** Gemini Flash free tier (primary) → Groq free tier (fallback) → local Ollama open-weight model (offline). No paid calls; the AI Disclosure lists calls per run.
- **NF2 Budget:** ≤ 1 LLM call per interview + ≤ 3 cross-interview calls; 8 interviews ≈ 11 calls.
- **NF3 Latency:** ≤ 90 s for 8 × 15-min interviews on free tier.
- **NF4 Reliability:** JSON schema validation + 1 repair retry. Deterministic quote verifier. Regex/heuristic question audit as a no-LLM degraded mode.
- **NF5 Privacy:** local PII scrub (emails, phones, names → `[P1]`) before any API call. Warning that free-tier data may be used for training. Offline mode for sensitive interviews.
- **NF6 Reproducibility:** temperature 0, prompts versioned in repo, run log saved as JSON.

### Sub-issue decomposition

| Sub-issue | Description | Input | Agent behaviour | Success criterion | Why it matters |
|---|---|---|---|---|---|
| **A. Question audit** | Find interviewer questions that bias the answers | Interviewer turns | Classify each question; give reason + rewrite; compute an interview-quality score | ≥ 80% agreement with a hand-labelled set of 40 questions (incl. HF `bias_note` set) | P-B: R3, R4, R12, R32; P2, P3 |
| **B. Evidence grading** | Separate compliments from behaviour and commitments | Interviewee turns + audit result | Extract units, assign ladder level, attach quote, flag contamination | 100% of displayed quotes verified in source; ladder labels ≥ 75% agreement with a human on a sample | P-A: R1, R2, R17, R24; P4, P5; P-D: R30, P13 |
| **C. Cross-interview synthesis** | Turn units into per-hypothesis evidence, by segment, with saturation | Graded units, hypotheses, segment tags | Map units → hypotheses, count **people not quotes** (G13 idea), surface counter-evidence first, show saturation curve | Every hypothesis shows ≥ 1 counter-evidence slot (or "none found"); counts trace to quotes | P-C: R19, R20; P-E: R24, R25; P6, P7, P14 |
| **D. Decision + next round** | Founder decides; agent plans next calls | Synthesis + founder input | Forced prior → evidence → verdict + reason; memo; next-round questions/targets for weak hypotheses | Memo produced; overrides logged; ≥ 5 rewritten questions linked to gaps | P-E, P-G: P1, P15, P16 |

## Existing solutions and why they're insufficient
- **Research repositories** ([Dovetail](https://dovetail.com/pricing/), [Looppanel](https://www.looppanel.com/pricing), [Marvin](https://heymarvin.com/pricing), [Condens](https://condens.io/)): tag and summarise; priced for teams ($49–$400+/mo, C1–C6); no interviewer-bias audit or commitment grading; users report inaccurate AI analysis (C3 G2) and opacity (R33).
- **General LLMs**: fabricate quotes (R30, R31), are sycophantic (P15), and do whatever the founder asks.
- **Question generators** ([momtestify](https://momtestify.com/), MomTestAI): before the calls only.
- **Open-source prior art**: [jtbd-interviewer](https://github.com/katokuneva-tech/jtbd-interviewer) (Russian, JTBD-only, paid Claude, no decision step); [agentic-remix-discovery](https://github.com/edenciso/agentic-remix-discovery) (needs pre-coded corpus, paid Claude, synthetic demo).

## The gap
> **No free tool takes a founder's raw discovery-call notes, discounts the answers the founder's own questions caused, grades the rest by commitment with quotes it can prove exist, and makes the founder commit to a verdict per hypothesis.**

## Why now
- Free-tier Flash-class models and open-weight models (via Ollama) are good enough at **deductive coding with a fixed codebook**, the mode where LLMs agree best with human coders (P9, P12).
- Fabrication, their main failure, can be neutralised **without an LLM** by deterministic quote matching (P13 → FR5).
- Founders are already pasting transcripts into ChatGPT (R5, R31). The behaviour exists; it needs guardrails.
