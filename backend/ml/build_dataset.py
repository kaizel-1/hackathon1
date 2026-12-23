import difflib
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parents[2]
OUTPUT_PATH = ROOT_DIR / "data" / "labelled_emails.jsonl"

ORGS = [
    "NovaTech Inc", "FinServe Ltd", "Apex Bank", "CloudHost Billing",
    "Vertex Systems Inc", "RetailPlus Corp", "Campus Placement Cell",
    "GreenView Apartments", "DataPulse Labs", "OmniPay Financial",
    "BlueSky Airlines", "Metro Health Clinic", "Horizon Consulting Ltd",
    "BrightFuture Academy", "Quantum Infra Inc", "SilverLine Logistics",
]

PEOPLE = [
    ("Dr. Kavita Rao", "hod.cse@campus.edu"),
    ("Vikram Mehta", "vikram.mehta@techcorp.io"),
    ("Prof. Arvind Nair", "arvind.nair@campus.edu"),
    ("Prof. Meera Iyer", "meera.iyer@campus.edu"),
    ("Elena Rostova", "elena@fintechglobal.com"),
    ("Marcus Chen", "marcus.chen@retailplus.io"),
    ("Ananya Kapoor", "recruiting@novatech.ai"),
    ("Neha Kulkarni", "neha.k@innovate.io"),
    ("Siddharth Joshi", "siddharth@campus.edu"),
    ("Rohan Verma", "rohan.verma@campus.edu"),
    ("Priya Nair", "priya.nair@userhub.org"),
    ("Daniel Brooks", "d.brooks@clientmail.com"),
    ("Karan Malhotra", "karan.m@gmail.com"),
    ("Anita Sharma", "anita.sharma@gmail.com"),
    ("Sarah Jenkins", "sarah.jenkins@acmecloud.com"),
    ("David Kim", "david.kim@clienthub.com"),
    ("Fatima Ali", "fatima.ali@finops.org"),
    ("Alex Rivera", "alex.rivera@techcorp.io"),
]

PROJECTS = [
    "PulseMail Gateway", "Checkout Service", "Auth Middleware", "Campus Energy Tracker",
    "Analytics Export", "Raft Consensus Lab", "Billing Ledger", "Mobile Settings UI",
    "Search Indexer", "Webhook Dispatcher", "Student Portal", "Cloud GPU Cluster",
    "API Rate Limiter", "Notification Engine", "Recommendation Pipeline", "SSO Connector",
]

COURSES = ["CS401", "CS402", "CS415", "CS428", "EE310", "MA204", "AI501", "DS309"]

DEADLINE_PHRASES = [
    "today", "tonight", "by EOD", "tomorrow", "within 24 hours",
    "this Thursday", "next Wednesday", "Dec 26", "Dec 28", "Dec 30",
]

OPENERS = [
    "Hi Aarav,", "Hello team,", "Dear Student,", "Hi there,",
    "Good morning,", "Greetings,", "Hey Aarav,", "Dear Participant,",
]

CLOSERS = [
    "Please let me know once this is handled.",
    "Appreciate your quick attention to this matter.",
    "Reach out if you need any extra context.",
    "Thank you for keeping things on track.",
    "Let us coordinate if any blockers come up.",
    "Kindly confirm receipt when you get a chance.",
    "We will review the status at our next check-in.",
    "Thanks in advance for your cooperation.",
]

EXTRA_DETAILS = [
    "Logs from the morning batch showed intermittent spikes across two availability zones.",
    "Our quarterly audit checklist requires documented sign-off before the freeze window.",
    "Several downstream services depend on this configuration staying backward-compatible.",
    "The student committee asked for updated slides and a short architecture summary.",
    "Please double-check that all environment secrets and callback URLs are up to date.",
    "We have attached the preliminary metrics spreadsheet for your quick reference.",
    "Make sure to include a brief summary of any edge cases you observed during testing.",
    "The regional team will follow up once the verification step is marked complete.",
    "Let us keep the communication thread concise so stakeholders can track decisions.",
    "Remember to verify the exact timestamp in UTC before publishing the final notice.",
    "Our compliance officer requested an explicit confirmation note in the ticket log.",
    "Feel free to loop in the on-call engineer if anything unexpected appears.",
    "Archive the previous build artifact before promoting the new candidate tag.",
    "Double-check the recipient list so external partners receive the sanitized copy.",
    "This item was flagged during yesterday's triage standup for additional visibility.",
    "Include a brief rollback plan if the migration touches production tables.",
    "Confirm whether the sandbox credentials expire at the end of this billing cycle.",
    "The review panel will score clarity, latency, and error-handling resilience.",
    "Keep a local backup of the exported CSV until the warehouse sync finishes.",
]

