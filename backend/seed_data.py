import json
import random
from datetime import datetime, timedelta
from typing import List, Dict

from .database import get_db
from .nlp_engine import engine

BASE_EMAILS: List[Dict] = [
    # 1. Urgent meeting invitations
    {
        "sender_name": "Dr. Kavita Rao (HOD)",
        "sender_email": "hod.cse@campus.edu",
        "subject": "URGENT: Emergency Hackathon Jury & Demo Readiness Meeting Today at 4:00 PM",
        "body": "Dear Team Leads,\n\nPlease join an urgent meeting today at 4:00 PM in Seminar Hall B (or via the emergency Zoom link). All finalists must confirm their live demo architecture before 3:30 PM today. Attendance is mandatory.\n\nRegards,\nDr. Kavita Rao",
    },
    {
        "sender_name": "Vikram Mehta (VP Engineering)",
        "sender_email": "vikram.mehta@techcorp.io",
        "subject": "Urgent Client Escalation Call in 45 Minutes - Production API Latency",
        "body": "Hi Aarav,\n\nEnterprise client FinServe reported 504 timeouts on the checkout gateway. We have scheduled an emergency bridge call today at 2:30 PM. Please join immediately and prepare the latest APM latency logs.\n\nBest,\nVikram",
    },
    {
        "sender_name": "Sarah Jenkins",
        "sender_email": "sarah.jenkins@acmecloud.com",
        "subject": "Board Review Meeting Rescheduled to Tomorrow 10:00 AM",
        "body": "Hello,\n\nDue to executive travel, our Q4 architecture review meeting has been moved to tomorrow at 10:00 AM. Please confirm your attendance by EOD and upload your updated slide deck.\n\nThanks,\nSarah",
    },
    {
        "sender_name": "Rohan Verma",
        "sender_email": "rohan.verma@campus.edu",
        "subject": "Hackathon Team Sync - Final Pitch Rehearsal",
        "body": "Hey team,\n\nLet's meet on Google Meet this Thursday at 6:00 PM to rehearse our 5-minute hackathon pitch and test the live backend demo. Please RSVP so I can lock the slot.\n\nCheers,\nRohan",
    },
    {
        "sender_name": "HR Onboarding Team",
        "sender_email": "onboarding@globaltech.com",
        "subject": "Weekly Town Hall & Engineering Q&A Invitation",
        "body": "Hi everyone,\n\nYou are invited to our monthly Town Hall next Wednesday at 3:00 PM. Attendance is optional, and a recording link will be shared afterward.\n\nBest,\nHR Team",
    },

    # 2. Assignment submission deadlines
    {
        "sender_name": "Prof. Arvind Nair",
        "sender_email": "arvind.nair@campus.edu",
        "subject": "CRITICAL: CS402 Machine Learning Capstone Submission Deadline Tonight 11:59 PM",
        "body": "Dear Students,\n\nThis is a final reminder that your CS402 Machine Learning Capstone report and GitHub repository link must be submitted on the LMS portal before tonight 11:59 PM. Late submissions will incur a 25% penalty. Please verify your PDF upload.\n\nProf. Arvind Nair",
    },
    {
        "sender_name": "Prof. Meera Iyer",
        "sender_email": "meera.iyer@campus.edu",
        "subject": "Distributed Systems Lab 4 Assignment Due Dec 26",
        "body": "Hello class,\n\nPlease complete and upload Lab 4 (Raft consensus simulation) by Dec 26, 2026 before 5:00 PM. Make sure to include unit test screenshots in your submission.\n\nRegards,\nProf. Meera Iyer",
    },
    {
        "sender_name": "Academic Office",
        "sender_email": "academics@campus.edu",
        "subject": "Final Semester Project Viva Schedule & Rubric Released",
        "body": "Dear Final Year Students,\n\nThe project viva schedule has been published. Please check your assigned slot and submit your signed supervisor approval form by Dec 29, 2026.\n\nAcademic Office",
    },
    {
        "sender_name": "Campus Library",
        "sender_email": "library@campus.edu",
        "subject": "Library Book Return Reminder - Due in 3 Days",
        "body": "Hello Aarav,\n\nThe book 'Designing Data-Intensive Applications' is due for return on Dec 27, 2026. Please return or renew it online to avoid a daily fine.\n\nCampus Library",
    },

    # 3. Payment reminders
    {
        "sender_name": "University Finance Office",
        "sender_email": "billing@campus.edu",
        "subject": "FINAL NOTICE: Overdue Semester Tuition Balance - Account Suspension Risk",
        "body": "Dear Student,\n\nYour semester lab and tuition balance of $450 is overdue. Please complete payment immediately within 24 hours to avoid portal suspension and exam hall-ticket hold.\n\nFinance Office",
    },
    {
        "sender_name": "CloudHost Billing",
        "sender_email": "billing@cloudhost.dev",
        "subject": "Payment Reminder: Invoice #CH-8842 Due in 2 Days",
        "body": "Hi Aarav,\n\nYour monthly cloud GPU & database hosting invoice #CH-8842 ($38.00) is due on Dec 25, 2026. Please review your payment method to prevent service interruption.\n\nCloudHost Billing",
    },
    {
        "sender_name": "SecureBank Alerts",
        "sender_email": "security@securebank.com",
        "subject": "CRITICAL: Suspicious Card Transaction Alert - Verify Immediately",
        "body": "Alert: An international transaction of $899.00 was attempted on your debit card ending in 4412. If this was not you, please verify and lock your card immediately.\n\nSecureBank Fraud Team",
    },
    {
        "sender_name": "Apex Credit Card",
        "sender_email": "statements@apexbank.com",
        "subject": "Your Monthly Credit Card Statement is Ready",
        "body": "Hello Aarav,\n\nYour December credit card statement is now available in online banking. Minimum payment of $45 is due by Jan 10, 2027.\n\nThank you for banking with us.",
    },
    {
        "sender_name": "Campus Reimbursement Desk",
        "sender_email": "finance@campus.edu",
        "subject": "Hackathon Travel Reimbursement Approved ($120.00)",
        "body": "Hi Aarav,\n\nYour travel reimbursement claim #TR-204 has been approved and will be credited to your bank account within 3 business days.\n\nFinance Desk",
    },

    # 4. Customer complaints
    {
        "sender_name": "Elena Rostova (Enterprise Client)",
        "sender_email": "elena@fintechglobal.com",
        "subject": "ESCALATED COMPLAINT: Data Export Crashed Before Board Demo - Need Immediate Fix",
        "body": "Hi Support,\n\nThis is unacceptable. Our analytics export crashed with Error 500 twice today right before our board presentation. We are requesting an immediate hotfix today and a call with engineering leadership, or we will escalate for a full refund.\n\nElena Rostova",
    },
    {
        "sender_name": "Marcus Chen",
        "sender_email": "marcus.chen@retailplus.io",
        "subject": "Customer Complaint: Delayed Webhook Delivery & Missing Order #9921",
        "body": "Hello,\n\nOur team has been waiting 48 hours for a resolution on ticket #4410. Webhook events for order #9921 are still missing. Please investigate and respond by tomorrow.\n\nMarcus Chen",
    },
    {
        "sender_name": "Priya Nair",
        "sender_email": "priya.nair@userhub.org",
        "subject": "Bug Report: Dark Mode Contrast Issue on Mobile Settings",
        "body": "Hi team,\n\nWhen viewing the settings page on iOS Safari in dark mode, the secondary label text is slightly faint. Not urgent, just wanted to share feedback for your next release.\n\nThanks,\nPriya",
    },
    {
        "sender_name": "Daniel Brooks",
        "sender_email": "d.brooks@clientmail.com",
        "subject": "Complaint Regarding Slow Support Response Time",
        "body": "Hello,\n\nI submitted a billing question 4 days ago and haven't received a follow-up. Please review ticket #3102 and confirm when someone can assist.\n\nDaniel",
    },

    # 5. Job interview invitations
    {
        "sender_name": "Ananya Kapoor (Tech Recruiting)",
        "sender_email": "recruiting@novatech.ai",
        "subject": "Job Interview Invitation: AI Software Engineer Intern - Confirm Slot by Tomorrow",
        "body": "Hi Aarav,\n\nCongratulations! We reviewed your portfolio and would love to invite you for a technical interview for the AI Software Engineer Intern role. Please confirm your preferred time slot (Dec 26 at 11:00 AM or 3:00 PM) by tomorrow EOD.\n\nBest,\nAnanya Kapoor\nNovaTech AI Recruiting",
    },
    {
        "sender_name": "HR Talent Acquisition",
        "sender_email": "hr@vertexsystems.com",
        "subject": "Final Round System Design Interview Scheduled - Dec 28, 2026",
        "body": "Dear Aarav,\n\nYour final round system design interview with our Principal Architect is scheduled for Dec 28, 2026 at 2:00 PM. Please prepare a 10-minute walkthrough of your recent full-stack project and confirm receipt.\n\nRegards,\nVertex HR",
    },
    {
        "sender_name": "Campus Placement Cell",
        "sender_email": "placements@campus.edu",
        "subject": "Pre-Placement Offer (PPO) Document Verification Required",
        "body": "Dear Candidate,\n\nPlease upload your updated resume and semester transcripts to the placement portal before Dec 25, 2026 at 5:00 PM to remain eligible for upcoming interviews.\n\nPlacement Cell",
    },

    # 6. Promotional emails
    {
        "sender_name": "DevTools Pro",
        "sender_email": "offers@devtoolspro.io",
        "subject": "Flash Sale: 70% OFF Annual Pro Plan - Ends Midnight!",
        "body": "Hey developer! Upgrade to DevTools Pro today and save 70% on your annual subscription. Offer expires soon. Click here to claim your deal or unsubscribe anytime.",
    },
    {
        "sender_name": "CloudCampus Deals",
        "sender_email": "promo@cloudcampus.net",
        "subject": "Exclusive Student Discount: $200 Free Cloud Credits Inside",
        "body": "Unlock $200 in free GPU and cloud hosting credits with your student email. Limited time promotion for college builders. Unsubscribe from promotional emails.",
    },
    {
        "sender_name": "DesignWeekly Newsletter",
        "sender_email": "newsletter@designweekly.co",
        "subject": "Top 10 UI/UX Trends for 2027 + Free Figma Kit",
        "body": "Welcome to this week's DesignWeekly digest! Explore clean dashboard layouts, dark mode palettes, and download our free Figma icon kit.",
    },
    {
        "sender_name": "GadgetStore",
        "sender_email": "deals@gadgetstore.com",
        "subject": "Year-End Clearance Sale: Up to 50% Off Mechanical Keyboards",
        "body": "Shop our year-end clearance sale! Save up to 50% on wireless mechanical keyboards and USB-C hubs while supplies last.",
    },

    # 7. Project approval requests
    {
        "sender_name": "Neha Kulkarni (Product Lead)",
        "sender_email": "neha.k@innovate.io",
        "subject": "URGENT: Project Approval Request for Production Release v2.4 Today",
        "body": "Hi Aarav,\n\nQA sign-off is complete for Release v2.4. Please review the release checklist and grant your final deployment approval today before 5:00 PM so we can ship before the holiday freeze.\n\nThanks,\nNeha",
    },
    {
        "sender_name": "Siddharth Joshi",
        "sender_email": "siddharth@campus.edu",
        "subject": "Project Proposal Approval Request: Smart Campus Energy Tracker",
        "body": "Hi Aarav,\n\nI have shared the budget and architecture proposal for our Smart Campus Energy Tracker. Please review and approve the hardware purchase list by Dec 27, 2026.\n\nBest,\nSiddharth",
    },
    {
        "sender_name": "IT Security Operations",
        "sender_email": "security@techcorp.io",
        "subject": "CRITICAL: Production Access Key Rotation Required Immediately",
        "body": "Security Notice: An API key used in staging was flagged in a public commit. Please rotate all service credentials immediately and confirm completion within 2 hours.\n\nIT Security",
    },

    # 8. Important college announcements
    {
        "sender_name": "Dean of Student Affairs",
        "sender_email": "dean@campus.edu",
        "subject": "Important College Announcement: Winter Hackathon Guidelines & Venue Map",
        "body": "Dear Participants,\n\nWelcome to the Annual College Hackathon! Please note that team check-in opens tomorrow at 8:30 AM in the Main Auditorium. Bring your student ID cards and review the judging criteria attached.\n\nBest wishes,\nDean of Student Affairs",
    },
    {
        "sender_name": "Registrar Office",
        "sender_email": "registrar@campus.edu",
        "subject": "Spring 2027 Course Registration Opens Dec 30",
        "body": "Dear Students,\n\nCourse registration for Spring 2027 opens on Dec 30, 2026 at 9:00 AM. Ensure all prerequisite holds are cleared beforehand.\n\nRegistrar Office",
    },
    {
        "sender_name": "Campus Robotics Club",
        "sender_email": "robotics@campus.edu",
        "subject": "Weekend Hardware Prototyping Workshop - Open to All",
        "body": "Hey makers! Join our casual weekend workshop on ESP32 sensors this Saturday at 4:00 PM in Lab 204. Pizza and components provided!",
    },

    # 9. General personal emails
    {
        "sender_name": "Mom",
        "sender_email": "anita.sharma@gmail.com",
        "subject": "Flight Ticket & Dinner Plan for Saturday",
        "body": "Hi Aarav,\n\nHope your hackathon prep is going great! Just checking if we are still on for family dinner this Saturday evening at 7:30 PM? Let me know when you're free.\n\nLove,\nMom",
    },
    {
        "sender_name": "Karan Malhotra",
        "sender_email": "karan.m@gmail.com",
        "subject": "URGENT: Flight Departure Moved Up by 3 Hours Tomorrow!",
        "body": "Bro, check your airline app! Our morning flight tomorrow got rescheduled to 6:15 AM instead of 9:15 AM. Please confirm you saw this and pack tonight!\n\nKaran",
    },
    {
        "sender_name": "GreenView Apartments",
        "sender_email": "leasing@greenviewapts.com",
        "subject": "Apartment Lease Renewal Reminder - Respond by Dec 31",
        "body": "Dear Resident,\n\nYour current apartment lease expires next month. Please confirm whether you wish to renew for 12 months by Dec 31, 2026.\n\nGreenView Management",
    },
    {
        "sender_name": "FitZone Gym",
        "sender_email": "hello@fitzone.club",
        "subject": "Your Monthly Fitness Summary & Holiday Hours",
        "body": "Hi Aarav, you completed 14 workouts this month! Check out our updated holiday hours for next week.",
    },

    # 10. Monthly report submissions
    {
        "sender_name": "Director of Operations",
        "sender_email": "director.ops@techcorp.io",
        "subject": "Monthly Engineering & KPI Report Submission Due Tomorrow 5:00 PM",
        "body": "Hi Team Leads,\n\nPlease submit your December monthly engineering velocity, uptime, and incident summary report by tomorrow at 5:00 PM. Finance needs these numbers for the quarterly board packet.\n\nBest,\nOperations",
    },
    {
        "sender_name": "Research Lab Coordinator",
        "sender_email": "lab.coord@campus.edu",
        "subject": "Monthly Research Progress Report - Submit Before Dec 28",
        "body": "Dear Research Assistants,\n\nKindly upload your monthly NLP experiment progress report to the shared drive before Dec 28, 2026.\n\nThanks,\nLab Coordinator",
    },
    {
        "sender_name": "GitHub Notifications",
        "sender_email": "notifications@github.com",
        "subject": "Code Review Requested: PR #142 Refactor Auth Middleware",
        "body": "Maya requested your review on pull request #142 in email-intelligence-platform. Please review when you have a moment.",
    },
    {
        "sender_name": "AWS Cost Explorer",
        "sender_email": "no-reply@aws.amazon.com",
        "subject": "Weekly Cloud Usage Digest - Within Budget",
        "body": "Your current monthly cloud spend is $24.10, which is well within your $50.00 budget threshold. No action needed.",
    },
    {
        "sender_name": "Dr. Suresh Patel",
        "sender_email": "suresh.patel@campus.edu",
        "subject": "Scholarship Recommendation Letter Draft Ready for Review",
        "body": "Hi Aarav,\n\nI have drafted your graduate scholarship recommendation letter. Please review the attached details and confirm if anything needs updating by Friday.\n\nBest,\nDr. Patel",
    },
]

