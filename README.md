# SignalSift

**Your customers said yes. Did you ask them to?**

SignalSift holds founders to the rules they set before they saw the data. It discounts the yeses their own questions caused, checks every quote against the transcript (90% fuzzy match), and warns them when a conclusion rests on one friendly person. Then it helps them get a real commitment instead of another compliment.

It is the decision step after the interviews: you bring 10 to 30 discovery-call transcripts and your hypotheses, and you leave with a decision you made yourself, its evidence trail, and drafted commitment asks you release by hand.

![Architecture](docs/architecture.png)

## The problem

Founders run discovery calls, then decide go or no-go from messy notes. Their own questions ("Would you use something that does X?") create polite yeses, and general chatbots summarise compliments as signal and sometimes invent quotes. Founders say it themselves:

- "I was asking 'would you use this?' and collecting yeses like they meant something." ([r/startup](https://www.reddit.com/r/startup/comments/1un2ex8/))
- "i know founders who had 500 people say yeah id use that and then zero people paid." ([r/ideavalidation](https://www.reddit.com/r/ideavalidation/comments/1ofrbey/))
- ChatGPT "would often mis-attribute quotes ... or even just make up a quote" ([r/UXResearch](https://www.reddit.com/r/UXResearch/comments/1f9r7f2/))

## Who it is for

- **Primary:** a pre-seed B2B founder after 10 to 30 calls. Demo persona: Amina, building UpdateKit, a tool that drafts investor updates.
- **Secondary:** student founders in structured programs such as NSF I-Corps, where teams run about 100 interviews in seven weeks and face go/no-go reviews ([NSF](https://www.nsf.gov/funding/initiatives/i-corps/national-teams-applicants)).

## Try the demo with no key

Open the app and press **Try with demo data, no key needed**. The demo replays a finished live run of 8 interviews reconstructed from public founder posts (sources on every transcript). It makes 0 API calls. Everything you do in it (rules, un-flags, decisions, asks, outcomes) is live and computed in plain Python.

## Quickstart (3 commands)

```bash
git clone https://github.com/Syedsaadhhh/SignalSift-FoundersCompanion.git && cd SignalSift-FoundersCompanion
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Optional live runs on your own transcripts: paste a free Gemini or Groq key under "Advanced" on the start screen. It stays in this app's server-side session memory and is never written to disk or logs. With no key entered there, the visitor path uses offline rules even if the server has environment keys. Deploy steps: [docs/DEPLOY.md](docs/DEPLOY.md).

## The 8 steps

1. **Start.** One button for the demo, one for your own interviews.
2. **Your rules (Kill Criteria Lock).** One sentence per hypothesis: "If fewer than 3 of 10 people show Past behaviour or higher by a date, I will Drop." Locked with a sha256 hash. Editing later is allowed and shows up as "Rule changed after seeing data".
3. **Interviews.** Transcripts are parsed and scrubbed locally. Tag where each person came from (friend, warm intro, cold outreach, community, referral). Trust panel for the run.
4. **What your questions did.** Each flagged question ("Suggested the answer", "Asked about the future", "Pitched your idea") with its reason, a better rewrite and the answers it affected. Un-flag re-scores at once, with no AI call.
5. **Evidence.** One card per hypothesis: counter-evidence first, people counted once per level (Compliment, Opinion, Past behaviour, Spent time or money, Committed), segment split, the Stress Test (including the strangers-only recount when it changes the result), and polite-no chips. Every quote includes an inline source transcript reveal.
6. **Decide.** Lock your prior and confidence first. Then: your own rule's result, stress warnings, counter-evidence, two questions back to you, three options with their evidence (Build for a segment, Re-test, Drop), and your one-line reason. Going against your rule or the evidence needs a written reason, which is logged.
7. **Next move.** For each person whose best answer was a compliment or opinion, a drafted commitment ask. You approve, edit or reject each one. Approved asks are logged first, then released by copy or `mailto:`. You record the outcome; an accepted price, pilot or LOI ask adds a Committed person, while an accepted follow-up records a call booked at Past behaviour. Export and re-import the Decision Ledger next round.
8. **Memo.** `.md`, `.pdf`, run log and ledger, with your active time in this session and the AI calls used.

## Eval numbers (from `python -m signalsift.eval`, no API calls)

Pasted from the real output in [eval/results.txt](eval/results.txt):

| Check | Result |
|---|---|
| Question labels, LLM (cached Groq gpt-oss-120b run), 40 gold items | 37/40 = 92.5%, Cohen's kappa 0.862 |
| Question labels, offline heuristics, same 40 items | 35/40 = 87.5%, kappa 0.77 |
| Answer ladder, offline heuristics, 50 gold items | 35/50 = 70.0%, kappa 0.616 (within one level 88.0%) |
| Answer ladder, LLM (cached demo run), 35 items matched to a cached unit | model only 21/35 = 60.0% (kappa 0.475); after deterministic calibration 29/35 = 82.9% (kappa 0.761) |
| Polite-no detector | 5/5 gold polite noes found; 4 false alarms, all "I'd probably ..." answers already at Compliment, so the cap changes no score |
| Price reality check | 1/1 range correct |
| Quote verifier, 10 injected fake quotes | 10/10 caught (100%); 10/10 real quotes kept |
| Prompt-injection test | Pass: line flagged, 0 injected units accepted, 0 Committed units |
| Kill-rule and stress-test checks | 7/7 |

Test suite: `python -m pytest -q` runs 36 tests, including a headless keyless walk of the whole app that fails if any API call is made. CI runs the secrets scan, the tests and the eval on every push.

How to read these honestly: the 40 question labels and 50 answer labels are small sets. Question gold labels were written by the team; the answer gold labels were written during the build with AI assistance and have not yet been reviewed by a second person. 38 answers come from the demo corpus, so the heuristic rules were tuned on similar text. Sources and licences: [eval/README.md](eval/README.md).

## Agent safety checklist

| Control | Where |
|---|---|
| Every model output validated against a strict schema (`extra="forbid"`), one repair retry, then skipped with a note | `signalsift/schemas.py`, `signalsift/router.py`, test T19 |
| Every quote must exist in the participant's turn (fuzzy >= 90%) or it is dropped and counted | `signalsift/verifier.py`, tests T2 |
| Transcript text is passed as delimited data; injection lines are flagged and can never become evidence | `signalsift/prompts.py`, `signalsift/preprocess.py`, test T10 |
| No Committed level without a verified quote or a founder-recorded outcome | `signalsift/scoring.py`, `signalsift/nextmove.py`, test T10 |
| Plan, then approve, then log, then release: two-phase Next Move; the log entry is written before release | `signalsift/nextmove.py`, test T8 |
| Approval gate before any external message; the app never sends messages (copy or `mailto:` only) | `signalsift/nextmove.py` |
| The model never writes a verdict; scores, the lean rule, kill rules and override checks are plain Python | `signalsift/scoring.py`, `signalsift/rules.py`, `signalsift/checkpoint.py` |
| Free providers only, with visible fallback: Gemini free tier, Groq free tier, offline rules; 429 handling | `signalsift/router.py`, test T11 |
| Run log with calls, tokens, retries, schema repairs, fallbacks; no keys, prompts or transcript text | Trust panel, run log export |
| No secrets in tree or history, checked before every push and in CI | `scripts/secrets_scan.py`, test T13 |

## Prior art and credits

- *The Mom Test* by Rob Fitzpatrick: the idea that compliments and hypotheticals are not evidence.
- momtest-lint (MIT) and the free Mom Test agent skills: question linting for interviews. SignalSift does not include their code; the question audit is our own prompt and rules, and we credit them as the prior work on the same idea.
- HF dataset `narekvardanyan/customer-interview-questions` (CC-BY-4.0): 20 of the 40 gold questions.
- Murphy et al. 2005, hypothetical bias meta-analysis, for the price check.
- Existing tools cover other jobs: AI interviewers (Listen Labs), research repositories (Dovetail), meeting notes (Granola), pitch checks (VentureLens). SignalSift is the decision step after the interviews.

## Limits

- English only. Indirect politeness varies by culture; second-language speakers may be over-flagged as polite noes.
- Small samples: the Trust panel warns when a segment has fewer than 5 people. This is a thinking aid, not statistics.
- The demo corpus is reconstructed from public posts with team-written questions, not real interviews.
- The price range is a caution from studies mostly outside software, not a forecast.
- More in [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md), [HUMAN_JUDGMENT.md](HUMAN_JUDGMENT.md), [AI_DISCLOSURE.md](AI_DISCLOSURE.md) and [TIME_SAVED_REPORT.md](TIME_SAVED_REPORT.md).

## Licence

MIT, see [LICENSE](LICENSE).
