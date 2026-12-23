import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

try:
    import spacy
    try:
        _SPACY_NLP = spacy.load("en_core_web_sm")
        ENTITY_METHOD = "spacy_en_core_web_sm"
    except Exception:
        _SPACY_NLP = None
        ENTITY_METHOD = "rule_based_fallback"
except ImportError:
    _SPACY_NLP = None
    ENTITY_METHOD = "rule_based_fallback"


REF_PATTERN = re.compile(
    r"(?<!\w)(?:PR\s*#\d+|(?:TXN|TRX|INV|ORD|TKT|CH)-[A-Z0-9\-]{3,12}|(?:CS|EE|MA|AI|DS)\d{3}|#\d{3,6})\b",
    flags=re.IGNORECASE,
)

AMOUNT_PATTERN = re.compile(
    r"(?:(?P<sym>[$€£₹])\s*(?P<num1>\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)|(?P<cur>USD|EUR|GBP|INR)\s*(?P<num2>\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?))\b",
    flags=re.IGNORECASE,
)

COMMITMENT_TRIGGERS = [
    "will share", "will be credited", "will review", "will follow up",
    "follow up", "standing by", "remain eligible", "we will", "i will",
    "confirm receipt", "avoid portal suspension", "avoid a daily fine",
    "incur a", "next check-in", "will be posted",
]

DATE_PATTERNS = [
    re.compile(r"\bwithin\s+\d+\s+(?:hours?|days?|minutes?)\b", re.IGNORECASE),
    re.compile(r"\b(?:by|before|due|on|until)?\s*(?:today|tonight|tomorrow|EOD|end of day)\b(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:AM|PM))?", re.IGNORECASE),
    re.compile(r"\b(?:this|next)\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:AM|PM))?", re.IGNORECASE),
    re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:AM|PM))?\b", re.IGNORECASE),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),
    re.compile(r"\b\d{1,2}:\d{2}\s*(?:AM|PM)\b", re.IGNORECASE),
]

ORG_SUFFIX_PATTERN = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,3}\s+(?:Bank|Inc|Ltd|Corp|LLC|Billing|Client|Labs|Clinic|Airlines|Cell|Apartments|University|Office|Systems|Operations))\b"
)
GREETING_PERSON_PATTERN = re.compile(
    r"(?:^|\n)\s*(?:Hi|Hello|Dear|Hey)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*,",
)
SIGNATURE_PERSON_PATTERN = re.compile(
    r"(?:Regards|Thanks|Sincerely|Best|Love|Cheers|Warmly),?\s*\n+\s*((?:Dr\.|Prof\.)?\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)"
)
BODY_PERSON_PATTERN = re.compile(
    r"\b((?:Dr\.|Prof\.)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b"
)

ACTION_VERBS = [
    "confirm", "upload", "submit", "verify", "rotate", "review", "approve",
    "complete", "join", "pay", "settle", "investigate", "respond", "reply",
    "rsvp", "check", "update", "prepare", "schedule", "resolve", "sign",
    "attend", "call", "claim", "return", "renew", "send",
]

WEEKDAY_MAP = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _parse_received_at(received_at: Optional[str]) -> datetime:
    if not received_at:
        return datetime(2026, 12, 23, 9, 0, 0)
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(received_at[:19], fmt)
        except ValueError:
            continue
    return datetime(2026, 12, 23, 9, 0, 0)


def _infer_ref_type(text: str, start: int, end: int, value: str) -> str:
    val_u = value.upper()
    if val_u.startswith("PR"):
        return "pull_request"
    if val_u.startswith("TXN") or val_u.startswith("TRX"):
        return "transaction"
    if re.match(r"^(?:CS|EE|MA|AI|DS)\d{3}$", val_u):
        return "course"
    if val_u.startswith("CH-") or val_u.startswith("INV"):
        return "invoice"
    if val_u.startswith("ORD"):
        return "order"
    if val_u.startswith("TKT"):
        return "ticket"

    window = text[max(0, start - 35) : min(len(text), end + 35)].lower()
    if any(w in window for w in ("transaction", "payment", "card", "transfer")):
        return "transaction"
    if any(w in window for w in ("invoice", "billing", "statement", "fee")):
        return "invoice"
    if any(w in window for w in ("order", "delivery", "shipment")):
        return "order"
    if any(w in window for w in ("ticket", "complaint", "support", "issue")):
        return "ticket"
    if any(w in window for w in ("pull request", "pr ", "code review", "merge")):
        return "pull_request"
    if any(w in window for w in ("course", "lab", "syllabus", "assignment", "exam")):
        return "course"
    return "reference"


