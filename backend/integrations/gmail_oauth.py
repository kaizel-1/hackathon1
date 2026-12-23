import base64
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.utils import parseaddr
from typing import Dict, List, Optional

from backend.auth import create_access_token, decode_access_token
from backend.database import get_db
from backend.nlp_engine import engine

GMAIL_AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
GMAIL_TOKEN_URI = "https://oauth2.googleapis.com/token"
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
GMAIL_SCOPES = "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.send"


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_gmail_config() -> Dict:
    client_id = os.environ.get("GMAIL_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GMAIL_CLIENT_SECRET", "").strip()
    redirect_uri = os.environ.get("GMAIL_REDIRECT_URI", "http://127.0.0.1:8000/api/integrations/gmail/callback").strip()
    return {
        "configured": bool(client_id and client_secret),
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
    }


def get_gmail_status(user_id: int) -> Dict:
    cfg = get_gmail_config()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, email_address, scopes, token_expiry, updated_at FROM oauth_tokens WHERE user_id = ? AND provider = 'gmail' ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return {
        "oauth_configured": cfg["configured"],
        "redirect_uri": cfg["redirect_uri"],
        "connected_accounts": [dict(r) for r in rows],
    }


def build_gmail_auth_url(user_id: int, user_email: str) -> str:
    cfg = get_gmail_config()
    if not cfg["configured"]:
        raise ValueError("Gmail OAuth is not configured. Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET environment variables.")

    state = create_access_token(user_id, user_email, extra_claims={"purpose": "gmail_oauth"}, expires_in=600)
    params = urllib.parse.urlencode({
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": GMAIL_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })
    return f"{GMAIL_AUTH_URI}?{params}"


def handle_gmail_callback(code: str, state: str) -> Dict:
    cfg = get_gmail_config()
    if not cfg["configured"]:
        raise ValueError("Gmail OAuth is not configured.")

    state_payload = decode_access_token(state)
    if state_payload.get("purpose") != "gmail_oauth":
        raise ValueError("Invalid OAuth state token.")
    user_id = int(state_payload["sub"])

    data = urllib.parse.urlencode({
        "code": code,
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": cfg["redirect_uri"],
        "grant_type": "authorization_code",
    }).encode("utf-8")

    req = urllib.request.Request(GMAIL_TOKEN_URI, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        token_data = json.loads(resp.read().decode("utf-8"))

    access_token = token_data["access_token"]
    refresh_token = token_data.get("refresh_token")
    expires_in = int(token_data.get("expires_in", 3600))
    expiry = (datetime.now() + timedelta(seconds=expires_in)).strftime("%Y-%m-%d %H:%M:%S")

    # Fetch Gmail profile address
    prof_req = urllib.request.Request(
        f"{GMAIL_API_BASE}/profile",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    with urllib.request.urlopen(prof_req, timeout=15) as resp:
        profile = json.loads(resp.read().decode("utf-8"))
    gmail_address = profile.get("emailAddress", "unknown@gmail.com")

    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        existing = cur.execute(
            "SELECT id, refresh_token FROM oauth_tokens WHERE user_id = ? AND provider = 'gmail' AND email_address = ?",
            (user_id, gmail_address),
        ).fetchone()
        if existing:
            cur.execute(
                """
                UPDATE oauth_tokens
                SET access_token = ?, refresh_token = COALESCE(?, refresh_token), token_expiry = ?, scopes = ?, updated_at = ?
                WHERE id = ?
                """,
                (access_token, refresh_token, expiry, GMAIL_SCOPES, now, existing["id"]),
            )
        else:
            cur.execute(
                """
                INSERT INTO oauth_tokens (user_id, provider, email_address, access_token, refresh_token, token_expiry, scopes, created_at, updated_at)
                VALUES (?, 'gmail', ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, gmail_address, access_token, refresh_token, expiry, GMAIL_SCOPES, now, now),
            )
        cur.execute(
            "INSERT INTO activity_logs (user_id, event_type, description, email_id, created_at) VALUES (?, 'GMAIL_CONNECTED', ?, NULL, ?)",
            (user_id, f"Connected Gmail OAuth account {gmail_address}.", now),
        )

    return {"connected": True, "email_address": gmail_address, "user_id": user_id}


def _get_valid_access_token(user_id: int) -> Dict:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM oauth_tokens WHERE user_id = ? AND provider = 'gmail' ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if not row:
        raise ValueError("No connected Gmail OAuth account found for this user.")

    tok = dict(row)
    # Refresh if expired and refresh_token is available
    if tok.get("token_expiry") and tok.get("refresh_token"):
        try:
            exp_dt = datetime.strptime(tok["token_expiry"], "%Y-%m-%d %H:%M:%S")
            if datetime.now() >= exp_dt - timedelta(minutes=2):
                cfg = get_gmail_config()
                data = urllib.parse.urlencode({
                    "client_id": cfg["client_id"],
                    "client_secret": cfg["client_secret"],
                    "refresh_token": tok["refresh_token"],
                    "grant_type": "refresh_token",
                }).encode("utf-8")
                req = urllib.request.Request(GMAIL_TOKEN_URI, data=data, method="POST")
                with urllib.request.urlopen(req, timeout=15) as resp:
                    refreshed = json.loads(resp.read().decode("utf-8"))
                tok["access_token"] = refreshed["access_token"]
                new_exp = (datetime.now() + timedelta(seconds=int(refreshed.get("expires_in", 3600)))).strftime("%Y-%m-%d %H:%M:%S")
                with get_db() as conn:
                    conn.execute(
                        "UPDATE oauth_tokens SET access_token = ?, token_expiry = ?, updated_at = ? WHERE id = ?",
                        (tok["access_token"], new_exp, _now_str(), tok["id"]),
                    )
        except Exception:
            pass
    return tok


def sync_gmail_emails(user_id: int, limit: int = 10) -> Dict:
    tok = _get_valid_access_token(user_id)
    headers = {"Authorization": f"Bearer {tok['access_token']}"}
    list_req = urllib.request.Request(f"{GMAIL_API_BASE}/messages?maxResults={limit}", headers=headers)
    with urllib.request.urlopen(list_req, timeout=15) as resp:
        msg_list = json.loads(resp.read().decode("utf-8")).get("messages", [])

    inserted_ids: List[int] = []
    now = _now_str()
    with get_db() as conn:
        cur = conn.cursor()
        for item in msg_list:
            m_req = urllib.request.Request(f"{GMAIL_API_BASE}/messages/{item['id']}?format=full", headers=headers)
            with urllib.request.urlopen(m_req, timeout=15) as resp:
                m_data = json.loads(resp.read().decode("utf-8"))

            hdrs = {h["name"].lower(): h["value"] for h in m_data.get("payload", {}).get("headers", [])}
            subj = hdrs.get("subject", "(No Subject)")
            s_name, s_email = parseaddr(hdrs.get("from", ""))
            body = m_data.get("snippet", "(No body)")

            analysis = engine.analyze(
                subject=subj,
                body=body,
                sender_name=s_name or s_email or "Gmail Sender",
                sender_email=s_email or "unknown@gmail.com",
            )
            cur.execute(
                """
                INSERT INTO emails (
                    user_id, sender_name, sender_email, subject, body, received_at,
                    category, priority, original_priority, urgency_score,
                    keywords, deadlines, action_items, recommended_action,
                    explanation, suggested_reply, is_read, is_starred, priority_overridden,
                    extracted_json, routing_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, ?, ?)
                """,
                (
                    user_id, s_name or s_email or "Gmail Sender", s_email or "unknown@gmail.com",
                    subj, body, now, analysis["category"], analysis["priority"], analysis["priority"],
                    analysis["urgency_score"], json.dumps(analysis["keywords"]), json.dumps(analysis["deadlines"]),
                    json.dumps(analysis["action_items"]), analysis["recommended_next_action"],
                    analysis["explanation"], analysis["suggested_reply"],
                    json.dumps(analysis["extraction"]), json.dumps(analysis["routing"]),
                ),
            )
            inserted_ids.append(cur.lastrowid)

        cur.execute(
            "INSERT INTO activity_logs (user_id, event_type, description, email_id, created_at) VALUES (?, 'GMAIL_SYNC', ?, NULL, ?)",
            (user_id, f"Synced {len(inserted_ids)} emails via Gmail API ({tok['email_address']}).", now),
        )

    return {"synced_count": len(inserted_ids), "email_ids": inserted_ids, "account_email": tok["email_address"]}


def send_via_gmail(user_id: int, to_email: str, subject: str, body: str) -> Dict:
    tok = _get_valid_access_token(user_id)
    mime = MIMEText(body, "plain", "utf-8")
    mime["To"] = to_email
    mime["From"] = tok["email_address"]
    mime["Subject"] = subject
    raw_b64 = base64.urlsafe_b64encode(mime.as_bytes()).decode("ascii")

    req = urllib.request.Request(
        f"{GMAIL_API_BASE}/messages/send",
        data=json.dumps({"raw": raw_b64}).encode("utf-8"),
        headers={"Authorization": f"Bearer {tok['access_token']}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))

    return {"sent": True, "provider": "gmail", "from": tok["email_address"], "to": to_email, "message_id": res_data.get("id")}
