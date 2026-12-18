"""Build demo_data/demo_corpus.json — the Plan B demo corpus.

Provenance: SignalSift's demo corpus is RECONSTRUCTED FROM PUBLIC POSTS about
investor updates. Participant answers are excerpted / lightly stitched from the
public founder posts listed per interview (no usernames, no private data).
Interviewer questions were written by us; several are deliberately leading to
exercise the question audit. This is NOT live interview data and the app labels
it as reconstructed everywhere it is shown.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo_data" / "demo_corpus.json"

CORPUS_LABEL = (
    "Demo corpus: 8 interviews reconstructed from public founder posts about investor updates "
    "(answers excerpted from the cited public sources; interviewer questions written by us; "
    "one turn deliberately contains PII to show local scrubbing). Not live interviews."
)

SRC = {
    "bigdesk2026": "https://mail.bigdeskenergy.com/p/monthly-investor-updates-2026",
    "bigdesk2025": "https://mail.bigdeskenergy.com/p/monthly-investor-updates",
    "lemkin": "https://www.linkedin.com/pulse/10-hacks-have-happier-investors-jason-m-lemkin",
    "arx": "https://www.foundersarx.com/guide/articles/monthly-investor-update-structure",
    "visible": "https://visible.vc/case-studies/laurel-hess-monthly-updates/",
    "spencer": "https://www.linkedin.com/posts/spencer-jones-5a008672_this-is-a-simple-but-wildly-powerful-tactic-activity-7225110995264749568-D9_T",
    "hustlefund": "https://www.hustlefund.vc/post/angel-squad-investor-updates-the-one-thing-most-founders-skip-and-why-thats-a-huge-mistake",
}

HYPOTHESES = [
    {
        "id": "H1",
        "text": "Seed-stage founders spend more than 2 hours a month writing investor updates.",
        "keywords": ["spend", "hours", "writing", "investor", "update", "prepare", "preparing", "time"],
        "support_cues": [r"spend (about )?\d+ (hours?|hrs?)", r"\b(3|4|5|three|four|five) hours\b", r"whole sunday", r"hours each month", r"hours preparing", r"most of an afternoon"],
        "contradiction_cues": [r"\b(15-20|15–20|30|40)\s*minutes\b", r"\b(one|1)\s*hour or less\b", r"\bno more than an hour\b", r"\b20 minute test\b", r"\bforty minutes\b"],
        "labels": [
            ("H1", "Seed-stage founders spend more than 2 hours a month writing investor updates."),
        ],
    },
    {
        "id": "H2",
        "text": "Founders would pay for a tool that writes investor updates for them.",
        "keywords": ["pay", "tool", "writes", "writing", "investor", "updates", "price", "subscription"],
        "support_cues": [r"would (probably |definitely |totally )?pay", r"i'?d (probably |definitely |totally )?pay", r"pay for (a|that|it|something)"],
        "contradiction_cues": [r"(wouldn'?t|would not|won'?t|don'?t|not) pay", r"not pay for", r"another subscription", r"last thing i need"],
        "labels": [],
    },
    {
        "id": "H3",
        "text": "Founders waste time pulling metrics from scattered tools before they can write the update.",
        "keywords": ["waste", "time", "pull", "metrics", "scattered", "tools", "data", "numbers", "aggregate", "dashboard", "spreadsheet"],
        "support_cues": [r"pull(ing)? .{0,25}(metrics|numbers|data)", r"aggregat", r"export", r"three different dashboard", r"reconcil", r"scattered", r"copy them into a spreadsheet"],
        "contradiction_cues": [r"automatically ports", r"already (has|have) most of the formulas", r"in one place", r"takes (me )?(5|10) minutes to pull"],
        "labels": [],
    },
    {
        "id": "H4",
        "text": "Founders would send updates more often if drafting them were faster.",
        "keywords": ["send", "often", "faster", "draft", "drafting", "cadence", "frequency", "monthly", "quarterly"],
        "support_cues": [r"send (it |them |updates )?more often", r"more frequent", r"if (it|drafting) (were|was) faster", r"if a tool (cut|saved)"],
        "contradiction_cues": [r"not (about )?speed", r"isn'?t why i send", r"even if", r"nothing to report", r"no news", r"regardless of performance", r"still send it quarterly", r"speed changes the cadence", r"wouldn'?t change how often", r"don'?t send extra"],
        "labels": [],
    },
]


def iv(id_, person, title, segment, urls, body, provenance="reconstructed"):
    header = (
        f"Title: {title}\n"
        f"Person: {person}\n"
        f"Segment: {segment}\n"
        f"Provenance: Reconstructed from public posts — NOT a live interview\n"
        f"Sources: {' ; '.join(SRC[u] for u in urls)}\n"
        f"Consent: Public posts only; no usernames stored; answers excerpted and lightly bridged.\n"
    )
    return {
        "id": id_,
        "person": person,
        "title": title,
        "segment": segment,
        "provenance": provenance,
        "provenance_label": "Reconstructed from public posts — not a live interview",
        "source_urls": [SRC[u] for u in urls],
        "sources": urls,
        "text": header + "\n" + body.strip() + "\n",
    }


INTERVIEWS = [
    iv("I1", "P1 · Maya (pseudonym)", "Bootstrapped SaaS founder, 3 years, ~40 angel investors", "bootstrapped SaaS", ["bigdesk2026", "bigdesk2025"], """
