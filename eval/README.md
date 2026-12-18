# Eval sets

Run: `python -m signalsift.eval` (no API calls; add `--json eval/results.json` to save). Output of the last run: `results.txt`.

| File | Items | Source and licence | Gold labels by |
|---|---|---|---|
| `questions.jsonl` | 40 interviewer questions | 20 from HF `narekvardanyan/customer-interview-questions` (CC-BY-4.0, every 20th row of train, rows 3 to 383; `bias_note` kept), 20 from the demo corpus (interviews I1, I2, I6, I7) | SignalSift team, before running the classifier |
| `answers.jsonl` | 50 participant answers | 38 sentences from the reconstructed demo corpus (source URLs per item); 12 synthetic cases written for the eval (polite noes, a hypothetical price, commitments) | Written during the build with AI assistance against the ladder definitions; not yet reviewed by a second person |

"LLM (cached)" question labels come from one measured Groq `openai/gpt-oss-120b` call stored in `demo_data/eval/agreement_results.json`. "LLM (cached)" ladder numbers use the demo run's units in `demo_data/cached_run.json`, matched to gold items by fuzzy text match (>= 90); 35 of the 38 corpus items matched.

Rebuild the files with `python scripts/build_eval_sets.py`.
