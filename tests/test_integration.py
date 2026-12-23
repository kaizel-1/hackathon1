import difflib
import json
from collections import Counter
from pathlib import Path

import pytest
from fastapi import HTTPException

from backend.database import get_db, init_db
from backend.extractor import extract_all, extract_structured_actions
from backend.linker import build_clusters, link_emails
from backend.main import (
    api_get_categories,
    api_put_categories,
    get_email_review,
    get_latest_evaluation,
    get_related_emails,
)
from backend.ml.build_dataset import normalize_subject
from backend.ml.train import SPLITS_PATH, get_or_create_splits, load_labelled_dataset
from backend.routing import build_next_steps, format_deadline_phrase
from backend.urgency import compute_urgency_breakdown

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_extractor_references_entities_dates_and_compound_actions():
    body = (
        "Hi Aarav,\n\n"
        "Apex Bank Billing flagged invoice CH-8842 ($450.00) and PR #142 for CS402. "
        "We will share a resolution update by EOD.\n"
        "Please confirm your attendance by EOD and upload your updated slide deck.\n\n"
        "Regards,\nElena Rostova"
    )
    res = extract_all(
        subject="Invoice CH-8842",
        body=body,
        received_at="2026-12-23T09:00:00",
        sender_name="Elena Rostova",
    )

    assert res["sender"] == "Elena Rostova"
    assert res["recipient"] == "Aarav"
    assert len(res["monetary_amounts"]) == 1
    assert res["monetary_amounts"][0]["amount"] == 450.0
    assert res["monetary_amounts"][0]["currency"] == "USD"
    assert len(res["commitments"]) >= 1

    ref_texts = {r["text"]: r["type"] for r in res["references"]}
    assert "CH-8842" in ref_texts and ref_texts["CH-8842"] == "invoice"
    assert "PR #142" in ref_texts and ref_texts["PR #142"] == "pull_request"
    assert "CS402" in ref_texts and ref_texts["CS402"] == "course"

    for r in res["references"]:
        if r["start"] is not None:
            assert body[r["start"]:r["end"]] == r["text"]

    assert res["entity_method"] in ("spacy_en_core_web_sm", "rule_based_fallback")
    ent_texts = [e["text"] for e in res["entities"]]
    assert any("Apex Bank" in t for t in ent_texts)
    assert any("Aarav" in t for t in ent_texts)

    assert len(res["dates"]) >= 1
    assert res["dates"][0]["resolved_iso"] == "2026-12-23T17:00:00"
    assert res["dates"][0]["kind"] in ("deadline", "event")

    actions = extract_structured_actions(
        "Please confirm your attendance by EOD and upload your updated slide deck."
    )
    assert len(actions) == 2
    assert actions[0]["verb"] == "confirm"
    assert actions[1]["verb"] == "upload"
    assert actions[0]["due"] == "by EOD"


def test_urgency_breakdown_sums_to_score_and_ignores_prefixes():
    base = compute_urgency_breakdown(
        subject="Production Server Outage",
        body="Critical outage detected. Please fix immediately today.",
        sender_name="Vikram Mehta",
        sender_email="vikram.mehta@techcorp.io",
        category="Work",
        deadlines=["today"],
    )
    prefixed = compute_urgency_breakdown(
        subject="Re: Fwd: [Action Needed] Production Server Outage (Ref #9999)",
        body="Critical outage detected. Please fix immediately today.\n\nReference ID: #9999",
        sender_name="Vikram Mehta",
        sender_email="vikram.mehta@techcorp.io",
        category="Work",
        deadlines=["today"],
    )
    assert sum(item["points"] for item in base["breakdown"]) == base["urgency_score"]
    assert base["urgency_score"] == prefixed["urgency_score"]
    assert base["priority"] == prefixed["priority"]
    assert str(base["urgency_score"]) in base["explanation"]


def test_labelled_dataset_quality_and_similarity():
    records = load_labelled_dataset()
    assert len(records) >= 300

    cat_counts = Counter(r["gold_category"] for r in records)
    assert len(cat_counts) == 7
    for cat, cnt in cat_counts.items():
        assert cnt >= 30, f"Category {cat} has only {cnt} rows"

    prio_counts = Counter(r["gold_priority"] for r in records)
    total = len(records)
    assert 0.05 <= prio_counts["Critical"] / total <= 0.12
    assert 0.14 <= prio_counts["High"] / total <= 0.22
    assert 0.38 <= prio_counts["Normal"] / total <= 0.52
    assert 0.24 <= prio_counts["Low"] / total <= 0.36

    seen_subjects = {}
    for r in records:
        if r["thread_id"] is None:
            ns = normalize_subject(r["subject"])
            assert ns not in seen_subjects, f"Duplicate normalized subject: {ns}"
            seen_subjects[ns] = r["id"]

    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            if a["thread_id"] and a["thread_id"] == b["thread_id"]:
                continue
            ratio = difflib.SequenceMatcher(None, a["body"], b["body"]).ratio()
            assert ratio <= 0.8, f"Body similarity {ratio:.3f} > 0.8 between {a['id']} and {b['id']}"


def test_linker_clusters_on_legacy_rows():
    init_db()
    with get_db() as conn:
        rows = conn.execute("SELECT id, sender_email, subject, body FROM emails ORDER BY id ASC LIMIT 325").fetchall()
        records = [dict(r) for r in rows]
    assert len(records) == 325
    links = link_emails(records)
    clusters = build_clusters(records, links)
    # 40 base templates repeated 8-9 times -> ~40 clusters
    assert 35 <= len(clusters) <= 45, f"Expected ~40 clusters on legacy rows, got {len(clusters)}"