Interviewer: Thanks for making time. Walk me through the last investor update you sent — what did you actually do, start to finish?
Participant: I've sent an update every month for forty-something months, even when there was no news. Most months I block a Tuesday morning, export the numbers from three dashboards into one spreadsheet, and then write the update. I probably spend about 3 hours each month preparing it.
Interviewer: What makes it take that long?
Participant: It requires a decent amount of time and effort to aggregate all of the data and contextualize everything occurring within the business. It's not a requirement from our investors, and there are no real consequences if I were to choose not to continue creating these. I truly believe it's one of the most valuable exercises I do.
Interviewer: If a tool drafted the whole update from your metrics, would you pay for it?
Participant: That sounds amazing, I'd totally use it. I'd probably pay for something like that.
Interviewer: What did you do the last time the numbers didn't line up?
Participant: Last month I spent an afternoon reconciling two revenue figures before I could send anything. I ended up building a small checklist in Notion so I don't forget a step.
Interviewer: Most founders hate writing these and would pay to never do it again — that's true for you too, right?
Participant: I don't hate it, actually. It's a useful forcing function to step back and look at the business.
"""),
    iv("I2", "P2 · Daniel (pseudonym)", "Seed-stage B2B AI startup, raised $2.1M, 14 angels + 1 fund", "seed-stage B2B", ["lemkin", "arx"], """
Interviewer: Tell me about the last time you sent an investor update.
Participant: I pull the MRR, cash burn and NPS numbers from Stripe and a spreadsheet on the second business day of the month. A quick month-end update shouldn't take longer than 15-20 minutes to assemble, so I keep the format to a few bullets and one chart.
Interviewer: Pulling those numbers from different tools is a real pain, right?
Participant: Honestly, it's not that bad — I have a spreadsheet that already has most of the formulas.
Interviewer: Would you pay a small monthly fee for a tool that wrote the draft for you?
Participant: I'd probably pay a small monthly fee if it saved me the drafting time.
Interviewer: When did you last change the format or content of your update?
Participant: Last quarter I added a hiring section after two investors asked for it. I don't send extra updates between months; I wait until the first week of the next month.
Interviewer: How do you decide what goes in the update, and do you think founders would send more updates if it were faster?
Participant: I include wins, misses, cash and asks. And yes, if it were faster, I'd probably send more often, maybe weekly.
"""),
    iv("I3", "P3 · Amina (pseudonym)", "Bootstrapped agency founder, 12-person studio, 2 advisors + 1 angel", "agency / studio", ["visible", "hustlefund"], """
Interviewer: Walk me through the last investor update you wrote.
Participant: I usually spend about 40 minutes pulling the key numbers from my account manager's spreadsheet. Then I write the update in Gmail from a template I built in Notion, and I send it to two advisors and one angel investor.
Interviewer: Who else is involved when you put it together?
Participant: My account manager sends me the numbers, and I paste them into the template. I send it quarterly, not monthly, because my studio is small and 40 minutes is enough.
Interviewer: You must hate writing these, right?
Participant: I don't hate it, actually. It's a useful forcing function to step back and look at the business.
Interviewer: We're building a tool that drafts investor updates from your accounting data — would you use it?
Participant: That sounds amazing. I'd definitely try it if it worked with my spreadsheet.
Interviewer: What did you do the last time a number was wrong in an update?
Participant: Last quarter I had to resend the update after I spotted a wrong revenue figure. I now double-check the spreadsheet the day before.
"""),
    iv("I4", "P4 · Tomas (pseudonym)", "Bootstrapped micro-SaaS founder, 6 angel investors", "bootstrapped SaaS", ["bigdesk2025", "arx"], """
Interviewer: How did you put together last month's update?
Participant: Last month I spent about 5 hours preparing it. I pull numbers from three different dashboards, copy them into a spreadsheet, then write the update in Notion. I've done it that way every month for two years.
Interviewer: If a tool pulled your metrics and drafted the update for you, would you use it?
Participant: Sounds amazing — I'd definitely try that. I think a lot of founders would pay for it.
Interviewer: Tell me about the last time you sent an update later than planned, or skipped one.
Participant: I skipped one month in the spring because I didn't have anything new to report and I didn't want to send a boring update. Writing speed isn't why I send them; I send quarterly-ish when there's something worth saying.
Interviewer: Our tool would auto-generate the update from your Stripe and Notion data and send it in one click — would you use it?
Participant: I'd probably try it, sure. It sounds useful.
Interviewer: Tell me about the last time someone replied to one of your updates.
Participant: One investor introduced me to a potential customer after my January update. That's why I keep sending them even though the writing is painful.
"""),
    iv("I5", "P5 · Priya (pseudonym)", "Seed-stage B2B fintech, raised $3M, 9 investors", "seed-stage B2B", ["bigdesk2026", "hustlefund"], """
