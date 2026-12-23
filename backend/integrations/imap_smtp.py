import email
import imaplib
import json
import smtplib
from datetime import datetime
from email.header import decode_header
from email.mime.text import MIMEText
from email.utils import parseaddr
from typing import Dict, List, Optional

from backend.auth import decrypt_secret, encrypt_secret
from backend.database import get_db
from backend.nlp_engine import engine


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _decode_mime_str(val: Optional[str]) -> str:
    if not val:
        return ""
    parts = decode_header(val)
    out = []
    for chunk, enc in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            out.append(str(chunk))
    return "".join(out).strip()


def _extract_body_from_message(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if ctype == "text/plain" and "attachment" not in disp:
                payload = part.get_payload(decode=True)
                if payload is not None:
                    charset = part.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace").strip()
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                payload = part.get_payload(decode=True)
                if payload is not None:
                    charset = part.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace").strip()
        return ""
    payload = msg.get_payload(decode=True)
    if payload is not None:
        charset = msg.get_content_charset() or "utf-8"
        return payload.decode(charset, errors="replace").strip()
    return str(msg.get_payload() or "").strip()


def connect_imap_account(
    user_id: int,
    email_address: str,
    imap_host: str,
    imap_port: int,
    smtp_host: str,
    smtp_port: int,
    username: str,
    password: str,
    use_ssl: bool = True,
    verify_connection: bool = False,
) -> Dict:
    if verify_connection:
        if use_ssl:
            with imaplib.IMAP4_SSL(imap_host, imap_port) as client:
                client.login(username, password)
        else:
            with imaplib.IMAP4(imap_host, imap_port) as client:
                client.login(username, password)

    now = _now_str()
    enc_pw = encrypt_secret(password)
    with get_db() as conn:
        cur = conn.cursor()
        existing = cur.execute(
            "SELECT id FROM email_accounts WHERE user_id = ? AND email_address = ?",
            (user_id, email_address),
        ).fetchone()
        if existing:
            cur.execute(
                """
                UPDATE email_accounts
                SET imap_host = ?, imap_port = ?, smtp_host = ?, smtp_port = ?,
                    username = ?, encrypted_password = ?, use_ssl = ?
                WHERE id = ?
                """,
                (imap_host, imap_port, smtp_host, smtp_port, username, enc_pw, 1 if use_ssl else 0, existing["id"]),
            )
            account_id = existing["id"]
        else:
            cur.execute(
                """
                INSERT INTO email_accounts (
                    user_id, provider, email_address, imap_host, imap_port,
                    smtp_host, smtp_port, username, encrypted_password, use_ssl, created_at
                ) VALUES (?, 'imap_smtp', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, email_address, imap_host, imap_port, smtp_host, smtp_port, username, enc_pw, 1 if use_ssl else 0, now),
            )
            account_id = cur.lastrowid

        row = cur.execute(
            "SELECT id, user_id, provider, email_address, imap_host, imap_port, smtp_host, smtp_port, username, use_ssl, last_synced_at, created_at FROM email_accounts WHERE id = ?",
            (account_id,),
        ).fetchone()
        return dict(row)


def list_imap_accounts(user_id: int) -> List[Dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, user_id, provider, email_address, imap_host, imap_port, smtp_host, smtp_port, username, use_ssl, last_synced_at, created_at FROM email_accounts WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def sync_imap_emails(user_id: int, account_id: Optional[int] = None, limit: int = 10) -> Dict:
    with get_db() as conn:
        cur = conn.cursor()
        if account_id:
            acc = cur.execute(
                "SELECT * FROM email_accounts WHERE id = ? AND user_id = ?",
                (account_id, user_id),
            ).fetchone()
        else:
            acc = cur.execute(
                "SELECT * FROM email_accounts WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (user_id,),
            ).fetchone()
        if not acc:
            raise ValueError("No connected IMAP/SMTP account found for this user.")

    password = decrypt_secret(acc["encrypted_password"])
    fetched_messages: List[Dict] = []

    client = imaplib.IMAP4_SSL(acc["imap_host"], acc["imap_port"]) if acc["use_ssl"] else imaplib.IMAP4(acc["imap_host"], acc["imap_port"])
    try:
        client.login(acc["username"], password)
        client.select("INBOX")
        _, data = client.search(None, "ALL")
        msg_ids = (data[0] or b"").split()
        recent_ids = msg_ids[-limit:]
        for mid in reversed(recent_ids):
            _, msg_data = client.fetch(mid, "(RFC822)")
            raw_bytes = msg_data[0][1] if msg_data and isinstance(msg_data[0], tuple) else b""
            if not raw_bytes:
                continue
            parsed = email.message_from_bytes(raw_bytes)
            subj = _decode_mime_str(parsed.get("Subject")) or "(No Subject)"
            s_name, s_email = parseaddr(_decode_mime_str(parsed.get("From")))
            body = _extract_body_from_message(parsed) or "(Empty body)"
            fetched_messages.append({
                "sender_name": s_name or s_email or "External Sender",
                "sender_email": s_email or "unknown@example.com",
                "subject": subj,
                "body": body[:6000],
            })
    finally:
        try:
            client.logout()
        except Exception:
            pass

    now = _now_str()
    inserted_ids: List[int] = []
    with get_db() as conn:
        cur = conn.cursor()
        for msg in fetched_messages:
            analysis = engine.analyze(
                subject=msg["subject"],
                body=msg["body"],
                sender_name=msg["sender_name"],
                sender_email=msg["sender_email"],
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
                    user_id,
                    msg["sender_name"],
                    msg["sender_email"],
                    msg["subject"],
                    msg["body"],
                    now,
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
                    json.dumps(analysis["extraction"]),
                    json.dumps(analysis["routing"]),
                ),
            )
            eid = cur.lastrowid
            inserted_ids.append(eid)

        cur.execute("UPDATE email_accounts SET last_synced_at = ? WHERE id = ?", (now, acc["id"]))
        cur.execute(
            "INSERT INTO activity_logs (user_id, event_type, description, email_id, created_at) VALUES (?, 'IMAP_SYNC', ?, NULL, ?)",
            (user_id, f"Synced {len(inserted_ids)} emails via IMAP ({acc['email_address']}).", now),
        )

    return {"synced_count": len(inserted_ids), "email_ids": inserted_ids, "account_email": acc["email_address"]}


def send_via_smtp(user_id: int, to_email: str, subject: str, body: str, account_id: Optional[int] = None) -> Dict:
    with get_db() as conn:
        cur = conn.cursor()
        if account_id:
            acc = cur.execute(
                "SELECT * FROM email_accounts WHERE id = ? AND user_id = ?",
                (account_id, user_id),
            ).fetchone()
        else:
            acc = cur.execute(
                "SELECT * FROM email_accounts WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (user_id,),
            ).fetchone()
        if not acc:
            raise ValueError("No connected SMTP account found for this user.")

    password = decrypt_secret(acc["encrypted_password"])
    mime = MIMEText(body, "plain", "utf-8")
    mime["Subject"] = subject
    mime["From"] = acc["email_address"]
    mime["To"] = to_email

    if acc["use_ssl"]:
        with smtplib.SMTP_SSL(acc["smtp_host"], acc["smtp_port"], timeout=15) as server:
            server.login(acc["username"], password)
            server.sendmail(acc["email_address"], [to_email], mime.as_string())
    else:
        with smtplib.SMTP(acc["smtp_host"], acc["smtp_port"], timeout=15) as server:
            server.starttls()
            server.login(acc["username"], password)
            server.sendmail(acc["email_address"], [to_email], mime.as_string())

    return {"sent": True, "provider": "smtp", "from": acc["email_address"], "to": to_email}