EXTRA_ANGLES = [
    "Team Lead: coordinate directly with QA.",
    "Budget Impact: within approved Q4 allocation.",
    "Region: US-East & EU-West clusters.",
    "Platform: Web & iOS Safari clients.",
    "Owner: Primary on-call rotation.",
    "Visibility: Shared with faculty advisors.",
    "Environment: Staging -> Production.",
    "Audit Tag: ISO-27001 readiness.",
    "Channel: #ops-triage on Slack.",
    "Format: PDF + Markdown summary.",
    "Track: Campus Innovation Showcase.",
    "SLA Tier: Standard Business Hours.",
    "Verification: Automated + Manual check.",
]

# Category x Priority target counts (Total = 320)
# Priority spread: Critical=26 (8.1%), High=58 (18.1%), Normal=144 (45.0%), Low=92 (28.8%)
PLAN: List[Tuple[str, str, int]] = [
    ("Work", "Critical", 7),
    ("Work", "High", 14),
    ("Work", "Normal", 28),
    ("Work", "Low", 11),

    ("Education", "Critical", 5),
    ("Education", "High", 12),
    ("Education", "Normal", 23),
    ("Education", "Low", 10),

    ("Finance", "Critical", 5),
    ("Finance", "High", 10),
    ("Finance", "Normal", 20),
    ("Finance", "Low", 10),

    ("Meetings", "Critical", 3),
    ("Meetings", "High", 9),
    ("Meetings", "Normal", 23),
    ("Meetings", "Low", 10),

    ("Complaints", "Critical", 5),
    ("Complaints", "High", 10),
    ("Complaints", "Normal", 18),
    ("Complaints", "Low", 7),

    ("Promotions", "Critical", 0),
    ("Promotions", "High", 0),
    ("Promotions", "Normal", 10),
    ("Promotions", "Low", 35),

    ("Personal", "Critical", 1),
    ("Personal", "High", 3),
    ("Personal", "Normal", 22),
    ("Personal", "Low", 9),
]


def normalize_subject(subj: str) -> str:
    s = subj.strip()
    while True:
        new_s = re.sub(r"^(?:re|fwd|fw)\s*:\s*", "", s, flags=re.IGNORECASE)
        new_s = re.sub(r"^\[[^\]]+\]\s*", "", new_s)
        if new_s == s:
            break
        s = new_s.strip()
    s = re.sub(r"\(Ref\s*#[^)]+\)", "", s, flags=re.IGNORECASE).strip()
    return re.sub(r"\s+", " ", s).lower()


