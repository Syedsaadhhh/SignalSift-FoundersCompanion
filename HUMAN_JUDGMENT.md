# Human Judgment by Design

The host asks for "agents that ask the right questions, present options, explain their reasoning and leave the final decision to the human". This is how SignalSift splits the work.

| The agent does | The founder decides | Why it is split this way |
|---|---|---|
| Audits each interviewer question and suggests a neutral rewrite | Whether a flag is fair (un-flag re-scores at once and is saved in the ledger) | The founder knows the context of the call; the agent knows the pattern |
| Extracts quotes and grades them on a behaviour ladder; the verifier drops any quote not in the transcript | Nothing here: a quote either exists or it does not | Facts are checked by code, not by trust |
| Counts people (not quotes), discounts prompted answers, runs the stress test | Which sources count as strangers (source tags) | Weighting rules are written down and tested |
| Shows the founder's own kill rule and its result | The rule itself, written before seeing data | Pre-commitment |
| Asks two questions back, drawn from the rule result and the stress test | The answer, in the founder's head | Thinking before choosing |
| Lays out three options with evidence (Build for a segment, Re-test, Drop) | The option, the segment and a one-line reason | Options, not one answer |
| Requires a written reason when the choice goes against the rule or the evidence | Whether to go against it anyway | The tool is not the authority; it makes overrides visible |
| Drafts a commitment ask for each polite yes | Approve, edit or reject each; release by copy or mailto; record the outcome | SignalSift never sends messages; a live analysis can send locally scrubbed transcript text to the selected free model provider |

## The order of the checkpoint matters

1. **Prior and confidence first, evidence hidden.** The founder commits to what they believe before seeing the agent's lean. Showing the AI's view first invites anchoring and over-reliance. Bucinca, Malaya and Gajos (2021, "To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making", CSCW, doi:10.1145/3449287) found that cognitive forcing, such as asking people to decide before seeing the AI's recommendation, reduced over-reliance on wrong AI suggestions.
2. **The founder's own rule, then counter-evidence first.** Language models tend to agree with the user (Sharma et al. 2024, "Towards Understanding Sycophancy in Language Models", ICLR, arXiv:2310.13548). A founder who wants H2 to be true will get a model that finds it true. So the scoring is code, and the first thing shown is what argues against the founder.
3. **Two questions back.** Generated from templates over the rule and stress-test results, with no extra AI call. Example from the demo: "Before the calls you wrote: 'If fewer than 3 of 8 people show Past behaviour or higher by 2026-12-18, I will Drop.' The result is 0. What has changed since you wrote it, apart from wanting it to be true?"
4. **Three options, then a reason, then an override reason if needed.**

## Kill criteria as pre-commitment

Annie Duke (*Quit*, 2022) recommends kill criteria: a state and a date, set in advance, that tell you when to stop. The idea builds on Barry Staw's research on escalation of commitment ("Knee-deep in the big muddy", 1976): people who made the original decision keep investing in it more than someone fresh to the decision would. Writing the rule before the data turns you into that fresh decision maker. SignalSift checks the rule against quote-verified, discount-adjusted evidence, so the rule can't be met by prompted yeses. If you change the rule after seeing data, the memo says so, with the before and after.

## What the scripted walkthrough demonstrates

The visitor's prior and decision are always empty by default. In the scripted walkthrough, the presenter enters Supported at 80% on H2. The founder's own rule then says Drop because all 7 yeses followed a question that suggested the answer or asked about the future. The presenter chooses Re-test and writes why; the memo logs that this choice differs from the rule. These are presenter actions, not values supplied with the demo.
