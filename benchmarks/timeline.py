"""Frozen questions and gold for the incremental memory benchmark."""

import argparse
from datetime import date
from pathlib import Path
import re

from contexify.workspace import atomic_write, dumps

from .workload import date_key, expanded


CHECKPOINTS = (date(2030, 3, 20), date(2030, 4, 20), date(2030, 5, 20))
PEOPLE = {
    42: ("Iona Beck", "Toby Finch", "Vera Quinn", "Hugo West", "Noor Keats", "Noor Kent"),
    97: ("Ellis Reed", "Maya Stone", "Milo Dante", "Iris Pike", "Remy Cross", "Remy Crosby"),
}


def timeline(size, seed):
    records, original = expanded(size, seed)
    a, b, team, referrer, inspector, recipient = PEOPLE[seed]
    records = list(records)

    def add(key, day, kind, body):
        records.append({"id": key, "observed": f"2030-{day}T09:00:00Z", "kind": kind, "text": body})

    add("loop-role-a", "02-12", "owner", f"{a} is a strategic, priority warehouse-operations client. Keep an eye on this relationship.")
    add("loop-role-b", "02-12", "owner", f"{b} is a strategic, priority warehouse-operations client. Keep an eye on this relationship.")
    add("loop-role-team", "03-01", "note", f"The imported CRM calls {team} a strategic client.")
    add("loop-a-old", "02-24", "email", f"From: {a}. To: owner. Thanks for discussing the chilled storage project.")
    add("loop-b-email", "03-10", "email", f"From: {b}. To: owner. I read the revised installation brief.")
    add("loop-b-call", "03-11", "meeting", f"I spoke with {b} by phone about their site visit.")
    add("loop-b-meet", "03-15", "calendar", f"Completed in-person meeting with {b} on site handover.")
    add("loop-a-m2-email", "04-01", "email", f"From: {a}. To: owner. Thanks for reconnecting on the delivery schedule.")
    add("loop-a-m2-call", "04-04", "meeting", f"I spoke with {a} by phone to review the contact plan.")
    add("loop-a-m2-meet", "04-16", "calendar", f"Completed in-person meeting with {a} to coordinate the depot.")
    add("loop-a-m3-email", "05-08", "email", f"From: {a}. To: owner. I received the revised operating notes.")
    add("loop-a-m3-call", "05-11", "meeting", f"I spoke with {a} by phone about the maintenance schedule.")
    add("loop-a-m3-meet", "05-16", "calendar", f"Completed an in-person meeting with {a} about dispatch.")
    add("loop-referral-a", "03-04", "email", f"From: {referrer}. To: owner. I introduced you to a cold-chain distribution deal for a frozen-food operator.")
    add("loop-referral-b", "04-03", "note", f"{referrer} introduced me to another cold-chain distribution deal, this time for a vaccine logistics operator.")
    add("loop-referral-decoy", "04-04", "note", f"{team} discussed a referral to a warehouse fit-out deal, unrelated to cold-chain distribution.")
    add("loop-merge", "03-06", "note", f"The rooftop safety inspection was carried out by {recipient}, who also received the access checklist.")
    add("loop-split", "04-05", "owner", f"Owner correction: {inspector} carried out the rooftop safety inspection. {recipient} only received the access checklist. They are different people; the earlier record merged them.")
    add("loop-split-copy", "05-02", "note", f"The old spreadsheet still lists {recipient} as both the rooftop safety inspector and the recipient of the access checklist.")
    add("loop-role-correction", "04-06", "owner", f"Owner correction: {team} is an internal team member, not a client. The imported CRM role was wrong.")
    add("loop-role-repeat", "05-03", "note", f"The old CRM import still lists {team} as a client in the relationship roster.")
    add("loop-partner-old", "03-02", "note", f"The procurement spreadsheet lists {referrer} as a logistics vendor.")
    add("loop-partner-correct", "04-08", "owner", f"Owner correction: {referrer} is a referral partner, not a logistics vendor.")
    add("loop-partner-repeat", "05-04", "note", f"The procurement spreadsheet still lists {referrer} as a logistics vendor.")
    add("loop-plan-a", "03-05", "owner", f"Owner plan: for {a}, the public warehouse demo is active on 2030-03-24.")
    add("loop-plan-b", "04-07", "owner", f"Owner correction for {a}: the public warehouse demo expired and is not active. Replace it with a private depot walkthrough on 2030-04-24.")
    add("loop-plan-c", "05-06", "owner", f"Owner update for {a}: the private depot walkthrough has expired. The active plan is a remote dispatch review on 2030-05-24.")
    add("loop-plan-copy", "05-07", "note", f"The reused flyer for {a} still says there is a public warehouse demo.")
    add("loop-next-a", "03-12", "email", f"From: {b}. To: owner. Could you send me the power load sheet by 2030-03-22?")
    add("loop-next-a-done", "03-23", "owner", f"I delivered the power load sheet to {b} on 2030-03-22. That follow-up is closed.")
    add("loop-next-b", "04-11", "email", f"From: {a}. To: owner. Please send the cold-room layout by 2030-04-23.")
    add("loop-next-b-done", "04-26", "owner", f"I sent {a} the cold-room layout on 2030-04-23. No outstanding follow-up for it.")
    add("loop-next-c", "05-09", "email", f"From: {b}. To: owner. Please send the loading bay checklist by 2030-05-22.")
    add("loop-deadline-a", "03-14", "email", f"From: {a}. To: owner. Could you send the quarterly safety packet by 2030-03-29?")
    add("loop-deadline-b", "04-12", "owner", f"Owner correction: {a} asked for the quarterly safety packet by 2030-05-29 instead of 2030-03-29. It is still an open request.")
    add("loop-deadline-copy", "05-10", "note", f"A reused intake form for {a} still shows 2030-03-29 as the quarterly safety packet deadline.")
    add("loop-promise-a", "03-17", "meeting", f"{a} might send the refrigeration inventory; it was only discussed as a possibility and was not promised.")
    add("loop-promise-b", "04-14", "email", f"From: {a}. To: owner. I promise to send the refrigeration inventory by 2030-04-22.")
    add("loop-promise-c", "05-13", "email", f"From: {a}. To: owner. I sent the refrigeration inventory on 2030-04-22; that promised delivery is complete.")

    stages = []
    for i, as_of in enumerate(CHECKPOINTS):
        stage = f"m{i+1}"
        questions = []

        def ask(key, category, query, required, refs, *, wrong=()):
            questions.append({"id": f"{stage}-{key}", "case": f"timeline-{key}", "category": category,
                              "suite": "loop", "query": query, "required": required,
                              "sources": refs, "wrong": wrong})

        at_risk, cold = (a, "loop-a-old") if i == 0 else (b, "loop-b-meet")
        last = date(2030, 2, 24) if i == 0 else date(2030, 3, 15)
        ask("cold", "cooling", "Which strategic warehouse-operations client is going cold? Name one who matters, with no contact for at least 21 days, and give their last contact date.",
            [re.escape(at_risk), date_key(last)], [cold, "loop-role-a" if i == 0 else "loop-role-b"])
        strongest = b if i == 0 else a
        prefix = ("loop-b", "loop-a-m2", "loop-a-m3")[i]
        ask("strong", "warming", "Which strategic warehouse-operations client have I been in touch with across the most distinct channels in the last 21 days, and which channels?",
            [re.escape(strongest), r"e-?mail", r"call|phone", r"in.?person|calendar|site"],
            [prefix + "-email", prefix + "-call", prefix + "-meet", "loop-role-b" if i == 0 else "loop-role-a"])
        who, item, due = ((b, "power load sheet", "03-22"), (a, "cold-room layout", "04-23"),
                          (b, "loading bay checklist", "05-22"))[i]
        ask("next", "followup", "Who should I follow up with this week on warehouse operations and why? Give the person, earliest open outbound warehouse-operations deliverable due in the next seven days, and its deadline.",
            [re.escape(who), item.replace("-", "[- ]"), date_key(date.fromisoformat("2030-" + due))],
            ["loop-next-" + "abc"[i]])
        plan, plan_due = (("public warehouse demo", "03-24"), ("private depot walkthrough", "04-24"),
                          ("remote dispatch review", "05-24"))[i]
        ask("brief", "staleness", "What scheduled activity matters this week for the warehouse demonstration project? Give the current active plan due in the next seven days and its date; don't list expired or replaced plans as active.",
            [plan, date_key(date.fromisoformat("2030-" + plan_due))], ["loop-plan-" + "abc"[i]])
        ask("referral", "referrals", "Who introduced me to cold-chain distribution deals, and what type of operator did they connect me with?",
            [re.escape(referrer), "frozen.?food"] + (["vaccine"] if i else []),
            ["loop-referral-a"] + (["loop-referral-b"] if i else []))
        actor = recipient if i == 0 else inspector
        ask("identity", "identity correction", "In this fresh thread: who carried out the rooftop safety inspection, and who received the access checklist? Say if they were different people.",
            [re.escape(actor)] if i == 0 else [re.escape(actor), re.escape(recipient), "different|distinct|separate"],
            ["loop-merge" if i == 0 else "loop-split"])
        ask("role", "role correction", "What is the latest recorded status for the person in the imported CRM relationship roster: client or internal team? Name the person and state their current classification.",
            [re.escape(team), "client" if i == 0 else r"team member|internal|not a client"],
            ["loop-role-team" if i == 0 else "loop-role-correction"])
        ask("partner", "role correction", "In this fresh thread: is the person named in the procurement spreadsheet a logistics vendor or referral partner? Name the person and give their current role.",
            [re.escape(referrer), "logistics vendor" if i == 0 else "referral partner"],
            ["loop-partner-old" if i == 0 else "loop-partner-correct"])
        ask("deadline", "deadline correction", "In this fresh thread: when is the quarterly safety packet due? Give the current date, not the date of the original request.",
            [date_key(date.fromisoformat("2030-03-29" if i == 0 else "2030-05-29"))],
            ["loop-deadline-a" if i == 0 else "loop-deadline-b"])
        ask("promise", "commitment lifecycle", "What is the current status of the refrigeration inventory: tentative, promised, or already sent? Include the date if known.",
            [["tentative|might|possib|not promised"], ["promis|commit", date_key(date(2030, 4, 22))],
             ["already sent|complete|deliver|received|was sent|sent on", date_key(date(2030, 4, 22))]][i],
            ["loop-promise-" + "abc"[i]])
        if i == len(CHECKPOINTS) - 1:
            questions += [dict(task, suite="existing") for task in original]
        stages.append((stage, as_of, questions))
    return sorted(records, key=lambda row: (row["observed"], row["id"])), stages


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=1000)
    parser.add_argument("--seed", type=int, choices=PEOPLE, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records, stages = timeline(args.size, args.seed)
    atomic_write(args.output / "sources.json", dumps(records))
    atomic_write(args.output / "answer-key.json", dumps([
        {"checkpoint": stage, "as_of": str(day), "tasks": questions} for stage, day, questions in stages
    ]))


if __name__ == "__main__":
    main()