def _make_email_content(
    idx: int,
    cat: str,
    prio: str,
    rng: random.Random,
    base_dt: datetime,
) -> Dict:
    org = ORGS[(idx * 3 + rng.randint(0, 5)) % len(ORGS)]
    org2 = ORGS[(idx * 7 + 2) % len(ORGS)]
    person_name, person_email = PEOPLE[(idx * 5 + rng.randint(0, 4)) % len(PEOPLE)]
    other_person, _ = PEOPLE[(idx * 3 + 7) % len(PEOPLE)]
    proj = PROJECTS[(idx * 2 + rng.randint(0, 3)) % len(PROJECTS)]
    course = COURSES[idx % len(COURSES)]
    dl = DEADLINE_PHRASES[(idx + rng.randint(0, 3)) % len(DEADLINE_PHRASES)]
    opener = OPENERS[idx % len(OPENERS)]
    closer = CLOSERS[(idx * 3) % len(CLOSERS)]

    ref_num = f"#{1200 + idx * 13}"
    inv_num = f"CH-{8800 + idx}"
    pr_num = f"PR #{100 + idx}"
    tkt_num = f"TKT-{4100 + idx}"
    ord_num = f"ORD-{9000 + idx}"

    expected_refs: List[str] = []
    expected_dates: List[str] = []
    label_note = f"Gold {cat}/{prio} assigned by domain definition."

    # Build distinct subject & body per (category, priority)
    if cat == "Work":
        if prio == "Critical":
            subj = f"URGENT: {proj} Production Outage & Security Rollback ({pr_num})"
            body = (
                f"{opener}\n\n"
                f"{org} monitoring detected a critical outage on {proj} affecting live traffic. "
                f"Please verify {pr_num} and rotate the exposed credentials immediately {dl}. "
                f"{other_person} from {org2} is standing by on the incident channel.\n\n{closer}\n{person_name}"
            )
            expected_refs = [pr_num]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"Action Required: {proj} Approval & Monthly Report ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"We need your engineering sign-off on {proj} for {org} and the monthly velocity report {dl}. "
                f"Reference {ref_num} tracks the deployment checklist prepared by {other_person}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"Code Review Request: {proj} Refactor ({pr_num})"
            body = (
                f"{opener}\n\n"
                f"{other_person} opened {pr_num} to clean up logging and unit tests in {proj} for {org}. "
                f"Please review the diff when you have a window {dl}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [pr_num]
            expected_dates = [dl]
        else:
            subj = f"Weekly Engineering Notes: {proj} Maintenance Window ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"Informational update from {org}: routine index compaction for {proj} is logged under {ref_num}. "
                f"No action is needed from your side.\n\nRegards,\n{person_name}"
            )
            expected_refs = [ref_num]

    elif cat == "Education":
        if prio == "Critical":
            subj = f"FINAL DEADLINE: {course} Capstone Submission Due {dl}"
            body = (
                f"{opener}\n\n"
                f"Your {course} capstone report and repository link for {proj} must be uploaded to the {org} LMS {dl}. "
                f"Late submissions incur an automatic penalty.\n\nProf. {person_name.replace('Prof. ', '')}"
            )
            expected_refs = [course]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"{course} Exam Hall Ticket & Transcript Verification"
            body = (
                f"{opener}\n\n"
                f"Please confirm your {course} lab rubric and upload signed supervisor forms for {org} {dl}. "
                f"Contact {other_person} if any grade entry looks off.\n\n{closer}\n{person_name}"
            )
            expected_refs = [course]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"{course} Syllabus Update & Office Hours ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"We posted updated reading notes for {course} under reference {ref_num} at {org}. "
                f"Office hours with {other_person} are open {dl}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [course, ref_num]
            expected_dates = [dl]
        else:
            subj = f"Campus Coding Club Workshop #{idx}: {proj} ({course})"
            body = (
                f"{opener}\n\n"
                f"Join our optional weekend session #{idx} at {org} exploring {proj} concepts from {course}. "
                f"Hosted by {other_person}; snacks and starter templates are provided.\n\nBest,\n{person_name}"
            )
            expected_refs = [course]

    elif cat == "Finance":
        if prio == "Critical":
            subj = f"FINAL NOTICE: Overdue Tuition & Fraud Alert ({inv_num})"
            body = (
                f"{opener}\n\n"
                f"{org} flagged an overdue balance and suspicious card activity on invoice {inv_num}. "
                f"Please verify and settle the payment immediately {dl} to avoid account suspension.\n\nBilling Security\n{person_name}"
            )
            expected_refs = [inv_num]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"Payment Reminder: Invoice {inv_num} Due {dl}"
            body = (
                f"{opener}\n\n"
                f"Your cloud and lab hosting invoice {inv_num} from {org} is due {dl}. "
                f"Please review the billing method with {other_person} to prevent service interruption.\n\n{closer}\n{person_name}"
            )
            expected_refs = [inv_num]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"Monthly Bank Statement & Reimbursement ({inv_num})"
            body = (
                f"{opener}\n\n"
                f"{org} has processed your travel reimbursement claim {inv_num}. "
                f"Your updated statement will be available {dl}.\n\nRegards,\n{person_name}"
            )
            expected_refs = [inv_num]
            expected_dates = [dl]
        else:
            subj = f"Annual Tax Summary & Financial Digest ({inv_num})"
            body = (
                f"{opener}\n\n"
                f"Here is your informational year-end financial summary from {org} (statement {inv_num}). "
                f"No payment action is required.\n\n{person_name}"
            )
            expected_refs = [inv_num]

    elif cat == "Meetings":
        if prio == "Critical":
            subj = f"URGENT Meeting Invite: Emergency {proj} Bridge Call {dl}"
            body = (
                f"{opener}\n\n"
                f"Please join an emergency Zoom escalation call with {org} regarding {proj} {dl}. "
                f"Attendance is mandatory; {other_person} will share logs under {tkt_num}.\n\n{person_name}"
            )
            expected_refs = [tkt_num]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"Board Review Rescheduled ({tkt_num}): {proj} Architecture Sync"
            body = (
                f"{opener}\n\n"
                f"Our architecture review meeting with {org} ({tkt_num}) has moved to {dl}. "
                f"Please confirm your attendance and upload your slide deck beforehand.\n\n{closer}\n{person_name}"
            )
            expected_refs = [tkt_num]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"Calendar Invite: Sprint Retro & 1:1 Sync ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"You are invited to a team sync for {proj} with {other_person} at {org} scheduled for {dl}. "
                f"Agenda items are tracked in {ref_num}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
        else:
            subj = f"Optional Town Hall Q&A Recording & Invite ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"Optional monthly town hall at {org} (calendar ref {ref_num}). "
                f"A recording link will be posted afterward if you cannot attend.\n\nBest,\n{person_name}"
            )
            expected_refs = [ref_num]

    elif cat == "Complaints":
        if prio == "Critical":
            subj = f"ESCALATED COMPLAINT: {proj} Crashed Before Demo ({tkt_num})"
            body = (
                f"{opener}\n\n"
                f"This is unacceptable: {org} experienced repeated 500 crashes in {proj} on {tkt_num}. "
                f"We demand an immediate hotfix {dl} or a full refund.\n\n{person_name}"
            )
            expected_refs = [tkt_num]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"Customer Complaint: Delayed {ord_num} & Ticket {tkt_num}"
            body = (
                f"{opener}\n\n"
                f"Our team at {org} has been waiting for an update on {tkt_num} and missing delivery {ord_num}. "
                f"Please investigate and respond {dl}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [tkt_num, ord_num]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"Bug Report: Export Formatting Issue ({tkt_num})"
            body = (
                f"{opener}\n\n"
                f"{other_person} at {org} reported a minor CSV export alignment issue on {proj} under {tkt_num}. "
                f"Please review when triaging {dl}.\n\n{closer}\n{person_name}"
            )
            expected_refs = [tkt_num]
            expected_dates = [dl]
        else:
            subj = f"Minor UI Feedback on Dark Mode Contrast ({tkt_num})"
            body = (
                f"{opener}\n\n"
                f"Just sharing non-urgent UI feedback from {org} (ref {tkt_num}) about secondary label contrast in {proj}. "
                f"No immediate fix needed.\n\nThanks,\n{person_name}"
            )
            expected_refs = [tkt_num]

    elif cat == "Promotions":
        if prio == "Normal":
            # Borderline promo/partner offer
            subj = f"Partner Offer: Student Cloud Credits for {proj} ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"{org} is offering verified builders $200 in cloud credits under promo code {ref_num}. "
                f"Claim before {dl} or unsubscribe from partner digests anytime.\n\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
            label_note = "Borderline promotional partner credit email with deadline; gold Promotions/Normal."
        else:
            subj = f"Flash Sale: {30 + (idx % 5) * 10}% Off {proj} Toolkit ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"Save big on developer tools and gear from {org}! Use coupon {ref_num} before {dl}. "
                f"Click to shop our clearance deals or unsubscribe anytime.\n\n{org} Marketing"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]

    else:  # Personal
        if prio == "Critical":
            subj = f"URGENT Family Call Needed Regarding Flight {ref_num}"
            body = (
                f"{opener}\n\n"
                f"Please call mom immediately {dl}—our family travel itinerary {ref_num} with {org} changed suddenly. "
                f"Let us know as soon as you see this.\n\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
        elif prio == "High":
            subj = f"Flight Departure Moved Up & Apartment Lease ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"{org} notified us that your flight and apartment lease paperwork ({ref_num}) need confirmation {dl}. "
                f"Please check with {other_person} tonight.\n\n{closer}\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
        elif prio == "Normal":
            subj = f"Weekend Dinner & Meetup Plan with {other_person} ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"Are we still on for dinner near {org} {dl}? "
                f"Reservation {ref_num} is under {other_person}'s name.\n\nCheers,\n{person_name}"
            )
            expected_refs = [ref_num]
            expected_dates = [dl]
        else:
            subj = f"Monthly Gym Summary & Holiday Photos ({ref_num})"
            body = (
                f"{opener}\n\n"
                f"Sharing our weekend photos and monthly fitness digest from {org} ({ref_num}). "
                f"Hope you have a relaxing break!\n\n{person_name}"
            )
            expected_refs = [ref_num]

    ts = (base_dt - timedelta(hours=idx * 2, minutes=rng.randint(0, 50))).strftime("%Y-%m-%dT%H:%M:%S")
    extra_clause = EXTRA_DETAILS[idx % len(EXTRA_DETAILS)]
    extra_clause2 = EXTRA_DETAILS[(idx * 7 + 3) % len(EXTRA_DETAILS)]
    if extra_clause2 == extra_clause:
        extra_clause2 = EXTRA_DETAILS[(idx + 1) % len(EXTRA_DETAILS)]
    angle = EXTRA_ANGLES[idx % len(EXTRA_ANGLES)]
    body = f"{body}\n\n{angle} {extra_clause} {extra_clause2}"
    return {
        "id": f"lbl_{idx:04d}",
        "thread_id": None,
        "sender_name": person_name,
        "sender_email": person_email,
        "subject": subj,
        "body": body,
        "received_at": ts,
        "gold_category": cat,
        "gold_priority": prio,
        "expected_references": expected_refs,
        "expected_dates": expected_dates,
        "label_note": label_note,
    }


