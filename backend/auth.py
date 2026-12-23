import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime
from typing import Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .database import get_db

JWT_SECRET = os.environ.get("PULSEMAIL_JWT_SECRET", "pulsemail-hackathon-dev-secret-key-change-in-prod")
JWT_EXPIRY_SECONDS = int(os.environ.get("PULSEMAIL_JWT_EXPIRY", "86400"))

_bearer_optional = HTTPBearer(auto_error=False)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    padding = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, hex_dk = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), hex_dk)
    except Exception:
        return False


def encrypt_secret(plaintext: str) -> str:
    """Lightweight symmetric XOR+HMAC obfuscation keyed by JWT_SECRET for stored IMAP/SMTP passwords."""
    key = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
    raw = plaintext.encode("utf-8")
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    sig = hmac.new(key, xored, hashlib.sha256).hexdigest()[:16]
    return f"{sig}${_b64url_encode(xored)}"


def decrypt_secret(token: str) -> str:
    key = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()
    sig, payload = token.split("$", 1)
    xored = _b64url_decode(payload)
    expected_sig = hmac.new(key, xored, hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(sig, expected_sig):
        raise ValueError("Invalid secret signature")
    raw = bytes(b ^ key[i % len(key)] for i, b in enumerate(xored))
    return raw.decode("utf-8")


def create_access_token(user_id: int, email: str, extra_claims: Optional[Dict] = None, expires_in: int = JWT_EXPIRY_SECONDS) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + expires_in,
    }
    if extra_claims:
        payload.update(extra_claims)
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Dict:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        h_b64, p_b64, s_b64 = parts
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url_decode(s_b64), expected_sig):
            raise ValueError("Invalid signature")
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def ensure_default_demo_user() -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        cur = conn.cursor()
        exists = cur.execute("SELECT id FROM users WHERE id = 1").fetchone()
        if not exists:
            cur.execute(
                """
                INSERT INTO users (id, name, email, password_hash, role, created_at)
                VALUES (1, 'Aarav Sharma', 'aarav.sharma@campus.edu', ?, 'Computer Science Senior & Hackathon Lead', ?)
                """,
                (hash_password("demo1234"), now),
            )


def get_user_by_id(user_id: int) -> Optional[Dict]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def get_current_user_optional(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_optional),
) -> Dict:
    """
    If Authorization: Bearer <jwt> is supplied, authenticate and return that user.
    Otherwise fall back to demo user (id=1) so existing frontend demo mode continues working.
    """
    if creds and creds.credentials:
        payload = decode_access_token(creds.credentials)
        user = get_user_by_id(int(payload["sub"]))
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    ensure_default_demo_user()
    return get_user_by_id(1)


def get_current_user_required(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_optional),
) -> Dict:
    if not creds or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(creds.credentials)
    user = get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user