def test_split_reproducibility_and_no_thread_leakage():
    records = load_labelled_dataset()
    assert SPLITS_PATH.exists()
    with SPLITS_PATH.open("r", encoding="utf-8") as f:
        saved = json.load(f)
    recomputed = get_or_create_splits(records)
    assert saved["train_ids"] == recomputed["train_ids"]
    assert saved["test_ids"] == recomputed["test_ids"]

    rec_map = {r["id"]: r for r in records}
    train_threads = {rec_map[i]["thread_id"] for i in saved["train_ids"] if rec_map[i]["thread_id"]}
    test_threads = {rec_map[i]["thread_id"] for i in saved["test_ids"] if rec_map[i]["thread_id"]}
    assert train_threads.isdisjoint(test_threads)


def test_routing_next_steps_clean_deadline_grammar():
    assert format_deadline_phrase("by EOD") == "due by EOD"
    assert format_deadline_phrase("within 24 hours") == "due within 24 hours"
    assert format_deadline_phrase("before tonight") == "due tonight"
    steps = build_next_steps("Work", "Critical", ["within 24 hours"], [], [])
    joined = " ".join(steps).lower()
    assert "before by" not in joined
    assert "before within" not in joined
    assert "before before" not in joined


def test_new_api_endpoints():
    init_db()
    r_cats = api_get_categories()
    cats = r_cats["categories"]
    assert len(cats) == 7

    # Validation: fewer than 2 enabled must fail with 422
    bad_cats = [dict(c, enabled=(idx == 0)) for idx, c in enumerate(cats)]
    with pytest.raises(HTTPException) as exc_info:
        api_put_categories({"categories": bad_cats})
    assert exc_info.value.status_code == 422

    rev = get_email_review(1)
    assert "category_reason" in rev
    assert "confidence" in rev
    assert "extraction" in rev
    assert "urgency_breakdown" in rev
    assert "factors_increasing" in rev
    assert "factors_reducing" in rev
    assert "routing" in rev
    assert "responsible_role" in rev["routing"]
    assert "recommended_workflow" in rev["routing"]
    assert "related_emails" in rev

    rel = get_related_emails(1)
    assert rel["email_id"] == 1
    assert rel["total_related"] >= 1
    assert "duplicate_requests" in rel

    ev = get_latest_evaluation()
    assert ev["dataset_size"] >= 300


def test_jwt_auth_multi_user_and_integrations():
    import uuid
    from backend.auth import decode_access_token, ensure_default_demo_user
    from backend.main import (
        api_gmail_status,
        api_imap_accounts,
        api_imap_connect,
        api_send_approved_action,
        get_dashboard,
        get_me,
        login_user,
        register_user,
    )
    from backend.schemas import ActionSendRequest, ImapConnectRequest, UserLoginRequest, UserRegisterRequest

    init_db()
    ensure_default_demo_user()

    # Demo user sees >= 325 emails
    demo_dash = get_dashboard({"id": 1, "email": "aarav.sharma@campus.edu"})
    assert demo_dash["total_emails"] >= 325

    # Register a fresh user -> isolated 0 emails
    uniq_email = f"tester_{uuid.uuid4().hex[:8]}@campus.edu"
    reg = register_user(UserRegisterRequest(name="Test User", email=uniq_email, password="secret123"))
    assert reg["token_type"] == "bearer"
    payload = decode_access_token(reg["access_token"])
    new_uid = int(payload["sub"])
    assert new_uid != 1

    login = login_user(UserLoginRequest(email=uniq_email, password="secret123"))
    assert login["user"]["email"] == uniq_email

    me = get_me(login["user"])
    assert me["user"]["id"] == new_uid

    new_dash = get_dashboard(login["user"])
    assert new_dash["total_emails"] == 0

    # IMAP connect stores encrypted password and never exposes it
    conn_res = api_imap_connect(
        ImapConnectRequest(
            email_address=uniq_email,
            imap_host="imap.example.com",
            imap_port=993,
            smtp_host="smtp.example.com",
            smtp_port=465,
            username=uniq_email,
            password="app-password-123",
            verify_connection=False,
        ),
        current_user=login["user"],
    )
    assert "encrypted_password" not in conn_res["account"]
    accs = api_imap_accounts(current_user=login["user"])
    assert len(accs["accounts"]) >= 1
    assert "encrypted_password" not in accs["accounts"][0]

    # Gmail status returns clean structure
    gm = api_gmail_status(current_user=login["user"])
    assert "oauth_configured" in gm and "connected_accounts" in gm

    # Human-in-the-loop send gate: cannot send a Pending action
    with get_db() as conn:
        pending_row = conn.execute("SELECT id FROM suggested_actions WHERE status = 'Pending' LIMIT 1").fetchone()
    if pending_row:
        with pytest.raises(HTTPException) as exc_info:
            api_send_approved_action(pending_row["id"], ActionSendRequest(), current_user={"id": 1})
        assert exc_info.value.status_code == 400


def test_analyze_requires_sender_name_and_email():
    from pydantic import ValidationError
    from backend.schemas import EmailAnalyzeRequest

    with pytest.raises(ValidationError):
        EmailAnalyzeRequest(subject="Test", body="Hello world")

    with pytest.raises(ValidationError):
        EmailAnalyzeRequest(subject="Test", body="Hello world", sender_name="   ", sender_email="a@b.com")

    with pytest.raises(ValidationError):
        EmailAnalyzeRequest(subject="Test", body="Hello world", sender_name="Aarav", sender_email="not-an-email")

    ok = EmailAnalyzeRequest(
        subject="Test",
        body="Hello world",
        sender_name="Aarav Sharma",
        sender_email="aarav@campus.edu",
    )
    assert ok.sender_name == "Aarav Sharma"
    assert ok.sender_email == "aarav@campus.edu"
