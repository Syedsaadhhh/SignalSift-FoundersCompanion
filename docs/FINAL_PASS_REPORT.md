# SignalSift final pass report

**Hard-stop pass:** 18 Dec 2026, completed before 20:45 UTC.  
**Commits:** Block 1 `11a8c40`, Block 2 `a40e8ef`, Block 4 final verification pending this report commit.  
**Protected:** no Devpost actions, no deploy changes, no repo visibility changes, no edit to `AI_DISCLOSURE.md` section 2, no eval-number or demo-cache changes.

## Done

### Block 1: trust and correctness

| Audit ID | Fix |
|---|---|
| P0-07 | `LLMRouter` environment keys are opt-in (`use_env_keys=False`). The visitor app never loads `.env` and passes only keys entered in session. Owner-only build scripts opt in. Added a regression test with populated environment variables and blank session keys. Local Streamlit binds to `localhost`. Copy states that keys live in server-side session memory. |
| P0-09 | Next Move drafts are persona-neutral. Founder name comes from state, own-flow greetings use `Participant N`, and no draft invents 29 EUR, 10 spots or 5 founders. The demo banner reads founder, product and interview count from state. |
| P1-01 | Build no longer names a zero-evidence segment. Re-test and Drop match `No behavioural evidence` unless they conflict with the founder's own rule. The punctuation and duplicate override heading are fixed. Accepted pre-order, pilot or LOI asks become Committed; accepted follow-ups become `call booked` at Past behaviour. Outcome recording refreshes the checkpoint questions. Singular/plural wording is correct. |
| P0-11 | Rule edits preserve the original `created_at` and deadline, add hashed `edited_at`, and show both in the memo. Skip is disabled after a rule is locked, so a locked rule cannot disappear without a logged edit. |
| P0-12 | The dead Streamlit Source button was removed. Every evidence quote now has a native inline `Source transcript line N` disclosure with the matched quote highlighted. |
| P1-03 / P1-04 | One exact timer formatter is used everywhere (`X min YY s`). Idle gaps over 90 seconds are excluded. Downloads mark export time without freezing the session timer. Labels now say `active time`. |
| P0-10 | Ledger imports use strict Pydantic item schemas (`extra="forbid"`), a 2 MB cap and bounded lists. Decisions are restored. Invalid and orphaned asks cannot crash the flow. Imported outcomes appear as history and are not replayed as evidence. Rule hashes are checked. |
| P0-06 | Internal plans, dossiers, audit folders, accelerator instructions and empty templates are untracked and ignored. `eval/results.txt` is UTF-8. The scanner forbids those paths in the current tree while continuing to scan all history content for secrets. |
| P1-09 | Claims now say `checks every quote against the transcript (90% fuzzy match)`. Key, storage and run-log copy states the actual behavior. `HUMAN_JUDGMENT.md` labels the 80% prior as a scripted presenter action, not prefilled demo state. The README no longer claims the demo contains a price check. |

Block 1 verification: **43 tests passed** (36 existing + 7 new audit regression tests), compileall passed, secrets scan 0 findings.

### Block 2: coherent light visual system

- Removed the dark override. `signalsift/theme.py` is now the only visual system.
- Tokens: `#FAFAF7` background, white surfaces, `#14161A` ink, deep amber for attention, semantic green/red/blue.
- Primary buttons and the active navigation step use ink with white text.
- Inter is forced on app content and controls. Newsreader and JetBrains Mono imports were removed.
- The type scale has a 56 px hero, 40 px step headings, 22 px card headings and 16 px body copy.
- Cards use one white, 1 px border, 14 px radius, 24 px padding recipe.
- Prompted answers use a strike, dashed border and amber `prompted` tag with no opacity stacking.
- Counter-evidence uses a danger border; support uses a good border.
- The kill-rule result is a 28 px amber callout.
- The empty brand square is replaced by an inline sieve SVG and matching favicon.
- Step titles are real `h1` elements and primary hypothesis card titles are real `h2` elements.
- Mobile memo tables scroll inside their own containers instead of widening the page.

### Block 4: verification and screenshots

- `python -m pytest -q`: **43 passed**.
- `python -m signalsift.eval`: exit 0, all numbers unchanged.
- `python scripts/secrets_scan.py`: 0 findings across the current tree and git history content.
- `python -m compileall -q signalsift streamlit_app.py`: exit 0.
- Real-browser light-theme walk completed at 1440 px through Start, Rules, Interviews, Question Audit, Evidence, Decide, Next Move and Memo.
- Mobile walk completed at 390 px. Evidence had no page-level horizontal overflow; memo tables were changed to scroll inside their container.
- Eight fresh default-mode screenshots are in `docs/screens/`: `01_start.png` through `08_memo.png`.

## Not done

### Block 3 was not started