Interviewer: Walk me through the last update you sent.
Participant: I usually spend about 3 hours each month preparing it. I block a recurring 90-minute slot near the end of the month. I keep a running note of customer wins and product changes during the month so I'm editing a record instead of searching my memory.
Interviewer: Where do the numbers come from?
Participant: We pull the numbers from Stripe, QuickBooks and our product dashboard. Last month I spent 45 minutes reconciling the revenue figure with my accountant.
Interviewer: You'd pay a few hundred dollars a month for something that did all of this for you, wouldn't you?
Participant: No, I wouldn't pay for that. We already have an accountant and a template; the last thing I need is another subscription.
Interviewer: How do you decide when to send the update?
Participant: Monthly updates continue regardless of performance, good news or bad news, it all gets shared. Last month we had a bad month and I still sent it on the second business day.
Interviewer: Have you ever built your own system for this?
Participant: Yes, I built a Notion template with our metrics so I don't have to gather things twice.
"""),
    iv("I6", "P6 · Sam (pseudonym)", "Content agency founder, 8 people, 3 investors + 2 advisors", "agency / studio", ["spencer", "visible"], """
Interviewer: How long did last month's update take?
Participant: It takes 30 minutes to write and then I click one button to send it to everyone on the list. I've been doing that consistently for three years. I use Visible to manage my updates, and it automatically ports in the numbers I need for my charts each month so all I have to do is replicate the previous month's email.
Interviewer: What do you get back from sending it?
Participant: I can get a very thoughtful email out in one hour or less, and it gives me so much more in return: intros to potential investors and advice on strategy.
Interviewer: So you'd recommend a tool that writes it for you?
Participant: Definitely, I'd tell any founder to try something like that.
Interviewer: If it took five minutes, would you send it weekly instead of monthly?
Participant: I don't think so. This takes 30 minutes to write, and the cadence works for my investors; making it faster wouldn't change how often I send it.
Interviewer: Tell me about the last time you changed your update template.
Participant: About a year ago I switched from a Google Doc to Visible because copying numbers into charts manually was taking too long.
"""),
    iv("I7", "P7 · Jonas (pseudonym)", "Solo founder, pre-launch, 3 angel investors", "bootstrapped SaaS", ["bigdesk2025", "hustlefund"], """
Interviewer: Tell me about the last update you sent.
Participant: Last quarter I spent a whole Sunday afternoon, probably five hours, pulling metrics from Stripe, Excel and a Google Doc. Then I built a deck in Google Slides because I don't have a proper template. I keep telling myself I'll build one but I never do.
Interviewer: What would have to change for you to send updates more often?
Participant: Honestly, not speed. I only send when I have something worth reporting; there's no point sending an update with nothing to report. Last year I had time to send monthly and I still skipped two months because there was nothing to report.
Interviewer: Would you pay for a tool that does the whole thing for you?
Participant: I'd love that. If a tool existed that did it for me, I'd pay for it tomorrow.
Interviewer: You must hate writing updates, right?
Participant: Yeah, I hate it, it's such a waste of time.
Interviewer: Who else would you ask before paying for something like that?
Participant: My co-founder, but honestly we already pay for too many tools. I wouldn't pay for an update writer unless it replaced our bookkeeper.
"""),
    iv("I8", "P8 · Elena (pseudonym)", "Seed-stage marketplace, raised $4M, 11 investors", "seed-stage B2B", ["bigdesk2026", "lemkin", "visible"], """
Interviewer: Walk me through last month's update process.
Participant: Last month I spent about 3 hours preparing it. Most of that time went into aggregating data from our payment provider, our analytics dashboard and the CRM, then writing it. You can reach me at elena@northstar-marketplace.example or +1 415 555 0132 if you want the checklist.
Interviewer: Did anything about your last update cost you money?
Participant: We pay an accountant about $200 a month to prepare the monthly financial package I paste into the update. I also built a template in Notion and I've been using it for a year.
Interviewer: If a tool cut that from three hours to ten minutes, you'd pay for it, wouldn't you?
Participant: That sounds amazing and I'd definitely use it. I'd probably pay for something like that.
Interviewer: How often would you send updates if it were faster?
Participant: I don't think speed changes the cadence. I send monthly because investors expect it. Last month I had a slow month and I still sent it on the second business day.
Interviewer: What metrics do you include, and how do you decide what to leave out?
Participant: I include MRR, cash burn, runway and one customer win. I leave out anything I can't explain in one sentence, because investors skim it.
"""),
]


def main():
    payload = {
        "corpus_label": CORPUS_LABEL,
        "hypotheses": HYPOTHESES,
        "interviews": INTERVIEWS,
        "sources": SRC,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    # Also write readable .md files for the repository / judges
    cdir = ROOT / "demo_data" / "corpus"
    cdir.mkdir(parents=True, exist_ok=True)
    for it in INTERVIEWS:
        (cdir / f"{it['id']}_{it['segment'].replace(' / ', '_').replace(' ', '_')}.md").write_text(it["text"], encoding="utf-8")
    print(f"wrote {OUT} with {len(INTERVIEWS)} interviews and {len(HYPOTHESES)} hypotheses")


if __name__ == "__main__":
    main()
