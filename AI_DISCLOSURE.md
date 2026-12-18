# AI Disclosure

## 1. AI used at runtime (free plans only)

No paid model, credit or subscription is used at runtime. With no key, the app runs the cached demo replay (0 calls) or the offline rule-based mode (0 calls).

| Model | Provider | Role in SignalSift | Plan | Calls per run | Tokens per run |
|---|---|---|---|---|---|
| `openai/gpt-oss-120b` | Groq | Question audit + evidence extraction (1 call per interview), mapping evidence to hypotheses (1 call), devil's advocate counter-case (1 call), next-round questions (1 call) | Groq free tier | Demo run: 11 (8 extract, 1 map, 1 devil's advocate, 1 next round) | Demo run: 20,394 in + 16,597 out = 36,991. Extract 15,760 + 13,261; map 2,691 + 2,668; devil's advocate 1,492 + 365; next round 451 + 303 |
| `openai/gpt-oss-20b` | Groq | Fallback if the 120b model is unavailable | Groq free tier | 0 in the demo run | 0 in the demo run |
| `gemini-3.5-flash-lite` (then `gemini-3.1-flash-lite`, `gemini-3.5-flash`) | Google Gemini API | Same roles, used when Groq is rate-limited or when the user picks Gemini first | Gemini free tier | 0 in the demo run | 0 in the demo run |
| Offline rules | none (plain Python) | Question audit, sentence grading, mapping, counter-case when no model is available | free, local | 0 | 0 |

Source of the demo numbers: the run log inside `demo_data/cached_run.json` (built 2026-12-17 19:50 UTC, auto mode, 2 retries, 0 fallbacks, 0 quotes rejected, about 196 s of model latency). A live run on N interviews makes N + 3 calls, about 4.6k tokens per interview at the demo's transcript length.

The eval's cached LLM question labels come from one earlier Groq `openai/gpt-oss-120b` call (1,781 in + 1,509 out tokens), stored in `demo_data/eval/agreement_results.json`. `python -m signalsift.eval` makes no calls.

**What the model does not do:** it never writes a verdict, a score, a kill-rule result or a stress-test result, and it never sends a message. Those are plain Python or the founder.

**Data note:** free tiers may use submitted text to improve their models. Personal details are scrubbed locally before any call; use offline mode for sensitive calls. See RESPONSIBLE_AI.md.

## 2. AI used to build SignalSift

AI used to build SignalSift. Claude Opus 5 was the main assistant for research, product design, specs, planning and writing. DeepSeek V4.1 Flash was used for UX and code review. Code was written with an AI coding agent and reviewed, tested and run by the team. The answer-level gold labels in eval/answers.jsonl were drafted with AI help and spot-checked by the team; the question-label set and the quote-verifier tests do not depend on them. The demo interviews are reconstructions from public posts, written with AI help, with the source link on every transcript.
