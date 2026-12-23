import re
from typing import Dict, List, Optional, Tuple

from .config_loader import load_vip_senders

URGENCY_RULES: Dict[str, int] = {
    "critical": 25,
    "urgent": 22,
    "immediately": 22,
    "asap": 20,
    "final notice": 25,
    "final deadline": 24,
    "overdue": 22,
    "suspended": 24,
    "suspension": 22,
    "outage": 25,
    "emergency": 25,
    "breach": 24,
    "unauthorized": 22,
    "escalated": 20,
    "action required": 18,
    "deadline": 15,
    "expires": 15,
    "today": 14,
    "tonight": 16,
    "eod": 15,
    "tomorrow": 12,
    "mandatory": 15,
    "reminder": 10,
    "interview": 14,
    "complaint": 14,
    "refund": 14,
    "approval": 10,
    "confirm": 8,
}

DEFAULT_THRESHOLDS = {
    "Critical": 78,
    "High": 55,
    "Normal": 30,
}


def strip_subject_prefixes(subject: str) -> str:
    s = (subject or "").strip()
    while True:
        new_s = re.sub(r"^(?:re|fwd|fw)\s*:\s*", "", s, flags=re.IGNORECASE)
        new_s = re.sub(r"^\[[^\]]+\]\s*", "", new_s)
        if new_s == s:
            break
        s = new_s.strip()
    s = re.sub(r"\(Ref\s*#[^)]+\)", "", s, flags=re.IGNORECASE).strip()
    return re.sub(r"\s+", " ", s)


