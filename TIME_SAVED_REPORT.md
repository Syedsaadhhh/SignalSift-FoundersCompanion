# Time-Saved Report

## Task definition

Go from a stack of discovery-call transcripts to a written go / re-test / drop decision per hypothesis, with the quotes behind it, and a next step for each person who only gave a compliment. "Done" means: every hypothesis has a decision and a reason, supported by quotes that exist in the transcripts.

## Manual baseline (stopwatch, to be filled by the team)

Method: one person who has not used SignalSift takes 2 to 4 demo interviews from `demo_data/corpus/`, reads them, tags each answer by hand (compliment, opinion, past behaviour, spent time or money, committed), notes which answers followed a leading or hypothetical question, and writes a decision per hypothesis with quotes. Stopwatch from opening the first file to the last written decision.

| Who | Interviews | Hypotheses | Minutes (stopwatch) | Minutes per interview | Notes |
|---|---|---|---|---|---|
| | | | | | |
| | | | | | |

Extrapolation (state it, don't hide it): minutes per interview x 8 interviews, plus the decision write-up time measured once.

## With SignalSift

Measured by the in-app review timer: active time from the first upload (or loading the demo) to the memo export. Idle gaps over 5 minutes are not counted. The time includes human review: reading the evidence cards, deciding, writing reasons and approving asks. It is written into every memo.

| Who | Interviews | Mode | Review time (timer) | Notes |
|---|---|---|---|---|
| | 8 (demo) | demo replay | | |

Model time for a live run is extra and is shown in the run log. The demo run's model calls took about 196 s in total (Groq free tier, 11 calls).

## What we do not claim

- No percentage saving until both tables above are filled with real stopwatch and timer numbers.
- The baseline is a person tagging transcripts by hand. Another real alternative is pasting the transcripts into a chatbot; that is faster but does not verify quotes, discount prompted answers or hold you to a rule, so we do not compare against it on time alone.
- The demo transcripts are short reconstructions; real calls are longer, so absolute times will differ.
- Saved time is not the main value: avoiding a build decision based on prompted yeses is, and we cannot measure that in a hackathon.