def extract_references(body: str, subject: str = "") -> List[Dict]:
    results: List[Dict] = []
    seen = set()
    for match in REF_PATTERN.finditer(body):
        val = match.group(0).strip()
        key = (val.lower(), match.start())
        if key in seen:
            continue
        seen.add(key)
        results.append({
            "text": val,
            "type": _infer_ref_type(body, match.start(), match.end(), val),
            "start": match.start(),
            "end": match.end(),
        })
    # Also check subject if not present in body
    body_vals = {r["text"].lower() for r in results}
    for match in REF_PATTERN.finditer(subject):
        val = match.group(0).strip()
        if val.lower() not in body_vals:
            results.append({
                "text": val,
                "type": _infer_ref_type(subject, match.start(), match.end(), val),
                "start": None,
                "end": None,
                "source": "subject",
            })
            body_vals.add(val.lower())
    return results


def extract_entities(body: str) -> Tuple[List[Dict], str]:
    entities: List[Dict] = []
    seen = set()

    if _SPACY_NLP is not None:
        doc = _SPACY_NLP(body)
        for ent in doc.ents:
            if ent.label_ in ("PERSON", "ORG"):
                key = (ent.text.strip().lower(), ent.start_char)
                if key not in seen:
                    seen.add(key)
                    entities.append({
                        "text": ent.text.strip(),
                        "type": ent.label_,
                        "start": ent.start_char,
                        "end": ent.end_char,
                    })
        return entities, ENTITY_METHOD

    # Rule-based fallback
    for pat, etype in [
        (ORG_SUFFIX_PATTERN, "ORG"),
        (GREETING_PERSON_PATTERN, "PERSON"),
        (SIGNATURE_PERSON_PATTERN, "PERSON"),
        (BODY_PERSON_PATTERN, "PERSON"),
    ]:
        for m in pat.finditer(body):
            grp = 1 if m.lastindex else 0
            val = m.group(grp).strip()
            if len(val) < 3:
                continue
            start, end = m.start(grp), m.end(grp)
            key = (val.lower(), start)
            if key not in seen:
                seen.add(key)
                entities.append({
                    "text": val,
                    "type": etype,
                    "start": start,
                    "end": end,
                })

    entities.sort(key=lambda x: x["start"])
    return entities, ENTITY_METHOD