def generate_dataset() -> List[Dict]:
    rng = random.Random(2026)
    base_dt = datetime(2026, 12, 23, 9, 0, 0)
    records: List[Dict] = []

    idx = 1
    for cat, prio, count in PLAN:
        for _ in range(count):
            rec = _make_email_content(idx, cat, prio, rng, base_dt)
            records.append(rec)
            idx += 1

    # Convert ~15% (48 records across 16 threads of 3 messages) into multi-message threads
    # Group consecutive same-category emails into threads with quoted replies ("On ... wrote:")
    by_cat: Dict[str, List[Dict]] = {}
    for r in records:
        by_cat.setdefault(r["gold_category"], []).append(r)

    thread_counter = 1
    for cat in ["Work", "Education", "Finance", "Meetings", "Complaints", "Personal"]:
        pool = by_cat[cat]
        # Make 2-3 threads of 3 messages each per category (~16 threads = 48 emails = 15%)
        n_threads = 3 if cat in ("Work", "Education", "Meetings", "Complaints") else 2
        for t in range(n_threads):
            start = t * 3
            if start + 2 >= len(pool):
                break
            tid = f"thread_{thread_counter:03d}"
            thread_counter += 1
            root = pool[start]
            root["thread_id"] = tid
            base_subj = root["subject"]
            for step, msg in enumerate(pool[start + 1 : start + 3], start=1):
                msg["thread_id"] = tid
                prefix = "Re: " if step == 1 else "Fwd: "
                msg["subject"] = f"{prefix}{base_subj}"
                prev_msg = pool[start + step - 1]
                msg["body"] = (
                    f"{msg['body']}\n\n"
                    f"On {prev_msg['received_at']}, {prev_msg['sender_name']} <{prev_msg['sender_email']}> wrote:\n"
                    f"> {prev_msg['body'].splitlines()[0]}"
                )
                msg["label_note"] = f"Multi-message thread {tid} message {step + 1}."

    return records


def verify_uniqueness(records: List[Dict]) -> None:
    seen_subjects: Dict[str, str] = {}
    for r in records:
        if r["thread_id"] is not None:
            continue
        ns = normalize_subject(r["subject"])
        if ns in seen_subjects:
            raise AssertionError(f"Duplicate normalized subject: {ns} ({r['id']} vs {seen_subjects[ns]})")
        seen_subjects[ns] = r["id"]

    # Check pairwise body similarity for different thread_ids
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            if a["thread_id"] and a["thread_id"] == b["thread_id"]:
                continue
            # Quick length/token filter before exact SequenceMatcher
            ratio = difflib.SequenceMatcher(None, a["body"], b["body"]).ratio()
            if ratio > 0.8:
                raise AssertionError(
                    f"High body similarity {ratio:.3f} between {a['id']} and {b['id']}"
                )


def main():
    records = generate_dataset()
    verify_uniqueness(records)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} labelled emails to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