# Templates to scale cleanly to 320+ realistic emails
VARIATION_PREFIXES = [
    ("Re: ", 0),
    ("Fwd: ", 0),
    ("[Follow-up] ", 0),
    ("[Action Needed] ", 1),
    ("[Update] ", 0),
]

DEPARTMENTS_AND_SENDERS = [
    ("Alex Rivera", "alex.rivera@techcorp.io"),
    ("Sneha Gupta", "sneha.gupta@campus.edu"),
    ("David Kim", "david.kim@clienthub.com"),
    ("Fatima Ali", "fatima.ali@finops.org"),
    ("Prof. R. Krishnan", "r.krishnan@campus.edu"),
    ("Nisha Verma", "nisha.verma@hrconnect.io"),
    ("CloudBilling", "billing@cloudstack.dev"),
    ("Marketing Digest", "deals@saasweekly.io"),
    ("DevOps Alerts", "alerts@infra-monitor.io"),
    ("Campus Events", "events@campus.edu"),
]


def seed_database(force_reset: bool = False):
    with get_db() as conn:
        cursor = conn.cursor()
        count = cursor.execute("SELECT COUNT(*) FROM emails").fetchone()[0]
        if count >= 300 and not force_reset:
            return

        if force_reset:
            cursor.execute("DELETE FROM suggested_actions")
            cursor.execute("DELETE FROM tasks")
            cursor.execute("DELETE FROM notifications")
            cursor.execute("DELETE FROM activity_logs")
            cursor.execute("DELETE FROM emails")

        rng = random.Random(42)
        now = datetime(2026, 12, 23, 9, 0, 0)

        emails_to_insert: List[Dict] = []

        # First add the 40+ curated realistic emails (most recent)
        for idx, item in enumerate(BASE_EMAILS):
            ts = now - timedelta(hours=idx * 3, minutes=rng.randint(0, 55))
            emails_to_insert.append({
                "sender_name": item["sender_name"],
                "sender_email": item["sender_email"],
                "subject": item["subject"],
                "body": item["body"],
                "received_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "is_read": 1 if idx > 14 and rng.random() < 0.55 else 0,
                "is_starred": 1 if idx in (0, 1, 5, 9, 14, 18, 25, 28) else 0,
            })

        # Generate realistic variations to reach 325 total emails
        target_total = 325
        i = 0
        while len(emails_to_insert) < target_total:
            base = BASE_EMAILS[i % len(BASE_EMAILS)]
            prefix, _ = VARIATION_PREFIXES[i % len(VARIATION_PREFIXES)]
            alt_sender, alt_email = DEPARTMENTS_AND_SENDERS[(i + rng.randint(0, 4)) % len(DEPARTMENTS_AND_SENDERS)]
            ticket_num = 1000 + i
            day_offset = rng.randint(1, 28)
            hour_offset = rng.randint(0, 23)
            ts = now - timedelta(days=day_offset, hours=hour_offset, minutes=rng.randint(0, 59))

            # Keep VIP sender for critical/high templates half the time so priority distribution is realistic
            use_base_sender = rng.random() < 0.45
            s_name = base["sender_name"] if use_base_sender else alt_sender
            s_email = base["sender_email"] if use_base_sender else alt_email

            subj = f"{prefix}{base['subject']} (Ref #{ticket_num})"
            body = f"{base['body']}\n\nReference ID: #{ticket_num}"

            emails_to_insert.append({
                "sender_name": s_name,
                "sender_email": s_email,
                "subject": subj,
                "body": body,
                "received_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "is_read": 1 if rng.random() < 0.65 else 0,
                "is_starred": 1 if rng.random() < 0.12 else 0,
            })
            i += 1

        tasks_batch = []
        actions_batch = []
        notif_batch = []

        for idx, em in enumerate(emails_to_insert):
            analysis = engine.analyze(
                subject=em["subject"],
                body=em["body"],
                sender_name=em["sender_name"],
                sender_email=em["sender_email"],
            )
            cursor.execute(
                """
                INSERT INTO emails (
                    sender_name, sender_email, subject, body, received_at,
                    category, priority, original_priority, urgency_score,
                    keywords, deadlines, action_items, recommended_action,
                    explanation, suggested_reply, is_read, is_starred, priority_overridden
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    em["sender_name"],
                    em["sender_email"],
                    em["subject"],
                    em["body"],
                    em["received_at"],
                    analysis["category"],
                    analysis["priority"],
                    analysis["priority"],
                    analysis["urgency_score"],
                    json.dumps(analysis["keywords"]),
                    json.dumps(analysis["deadlines"]),
                    json.dumps(analysis["action_items"]),
                    analysis["recommended_next_action"],
                    analysis["explanation"],
                    analysis["suggested_reply"],
                    em["is_read"],
                    em["is_starred"],
                ),
            )
            email_id = cursor.lastrowid

            # Create tasks & suggested actions for the curated recent emails + selected high-priority ones
            if idx < 45 and analysis["priority"] in ("Critical", "High", "Normal") and analysis["category"] != "Promotions":
                task_title = (
                    analysis["action_items"][0]
                    if analysis["action_items"]
                    else f"Follow up on: {em['subject'][:65]}"
                )
                deadline_val = analysis["deadlines"][0] if analysis["deadlines"] else "This Week"
                is_completed = idx > 22 and rng.random() < 0.4
                status_val = "Completed" if is_completed else "Pending"
                completed_at = (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S") if is_completed else None
                reminder = f"Remind 2 hours before {deadline_val}" if analysis["deadlines"] else "Daily morning digest reminder"

                tasks_batch.append((
                    email_id, task_title[:140], deadline_val, analysis["priority"],
                    status_val, reminder, em["received_at"], completed_at
                ))

                if idx < 18:
                    action_type = "Send Reply" if analysis["category"] != "Meetings" else "RSVP & Calendar Block"
                    actions_batch.append((
                        email_id,
                        action_type,
                        f"{action_type}: {em['subject'][:55]}",
                        analysis["recommended_next_action"],
                        analysis["suggested_reply"],
                        "Pending",
                        em["received_at"],
                    ))

            if idx < 12 and analysis["priority"] == "Critical":
                notif_batch.append((
                    f"Critical Email: {em['sender_name']}",
                    em["subject"][:100],
                    "critical",
                    0,
                    email_id,
                    em["received_at"],
                ))

        cursor.executemany(
            """
            INSERT INTO tasks (email_id, title, deadline, priority, status, reminder_suggested, created_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tasks_batch,
        )

        cursor.executemany(
            """
            INSERT INTO suggested_actions (email_id, action_type, title, description, draft_content, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            actions_batch,
        )

        cursor.executemany(
            """
            INSERT INTO notifications (title, message, level, is_read, email_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            notif_batch,
        )

        cursor.execute(
            """
            INSERT INTO activity_logs (event_type, description, email_id, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                "AI_BATCH_ANALYSIS",
                f"Analyzed and indexed {len(emails_to_insert)} emails using Scikit-learn NLP & Priority Engine.",
                None,
                now.strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
