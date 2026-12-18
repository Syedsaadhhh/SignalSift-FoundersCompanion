<img src="assets/brand/signalsift_lockup_light.png" alt="SignalSift" width="360">

# SignalSift

**Your customers said yes. Did you ask them to?**

[![Live demo](https://img.shields.io/badge/live_demo-open-14161A)](https://signalsift.streamlit.app)
[![MIT licence](https://img.shields.io/badge/licence-MIT-1F7A4D)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-2F5FA7)](https://www.python.org/)
[![CI](https://github.com/Syedsaadhhh/SignalSift-FoundersCompanion/actions/workflows/ci.yml/badge.svg)](https://github.com/Syedsaadhhh/SignalSift-FoundersCompanion/actions/workflows/ci.yml)

![SignalSift question audit showing prompted yeses](docs/screens/04_questions.png)

SignalSift holds founders to the rules they set before seeing the data. It discounts the yeses their own questions caused, checks every quote against the transcript, and leaves the decision with the founder.

## Try it in 30 seconds

Open the [live demo](https://signalsift.streamlit.app), press **Try with demo data, no key needed**, and walk through the eight steps. The replay uses **0 API calls**.

## What you will see

- **7 of 7 yeses came right after a question that suggested the answer.**  
  <img src="docs/screens/04_questions.png" alt="Question audit with prompted answers" width="520">
- **Result: 0. Your own rule says: Drop.**  
  <img src="docs/screens/06_decide.png" alt="Decision checkpoint with the founder's rule" width="520">
- **Counting only strangers changes H1 to Inconclusive.**  
  <img src="docs/screens/05_evidence.png" alt="Evidence card with the strangers-only check" width="520">
- **The founder locks a prior, reads counter-evidence, and writes the final reason.**  
  <img src="docs/screens/06_decide.png" alt="Human decision checkpoint" width="520">
- **Next-move messages stay behind approval before release.**  
  <img src="docs/screens/07_next_move.png" alt="Next-move approval list" width="520">

## Where the human decides

| SignalSift does | The founder decides |
|---|---|
| Labels questions and proposes neutral rewrites | Whether a flag is fair |
| Extracts and verifies transcript quotes | Which evidence matters in context |
| Checks the founder's pre-set rule and stress-tests the result | Build, re-test or drop, with a written reason |
| Drafts the smallest real follow-up ask | Approve, edit, reject and release each message |

The prior is recorded before the evidence appears, and every override is logged with the founder's reason.

## How it works

![SignalSift architecture](docs/architecture.png)

1. Plain Python parses speakers, removes five common types of personal information, and flags instruction-like transcript lines.
2. A live run uses one extraction call per interview. The demo replays a cached live run with no calls.
3. Every model response is validated against a strict schema. One repair is allowed before the response is skipped.
4. Every extracted quote must match a participant transcript turn at 90% fuzzy similarity or higher.
5. Plain Python counts people, discounts prompted answers, checks the founder's rule, and runs the one-person and strangers-only checks.
6. The model never writes the verdict. The founder does.

## Does it work?

Results below come from `eval/results.txt` and can be reproduced without an API key.

| Check | Result |
|---|---:|
| Question labels, cached model run | 92.5% agreement, Cohen's kappa 0.862 |
| Question labels, offline rules | 87.5% agreement, Cohen's kappa 0.77 |
| Quote verifier, injected fake quotes | 10 of 10 caught |
| Quote verifier, real quotes | 10 of 10 kept |
| Prompt-injection check | Pass |
| Founder rule and stress checks | 7 of 7 pass |
| Answer ladder, offline rules | 70.0% agreement, Cohen's kappa 0.616 |

The 50 answer-level gold labels were drafted with AI help and spot-checked by the team. Run the full evaluation:

```bash
python -m signalsift.eval
```

The test suite currently contains 43 passing tests, including a no-key browser-flow test and regression tests for quote verification, ledger import, rule edits and approved asks.

## Cost and frugality

SignalSift uses free options only: Gemini free tier, Groq free tier, or offline rules with no key. The cached demo run processed 8 interviews with **11 calls**, **20,394 input tokens** and **16,597 output tokens**. The keyless replay uses **0 calls**.

## Run locally

Requires Python 3.13.

```bash
git clone https://github.com/Syedsaadhhh/SignalSift-FoundersCompanion.git && cd SignalSift-FoundersCompanion
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

For a live run, paste your own free Gemini or Groq key under **Advanced**. Keys remain in server-side session memory and are never written to disk, logs or exports. With no key entered, live analysis uses offline rules.

## Responsible AI and limits

- SignalSift is English-only. Question and politeness labels can be wrong, and the founder can overrule them. See [Responsible AI](RESPONSIBLE_AI.md).
- Small samples are not treated as certainty. The app warns about thin segments, prompted support and conclusions that depend on one person.
- Free model tiers may use submitted text to improve their services. Use offline rules for sensitive interviews. See [AI Disclosure](AI_DISCLOSURE.md).
- The demo interviews are reconstructions from public posts, with public source links on every transcript. They are not real customer research.
- The agent labels and cites; the founder decides. The reasoning for that split is in [Human Judgment](HUMAN_JUDGMENT.md). Time claims and the measurement method are in [Time-Saved Report](TIME_SAVED_REPORT.md).

## Credits

SignalSift builds on the customer-interview principles in *The Mom Test* by Rob Fitzpatrick and credits the MIT-licensed momtest-lint project. SignalSift focuses on the decision after the interviews.

## License

MIT. See [LICENSE](LICENSE).