There was not enough time to complete Block 3 as one coherent, tested change before the hard stop. Main was left green rather than landing a partial navigation/content redesign. The following remain:

- Step 4 does not default the grey-out to visible. The presenter must turn on `Show what my questions did` to reveal the 7 of 7 result.
- Step 4 still shows the full flagged-question list rather than top 3 + filters + `Show all`.
- Copy was not cut in half across every step.
- Decide still uses four separate prior forms instead of a compact table.
- Next Move still shows multiple expanded cards instead of one open card at a time.
- The Trust panel is not collapsed to a one-line summary.
- Navigation steps are not readiness-gated, scroll is not reset on every navigation change, and progress does not reflect true completion.
- Reset demo / Start over behavior was not redesigned.
- Memo formats were not regrouped under `More formats`.

### Other known limits not changed in this pass

- The demo corpus and eval numbers remain frozen as requested.
- The demo has no numeric hypothetical price, so the price check is tested but not a demo beat.
- The PDF path still uses a temporary server file before returning bytes; documentation now states this truthfully.
- The run-log export can include short rejected-quote or injection excerpts; the UI no longer claims otherwise.
- Block 1 untracked internal documents from the current public tree, but older public commits still contain their filenames/content. No history rewrite was requested or performed.

## Contrast table

Ratios use WCAG relative luminance. Normal text needs 4.5:1; large text and UI components need 3:1.

| Pair | Ratio | Use | Result |
|---|---:|---|---|
| `#14161A` on `#FAFAF7` | 17.32:1 | body/display ink on page | AA pass |
| `#14161A` on `#FFFFFF` | 18.11:1 | card text | AA pass |
| `#4A4F57` on `#FFFFFF` | 8.24:1 | secondary text | AA pass |
| `#4A4F57` on `#FAFAF7` | 7.88:1 | secondary page text | AA pass |
| `#6B7079` on `#FFFFFF` | 4.98:1 | muted text on cards | AA pass |
| `#9A5609` on `#FDF3E3` | 5.15:1 | small amber attention text | AA pass |
| `#B4690E` on `#FDF3E3` | 3.85:1 | 28 px kill result / large attention text | AA large-text pass |
| `#1F7A4D` on `#E8F5EE` | 4.74:1 | verified/good text | AA pass |
| `#B42318` on `#FDECEA` | 5.75:1 | counter-evidence/danger text | AA pass |
| `#2F5FA7` on `#EDF3FB` | 5.67:1 | informational text | AA pass |
| `#FFFFFF` on `#14161A` | 18.11:1 | primary buttons and active navigation | AA pass |

`#6B7079` is not used as normal-size text on `#F3F2EE`; those surfaces use `#4A4F57`. Prompted rows use a white surface, so their `#6B7079` struck text remains 4.98:1.

## The eight video beats as they now appear

1. **Start:** `Your customers said yes. Did you ask them to?` One ink primary button: `Try with demo data, no key needed`.
2. **Your rules:** Demo banner reads Amina and UpdateKit from state. H1 to H3 show locked rules and hashes; H4 says no rule set. No prior or decision is prefilled.
3. **Interviews:** `Reconstructed, not live interviews`, 8 interviews, source tags, and the real cached-run Trust panel: Groq free tier, 11 build calls, 20,394 input + 16,597 output tokens, 2 retries, 0 fallbacks, 62 verified quotes, 0 rejected.
4. **Question audit:** H2 first shows `7 answers said yes`. Turn on `Show what my questions did`: `7 of 7 yeses came right after a question that suggested the answer or asked about the future.` The prompted rows strike through with an amber tag.
5. **Evidence:** H1 is Supported: 5 people show past behavior or more, 2 show the opposite. `Count strangers only` uses 5 strangers and changes the result to Inconclusive. Each quote has an inline source-transcript disclosure.
6. **Decide:** Enter Supported at 80% for H2, then lock it. The amber banner says `Result: 0. Your own rule says: Drop.` The screen asks two questions and offers `Build (no segment supported yet)`, `Re-test with new questions`, and `Drop`.
7. **Next Move:** Drafts contain no invented price, scarcity or demo signature leakage. Approve a paid pre-order ask, log before release, then record Accepted. H2 gains 1 Committed person. An accepted 15-minute follow-up would say `Call booked` and count only as Past behavior.
8. **Memo:** Exact active time in `X min YY s`, 11 Groq free-tier build calls, 0 calls in this review session, 20,394 input + 16,597 output tokens, 62 verified quotes and 0 rejected. Open hypotheses remain visibly open rather than being prefilled.

## Owner handoff

Main is demo-ready and green. Do not start Block 3 before recording. Use the default app URL, not `?video=1`; exact timer formatting now works in both modes. Close other Streamlit/audit tabs before recording to avoid websocket contention.
