import re
from typing import Dict, List, Optional

from .config_loader import load_routing_rules


def format_deadline_phrase(raw_deadline: str) -> str:
    """
    Build clean deadline phrases like 'due by EOD', 'due within 24 hours', 'due tonight',
    and NEVER output 'before by', 'before within', or 'before before'.
    """
    if not raw_deadline:
        return ""
    dl = raw_deadline.strip()
    # Strip any leading "due", "before", "by", "until", "on" so we normalize cleanly
    core = re.sub(r"^(?:due\s+|before\s+|by\s+|until\s+|on\s+)+", "", dl, flags=re.IGNORECASE).strip()
    lower_core = core.lower()
    if lower_core in ("eod", "end of day"):
        return "due by EOD"
    if lower_core.startswith("within "):
        return f"due {core}"
    if lower_core in ("today", "tonight", "tomorrow"):
        return f"due {lower_core}"
    if lower_core.startswith("this ") or lower_core.startswith("next "):
        return f"due {core}"
    return f"due by {core}"


def _infer_department_and_workflow(
    category: str,
    priority: str,
    text: str,
    actions: List[Dict],
) -> Dict:
    tl = (text or "").lower()

    if any(w in tl for w in ("interview", "recruiting", "onboarding", "ppo", "placement", "hiring", "hr ")):
        return {
            "department": "Human Resources",
            "responsible_role": "Talent Acquisition & HR Coordinator",
            "recommended_workflow": "Candidate Interview & HR Coordination Workflow",
        }
    if any(w in tl for w in ("legal", "lease", "contract", "compliance", "audit", "terms", "nda")):
        return {
            "department": "Legal",
            "responsible_role": "Legal & Compliance Reviewer",
            "recommended_workflow": "Contract & Compliance Review Workflow",
        }
    if any(w in tl for w in ("outage", "server", "504", "500", "api", "credential", "rotate", "security", "bug", "pull request", "pr #")):
        return {
            "department": "IT Support",
            "responsible_role": "Site Reliability & IT Security Lead",
            "recommended_workflow": "Incident Triage & Security Remediation Workflow" if priority in ("Critical", "High") else "Engineering & IT Ticket Workflow",
        }
    if category == "Finance" or any(w in tl for w in ("invoice", "tuition", "payment", "reimbursement", "credit card", "transaction", "tax")):
        return {
            "department": "Finance",
            "responsible_role": "Billing & Treasury Operations Team",
            "recommended_workflow": "Fraud Verification & Payment Authorization Workflow" if priority == "Critical" else "Accounts Payable & Billing Workflow",
        }
    if category == "Complaints" or any(w in tl for w in ("complaint", "refund", "unsatisfied", "delayed delivery", "ticket")):
        return {
            "department": "Customer Support",
            "responsible_role": "Customer Escalation Lead",
            "recommended_workflow": "P1 Customer Escalation & SLA Recovery Workflow" if priority == "Critical" else "Customer Support Triage Workflow",
        }
    if category == "Promotions" or any(w in tl for w in ("sale", "discount", "offer", "deal", "partner", "coupon")):
        return {
            "department": "Sales",
            "responsible_role": "Sales & Partnerships Desk",
            "recommended_workflow": "Vendor Offer & Digest Filtering Workflow",
        }
    if category == "Education" or any(w in tl for w in ("dean", "registrar", "assignment", "exam", "course", "campus", "library")):
        return {
            "department": "Administration",
            "responsible_role": "Academic & Campus Administration Office",
            "recommended_workflow": "Academic Deliverable & Deadline Tracking Workflow",
        }
    if category == "Meetings" or any(w in tl for w in ("board", "director", "vp ", "executive", "approval", "monthly engineering")):
        return {
            "department": "Management",
            "responsible_role": "Engineering & Operations Management",
            "recommended_workflow": "Executive Review & Scheduling Workflow",
        }

    return {
        "department": "Administration",
        "responsible_role": "Operations Coordinator",
        "recommended_workflow": "Standard Inbox Triage Workflow",
    }


def get_routing_decision(
    category: str,
    priority: str,
    text: str = "",
    actions: Optional[List[Dict]] = None,
) -> Dict:
    rules = load_routing_rules()
    cat_rules = rules.get(category, {})
    rule = cat_rules.get(priority) or {
        "queue": f"{category} Triage Queue",
        "department": category,
        "sla_hours": 24 if priority in ("Normal", "Low") else 4,
    }
    inferred = _infer_department_and_workflow(category, priority, text, actions or [])
    dept = inferred["department"]
    return {
        "queue": rule["queue"],
        "department": dept,
        "responsible_role": inferred["responsible_role"],
        "recommended_workflow": inferred["recommended_workflow"],
        "sla_hours": int(rule["sla_hours"]),
        "requires_human_approval": True,
        "reason": f"Recommended {dept} ({inferred['responsible_role']}) via {inferred['recommended_workflow']} with a {rule['sla_hours']}h SLA based on {category}/{priority} signals.",
    }


def build_next_steps(
    category: str,
    priority: str,
    deadlines: List[str],
    actions: List[Dict],
    references: List[Dict],
) -> List[str]:
    steps: List[str] = []
    dl_phrase = format_deadline_phrase(deadlines[0]) if deadlines else ""
    ref_text = f" (referencing {references[0]['text']})" if references else ""

    if actions:
        for act in actions[:2]:
            verb = act.get("verb", "review").capitalize()
            obj = act.get("object", "the requested item").strip()
            act_due = format_deadline_phrase(act["due"]) if act.get("due") else dl_phrase
            due_suffix = f" ({act_due})" if act_due else ""
            steps.append(f"{verb} {obj}{due_suffix}.")
    else:
        if priority == "Critical":
            if category == "Finance":
                steps.append(f"Verify billing details immediately and authorize payment{ref_text}{(' ' + dl_phrase) if dl_phrase else ''}.")
            elif category == "Complaints":
                steps.append(f"Escalate this issue to the P1 support lead{ref_text} and acknowledge receipt within 15 minutes.")
            elif category == "Meetings":
                steps.append(f"Confirm attendance and join the scheduled call{(' ' + dl_phrase) if dl_phrase else ''}.")
            elif category == "Education":
                steps.append(f"Prioritize this academic deliverable{ref_text} and complete submission{(' ' + dl_phrase) if dl_phrase else ''}.")
            else:
                steps.append(f"Acknowledge receipt immediately and resolve the primary request{ref_text}{(' ' + dl_phrase) if dl_phrase else ''}.")
        elif priority == "High":
            steps.append(f"Schedule focused review time today to complete the request{ref_text}{(' ' + dl_phrase) if dl_phrase else ''}.")
        elif priority == "Normal":
            steps.append(f"Queue this item for your next inbox batch window{(' ' + dl_phrase) if dl_phrase else ''}.")
        else:
            steps.append("Archive or skim during your weekly digest review; no immediate action is required.")

    routing = get_routing_decision(category, priority)
    steps.append(f"Track under {routing['queue']} with a {routing['sla_hours']}-hour SLA.")
    return steps
