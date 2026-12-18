"""Builds eval/questions.jsonl and eval/answers.jsonl.

questions: the 40 gold-labelled interviewer questions already in demo_data/eval (20 from the
CC-BY-4.0 HF dataset narekvardanyan/customer-interview-questions, 20 from the demo corpus),
with the cached LLM label from the measured Groq run.
answers: 38 participant sentences from the reconstructed demo corpus plus 12 synthetic cases
(polite noes, a hypothetical price, commitments). Gold ladder labels written during the build
by the AI build assistant against the rubric in signalsift/labels.py; not yet reviewed by a human.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CORPUS = [
    ("I1", "I've sent an update every month for forty-something months, even when there was no news.", 2),
    ("I1", "I probably spend about 3 hours each month preparing it.", 3),
    ("I1", "That sounds amazing, I'd totally use it.", 0),
    ("I1", "I'd probably pay for something like that.", 0),
    ("I1", "Last month I spent an afternoon reconciling two revenue figures before I could send anything.", 3),
    ("I1", "I ended up building a small checklist in Notion so I don't forget a step.", 3),
    ("I1", "I truly believe it's one of the most valuable exercises I do.", 1),
    ("I2", "I pull the MRR, cash burn and NPS numbers from Stripe and a spreadsheet on the second business day of the month.", 2),
    ("I2", "I'd probably pay a small monthly fee if it saved me the drafting time.", 0),
    ("I2", "Last quarter I added a hiring section after two investors asked for it.", 2),
    ("I2", "And yes, if it were faster, I'd probably send more often, maybe weekly.", 0),
    ("I2", "Honestly, it's not that bad, I have a spreadsheet that already has most of the formulas.", 3),
    ("I3", "I usually spend about 40 minutes pulling the key numbers from my account manager's spreadsheet.", 3),
    ("I3", "Then I write the update in Gmail from a template I built in Notion, and I send it to two advisors and one angel investor.", 3),
    ("I3", "I don't hate it, actually.", 1),
    ("I3", "That sounds amazing.", 0),
    ("I3", "I'd definitely try it if it worked with my spreadsheet.", 0),
    ("I3", "Last quarter I had to resend the update after I spotted a wrong revenue figure.", 2),
    ("I4", "Last month I spent about 5 hours preparing it.", 3),
    ("I4", "I think a lot of founders would pay for it.", 0),
    ("I4", "I skipped one month in the spring because I didn't have anything new to report and I didn't want to send a boring update.", 2),
    ("I4", "I'd probably try it, sure.", 0),
    ("I4", "One investor introduced me to a potential customer after my January update.", 2),
    ("I5", "I block a recurring 90-minute slot near the end of the month.", 3),
    ("I5", "No, I wouldn't pay for that.", 1),
    ("I5", "Last month I spent 45 minutes reconciling the revenue figure with my accountant.", 3),
    ("I5", "Yes, I built a Notion template with our metrics so I don't have to gather things twice.", 3),
    ("I6", "I use Visible to manage my updates, and it automatically ports in the numbers I need for my charts each month so all I have to do is replicate the previous month's email.", 3),
    ("I6", "Definitely, I'd tell any founder to try something like that.", 0),
    ("I6", "About a year ago I switched from a Google Doc to Visible because copying numbers into charts manually was taking too long.", 3),
    ("I7", "Last quarter I spent a whole Sunday afternoon, probably five hours, pulling metrics from Stripe, Excel and a Google Doc.", 3),
    ("I7", "I'd love that.", 0),
    ("I7", "If a tool existed that did it for me, I'd pay for it tomorrow.", 0),
    ("I7", "Yeah, I hate it, it's such a waste of time.", 1),
    ("I8", "We pay an accountant about $200 a month to prepare the monthly financial package I paste into the update.", 3),
    ("I8", "I also built a template in Notion and I've been using it for a year.", 3),
    ("I8", "I send monthly because investors expect it.", 2),
    ("I8", "Last month I had a slow month and I still sent it on the second business day.", 2),
]

SYNTHETIC = [
    ("Let me know when it's ready and I'll take a look.", 0, True, None),
    ("Keep me in touch, it sounds interesting.", 0, True, None),
    ("Maybe if it's cheap, we'd look at it next year.", 0, True, None),
    ("Email me sometime when you have a demo.", 0, True, None),
    ("It's not the right time for us right now.", 1, True, None),
    ("I'd pay 50 a month for that.", 0, False, [19, 37]),
    ("Yes, book me in for the pilot on Tuesday at 10.", 4, False, None),
    ("I've already introduced you to our head of finance, she's expecting your email.", 4, False, None),
    ("Here is my card, charge the 29 euros pre-order now.", 4, False, None),
    ("We currently pay 120 dollars a month for a reporting tool we don't love.", 3, False, None),
    ("Updates are annoying.", 1, False, None),
    ("Last Friday I rewrote the investor update twice before sending it.", 2, False, None),
]


def main() -> None:
    out = ROOT / "eval"
    out.mkdir(exist_ok=True)
    a = json.loads((ROOT / "demo_data" / "eval" / "agreement_results.json").read_text(encoding="utf-8"))
    with (out / "questions.jsonl").open("w", encoding="utf-8") as f:
        for it in a["items"]:
            f.write(json.dumps({"id": it["id"], "source": it["source"], "hf_id": it.get("hf_id"), "text": it["text"], "gold": it["label"],
                                "why": it.get("why", ""), "bias_note": it.get("bias_note", ""), "llm_cached": it.get("llm")}, ensure_ascii=False) + "\n")
    corpus = json.loads((ROOT / "demo_data" / "demo_corpus.json").read_text(encoding="utf-8"))
    urls = {iv["id"]: iv.get("source_urls", []) for iv in corpus["interviews"]}
    n = 0
    with (out / "answers.jsonl").open("w", encoding="utf-8") as f:
        for iid, text, gold in CORPUS:
            n += 1
            f.write(json.dumps({"id": f"A{n:02d}", "source": "demo corpus (reconstructed from public posts)", "interview_id": iid,
                                "source_urls": urls.get(iid, []), "text": text, "gold": gold, "polite_no": False, "price_range": None}, ensure_ascii=False) + "\n")
        for text, gold, pn, pr in SYNTHETIC:
            n += 1
            f.write(json.dumps({"id": f"A{n:02d}", "source": "synthetic (written for this eval)", "interview_id": None, "source_urls": [],
                                "text": text, "gold": gold, "polite_no": pn, "price_range": pr}, ensure_ascii=False) + "\n")
    print(f"questions {len(a['items'])}, answers {n}")


if __name__ == "__main__":
    main()
