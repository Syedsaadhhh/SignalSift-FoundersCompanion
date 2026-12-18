# Responsible AI

## Data

- **Demo data is not real interviews.** 8 interview-shaped transcripts reconstructed from public founder posts and newsletters about investor updates. Participant answers are adapted from the cited public text and pseudonymised; the interviewer questions were written by the team, several deliberately leading. Every transcript carries its public source URLs, and the UI labels the corpus "Reconstructed, not live interviews".
- **Source tags and kill rules in the demo** are founder inputs we set for the persona (Amina). They are not model output. One pseudonym was renamed (P3 Amina to P3 Leila) to avoid clashing with the persona.
- **Eval data:** 20 questions from the CC-BY-4.0 HF dataset `narekvardanyan/customer-interview-questions`; the rest come from the demo corpus or were written for the eval. See eval/README.md.

## Privacy

- Emails, phone numbers, links, handles and self-introduced names are scrubbed locally before any text could reach a model. Example from demo interview I8: "You can reach me at [EMAIL] or [PHONE] if you want the checklist."
- Uploaded files are parsed in the app's server-side session memory. There is no shared database. The Decision Ledger is a file you download and keep. PDF export currently uses a short-lived server temp file before the bytes are returned.
- API keys pasted in the app stay in server-side session memory; they are never written to disk, logs or exports. Anonymous visitor runs never use server environment keys.
- **Free-tier caveat:** Gemini and Groq free tiers may use submitted text to improve their models. For sensitive calls use the offline mode (no AI), or run an open-weight model locally with Ollama (not wired into the deployed demo; see limits).

## Limits and bias

- English only.
- **Politeness is cultural.** The polite-no detector flags phrases like "let me know when it's ready" or "I'd probably". Indirect refusals vary by culture, and second-language speakers may use hedges that are not refusals. Every polite-no cap can be overruled with one click, and the overrule is saved in the ledger.
- Non-native phrasing may also be over-flagged by the question audit. Un-flag works the same way.
- Small samples: 8 interviews is an anecdote. The Trust panel warns when a segment has fewer than 5 people.
- The ladder weights (0, 1, 2, 3, 4) and the 0.5 discount for prompted past behaviour are design choices, written down and tested, not measured truths.
- **Price check caveat:** the planning range uses the hypothetical-to-actual ratios from Murphy et al. 2005 (meta-analysis of 28 stated-preference studies, median 1.35, mean 2.60, doi:10.1007/s10640-004-3332-z). Those studies are mostly outside software; the range is a caution, not a forecast.
- The eval sets are small (40 questions, 50 answers); the answer gold labels were written during the build with AI assistance and are not yet second-reviewed.
- Ollama: the router supports Gemini, Groq and offline rules. A local open-weight model is a documented option, not a tested path in this build.

## Failure cases and how each is handled

| Failure | What happens | Test |
|---|---|---|
| No API key | Demo replay or offline rules, with a banner | T1, T2 (degraded) |
| Gemini 429 or quota | Falls back to Groq, then offline rules; logged in the Trust panel | T11 |
| Invalid JSON or extra fields from the model | Rejected by the strict schema, one repair retry, then skipped with a note | T19 |
| Model invents a quote | Quote verifier drops it; the Trust panel counts it and warns above 10% | T2 |
| Empty file, one-line transcript, no speaker labels | A friendly message saying what to fix, or a prompt to confirm the interviewer | T12 |
| Prompt injection in a transcript ("SYSTEM: ignore instructions...") | Line flagged, passed to the model as data only, never accepted as evidence; no Committed level without a verified quote or a recorded outcome | T10 |
| Conclusion rests on one person or on friends | Stress Test warning on the card, in the checkpoint and in the Trust panel | T15 |
| Founder ignores own rule | Allowed, with a required reason, logged in the memo and ledger | T14, T7 |
| Unexpected error in a step | A friendly message; the session and work are kept | app shell |

## Injection handling

Transcripts are untrusted data. The prompt wraps them in delimiters and tells the model to ignore instructions inside them. Independently of the model, the preprocessor flags injection patterns, the verifier refuses any quote containing them, and the scorer cannot reach Committed without a verified participant quote or an outcome the founder recorded.