def compute_urgency_breakdown(
    subject: str,
    body: str,
    sender_name: str,
    sender_email: str,
    category: str,
    deadlines: List[str],
    sensitivity: str = "Balanced",
    thresholds: Optional[Dict[str, int]] = None,
) -> Dict:
    clean_subj = strip_subject_prefixes(subject)
    # Also strip Reference ID trailer if present so prefix/ref wrappers don't alter score
    clean_body = re.sub(r"\n+Reference ID:\s*#\d+\s*$", "", body or "", flags=re.IGNORECASE)
    full_text = f"{clean_subj} {clean_body}".lower()
    sender_text = f"{sender_name or ''} {sender_email or ''}".lower()

    breakdown: List[Dict] = [
        {"rule": "Base email score", "points": 18, "evidence": f"Category: {category}"}
    ]

    # 1. Urgency keywords (cap contribution cleanly via top matches)
    matched_kws: List[Tuple[str, int]] = []
    for kw, pts in URGENCY_RULES.items():
        if re.search(rf"\b{re.escape(kw)}\b", full_text):
            matched_kws.append((kw, pts))
    matched_kws.sort(key=lambda x: -x[1])
    for kw, pts in matched_kws[:4]:
        breakdown.append({
            "rule": f"Urgency keyword: '{kw}'",
            "points": pts,
            "evidence": kw,
        })

    # 2. VIP / Department-matched sender boost (config/senders.yaml)
    vip_senders = load_vip_senders()
    for vip in vip_senders:
        pat = str(vip.get("pattern", "")).lower()
        if pat and pat in sender_text:
            vip_dept = vip.get("department", "")
            # Apply only if VIP sender or department matches category
            if vip_dept == category or pat in ("ceo@", "director", "security@", "admin@"):
                breakdown.append({
                    "rule": f"VIP / matching sender ({vip.get('role', 'VIP')})",
                    "points": int(vip.get("boost", 12)),
                    "evidence": f"{sender_name} <{sender_email}>",
                })
                break

    # 3. Deadlines
    if deadlines:
        dl_str = " ".join(deadlines).lower()
        if any(w in dl_str for w in ("today", "tonight", "eod", "hours", "minutes", "tomorrow")):
            breakdown.append({
                "rule": "Imminent deadline detected",
                "points": 24,
                "evidence": deadlines[0],
            })
        else:
            breakdown.append({
                "rule": "Upcoming deadline referenced",
                "points": 14,
                "evidence": deadlines[0],
            })

    # 4. Category, compliance/security & reducing factors
    if category == "Complaints":
        breakdown.append({
            "rule": "Complaint SLA & reputational risk",
            "points": 12,
            "evidence": "Category=Complaints",
        })
    elif category == "Promotions":
        current_sum = sum(b["points"] for b in breakdown)
        if current_sum > 22:
            breakdown.append({
                "rule": "Promotional content cap",
                "points": 22 - current_sum,
                "evidence": "Category=Promotions",
            })

    if any(w in full_text for w in ("optional", "no action needed", "no action is needed", "no immediate fix", "digest", "informational")):
        breakdown.append({
            "rule": "Informational / optional notice",
            "points": -8,
            "evidence": "Non-blocking / optional communication",
        })

    if any(w in full_text for w in ("fraud", "security", "compliance", "audit", "penalty", "504", "500")):
        if not any("Security" in b["rule"] or "outage" in b["rule"] for b in breakdown):
            breakdown.append({
                "rule": "Operational / security / compliance risk",
                "points": 10,
                "evidence": "Risk keyword in content",
            })

    raw_sum = sum(b["points"] for b in breakdown)
    if raw_sum > 99:
        breakdown.append({
            "rule": "Score ceiling normalization (max 99)",
            "points": 99 - raw_sum,
            "evidence": f"Clamped from {raw_sum} to 99",
        })
    elif raw_sum < 5:
        breakdown.append({
            "rule": "Score floor normalization (min 5)",
            "points": 5 - raw_sum,
            "evidence": f"Clamped from {raw_sum} to 5",
        })

    score = sum(b["points"] for b in breakdown)

    th = dict(thresholds or DEFAULT_THRESHOLDS)
    if sensitivity == "Strict":
        th = {k: max(10, v - 7) for k, v in th.items()}
    elif sensitivity == "Relaxed":
        th = {k: min(95, v + 7) for k, v in th.items()}

    if score >= th["Critical"]:
        priority = "Critical"
    elif score >= th["High"]:
        priority = "High"
    elif score >= th["Normal"]:
        priority = "Normal"
    else:
        priority = "Low"

    factors_increasing = [b for b in breakdown if b["points"] > 0 and b["rule"] != "Base email score"]
    factors_reducing = [b for b in breakdown if b["points"] < 0]

    parts = [f"{b['rule']} ({'+' if b['points'] >= 0 else ''}{b['points']})" for b in breakdown if b["points"] != 0]
    explanation = (
        f"Classified as {category} with {priority} priority (urgency {score}/100). "
        f"Breakdown: {', '.join(parts)}."
    )

    return {
        "urgency_score": score,
        "priority": priority,
        "breakdown": breakdown,
        "factors_increasing": factors_increasing,
        "factors_reducing": factors_reducing,
        "explanation": explanation,
    }


def tune_thresholds(scores: List[int], gold_priorities: List[str]) -> Dict[str, int]:
    """Tune Critical/High/Normal thresholds on training split to match target spread."""
    if not scores:
        return dict(DEFAULT_THRESHOLDS)
    sorted_scores = sorted(scores, reverse=True)
    n = len(sorted_scores)
    # Target: Critical ~8%, High ~18% (cum 26%), Normal ~45% (cum 71%), Low ~29%
    crit_idx = max(0, min(n - 1, int(round(n * 0.08)) - 1))
    high_idx = max(crit_idx + 1, min(n - 1, int(round(n * 0.26)) - 1))
    norm_idx = max(high_idx + 1, min(n - 1, int(round(n * 0.71)) - 1))
    return {
        "Critical": max(70, sorted_scores[crit_idx]),
        "High": max(45, min(sorted_scores[crit_idx] - 1, sorted_scores[high_idx])),
        "Normal": max(20, min(sorted_scores[high_idx] - 1, sorted_scores[norm_idx])),
    }