def _resolve_date_phrase(phrase: str, ref_dt: datetime) -> str:
    p = phrase.lower().strip()
    if "within" in p:
        m = re.search(r"within\s+(\d+)\s+(hour|day|minute)", p)
        if m:
            n = int(m.group(1))
            unit = m.group(2)
            if unit == "hour":
                return (ref_dt + timedelta(hours=n)).strftime("%Y-%m-%dT%H:%M:%S")
            if unit == "day":
                return (ref_dt + timedelta(days=n)).strftime("%Y-%m-%dT%H:%M:%S")
            return (ref_dt + timedelta(minutes=n)).strftime("%Y-%m-%dT%H:%M:%S")

    if "tonight" in p:
        return ref_dt.replace(hour=23, minute=59, second=0).strftime("%Y-%m-%dT%H:%M:%S")
    if "eod" in p or "end of day" in p:
        return ref_dt.replace(hour=17, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%S")
    if "today" in p:
        return ref_dt.replace(hour=17, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%S")
    if "tomorrow" in p:
        dt = ref_dt + timedelta(days=1)
        return dt.replace(hour=17, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%S")

    for wd_name, wd_idx in WEEKDAY_MAP.items():
        if wd_name in p:
            days_ahead = (wd_idx - ref_dt.weekday()) % 7
            if "next " in p or days_ahead == 0:
                days_ahead += 7
            dt = ref_dt + timedelta(days=days_ahead)
            return dt.replace(hour=17, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%S")

    m_mon = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?(?:,\s*(\d{4}))?", p)
    if m_mon:
        mon = MONTH_MAP[m_mon.group(1)]
        day = int(m_mon.group(2))
        yr = int(m_mon.group(3)) if m_mon.group(3) else ref_dt.year
        return datetime(yr, mon, day, 17, 0, 0).strftime("%Y-%m-%dT%H:%M:%S")

    m_iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", p)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}T17:00:00"

    return ref_dt.strftime("%Y-%m-%dT%H:%M:%S")


def _classify_date_kind(text: str, start: int, end: int) -> str:
    window = text[max(0, start - 40) : min(len(text), end + 25)].lower()
    if any(w in window for w in ("meeting", "call", "sync", "standup", "interview", "town hall", "workshop", "scheduled", "dinner", "flight")):
        return "event"
    return "deadline"


def extract_dates_with_spans(body: str, received_at: Optional[str] = None) -> List[Dict]:
    ref_dt = _parse_received_at(received_at)
    results: List[Dict] = []
    occupied: List[Tuple[int, int]] = []

    for pat in DATE_PATTERNS:
        for m in pat.finditer(body):
            s, e = m.start(), m.end()
            val = m.group(0).strip()
            if not val:
                continue
            # Avoid overlapping spans
            if any(not (e <= os_ or s >= oe) for os_, oe in occupied):
                continue
            occupied.append((s, e))
            results.append({
                "text": val,
                "resolved_iso": _resolve_date_phrase(val, ref_dt),
                "kind": _classify_date_kind(body, s, e),
                "start": s,
                "end": e,
            })

    results.sort(key=lambda x: x["start"])
    return results[:6]


def extract_structured_actions(body: str, default_owner: str = "User") -> List[Dict]:
    actions: List[Dict] = []
    verb_alt = "|".join(ACTION_VERBS)
    # Split body into sentences while keeping offsets
    for sent_match in re.finditer(r"[^\n.!?]+[.!?]?", body):
        sent = sent_match.group(0)
        sent_start = sent_match.start()
        if len(sent.strip()) < 10:
            continue
        # Split compound clauses on " and " if both sides contain an action verb
        parts = re.split(r"\s+and\s+", sent, flags=re.IGNORECASE)
        running_offset = 0
        sub_clauses: List[Tuple[str, int, int]] = []
        if len(parts) > 1 and all(re.search(rf"\b(?:{verb_alt})\b", p, re.IGNORECASE) for p in parts):
            for p in parts:
                idx = sent.find(p, running_offset)
                sub_clauses.append((p, sent_start + idx, sent_start + idx + len(p)))
                running_offset = idx + len(p)
        else:
            sub_clauses.append((sent, sent_start, sent_start + len(sent)))

        for clause_text, c_start, c_end in sub_clauses:
            m = re.search(rf"\b({verb_alt})\b\s+([^.!?\n]+)", clause_text, re.IGNORECASE)
            if not m:
                continue
            verb = m.group(1).lower()
            obj_raw = m.group(2).strip(" ,.;:")
            due = None
            m_due = re.search(
                r"\b(?:by|before|within|until)\s+(?:EOD|today|tonight|tomorrow|\d+\s+(?:hours?|days?)|this\s+\w+|next\s+\w+|[A-Z][a-z]{2}\s+\d{1,2})\b",
                obj_raw,
                flags=re.IGNORECASE,
            )
            if m_due:
                due = m_due.group(0).strip()
                obj_clean = obj_raw[: m_due.start()].strip(" ,.;:")
            else:
                obj_clean = obj_raw
            if not obj_clean:
                obj_clean = obj_raw
            actions.append({
                "verb": verb,
                "object": obj_clean[:100],
                "due": due,
                "owner": default_owner,
                "evidence_span": {
                    "start": c_start,
                    "end": c_end,
                    "text": clause_text.strip(),
                },
            })
            if len(actions) >= 5:
                return actions
    return actions


def extract_monetary_amounts(body: str) -> List[Dict]:
    sym_to_cur = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}
    amounts: List[Dict] = []
    seen = set()
    for m in AMOUNT_PATTERN.finditer(body):
        raw = m.group(0).strip()
        sym = m.group("sym")
        cur = (sym_to_cur.get(sym) if sym else m.group("cur")).upper()
        num_str = (m.group("num1") or m.group("num2")).replace(",", "")
        try:
            val = float(num_str)
        except ValueError:
            continue
        key = (raw, m.start())
        if key in seen:
            continue
        seen.add(key)
        amounts.append({
            "text": raw,
            "amount": val,
            "currency": cur,
            "start": m.start(),
            "end": m.end(),
        })
    return amounts


def extract_commitments(body: str) -> List[Dict]:
    commitments: List[Dict] = []
    for sent_match in re.finditer(r"[^\n.!?]+[.!?]?", body):
        sent = sent_match.group(0).strip()
        if len(sent) < 12:
            continue
        sl = sent.lower()
        if any(tr in sl for tr in COMMITMENT_TRIGGERS):
            commitments.append({
                "text": sent,
                "start": sent_match.start(),
                "end": sent_match.end(),
            })
        if len(commitments) >= 4:
            break
    return commitments


def extract_sender_recipient(sender_name: Optional[str], body: str, entities: List[Dict]) -> Dict:
    generic_senders = {"", "external sender", "unknown", "noreply", "no-reply"}
    sender = sender_name.strip() if sender_name and sender_name.strip().lower() not in generic_senders else None

    recipient = None
    m = GREETING_PERSON_PATTERN.search(body)
    if m:
        cand = m.group(1).strip()
        if cand.lower() not in {"team", "everyone", "all", "students", "participant", "participants", "student", "resident", "there", "makers", "candidate"}:
            recipient = cand

    return {"sender": sender, "recipient": recipient}


def extract_all(
    subject: str,
    body: str,
    received_at: Optional[str] = None,
    sender_name: Optional[str] = None,
) -> Dict:
    refs = extract_references(body, subject)
    entities, entity_method = extract_entities(body)
    dates = extract_dates_with_spans(body, received_at)
    actions = extract_structured_actions(body)
    amounts = extract_monetary_amounts(body)
    commitments = extract_commitments(body)
    participants = extract_sender_recipient(sender_name, body, entities)
    return {
        "sender": participants["sender"],
        "recipient": participants["recipient"],
        "references": refs,
        "entities": entities,
        "entity_method": entity_method,
        "dates": dates,
        "monetary_amounts": amounts,
        "actions": actions,
        "commitments": commitments,
    }
