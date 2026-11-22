"""
PRISM Core Security Infrastructure
Handles cryptographic key management, Argon2id password hashing, session tokens,
CSRF validation, tamper-evident HMAC audit hashing, and security audit event logging.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import argon2

from backend.app.core.common_passwords import COMMON_PASSWORDS

logger = logging.getLogger("PRISM.Security")

# Configure Argon2id Password Hasher (OWASP recommended parameters)
_ph = argon2.PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    type=argon2.Type.ID,
)

# Pre-generate dummy hash for timing attack mitigation on unknown users
_DUMMY_HASH = _ph.hash("dummy_constant_timing_string_do_not_use")


def get_prism_secret_key() -> bytes:
    """
    Retrieves or initializes the server secret key used for HMAC audit chaining.
    In production (PRISM_ENV=prod), refuses to start if PRISM_SECRET_KEY is absent.
    In dev/demo, persists once to data/.secret.
    """
    env_key = os.getenv("PRISM_SECRET_KEY")
    if env_key:
        return env_key.encode("utf-8")

    prism_env = os.getenv("PRISM_ENV", "dev").strip().lower()
    if prism_env in ("prod", "production"):
        raise RuntimeError("PRISM_SECRET_KEY environment variable is mandatory in production mode.")

    secret_file = Path("data/.secret")
    if secret_file.exists():
        return secret_file.read_bytes().strip()

    secret_file.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32).encode("utf-8")
    secret_file.write_bytes(generated)
    return generated


def validate_password_policy(password: str, username: str) -> Tuple[bool, Optional[str]]:
    """
    Enforces PRISM password policy:
    - 12 to 128 characters in length
    - Must not equal username (case-insensitive)
    - Must not match any entry in the bundled common passwords blacklist
    """
    if len(password) < 12:
        return False, "Password must be at least 12 characters in length."
    if len(password) > 128:
        return False, "Password must be at most 128 characters in length."
    if password.strip().lower() == username.strip().lower():
        return False, "Password must not be identical to the username."
    if password.strip().lower() in COMMON_PASSWORDS:
        return False, "Password is too common or easily guessable."
    return True, None


def hash_password(password: str) -> str:
    """Hashes a password with Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, hash_str: str) -> Tuple[bool, bool]:
    """
    Verifies a password against an Argon2id hash.
    Returns (is_valid, needs_rehash).
    """
    try:
        is_valid = _ph.verify(hash_str, password)
        needs_rehash = _ph.check_needs_rehash(hash_str)
        return is_valid, needs_rehash
    except (argon2.exceptions.VerifyMismatchError, argon2.exceptions.VerificationError, argon2.exceptions.InvalidHashError):
        return False, False


def verify_dummy_hash(password: str) -> bool:
    """Verifies against a dummy hash to equalize response timing when username is not found."""
    try:
        _ph.verify(_DUMMY_HASH, password)
    except Exception:
        pass
    return False


def generate_session_token() -> str:
    """Generates a high-entropy 32-byte URL-safe session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Computes SHA-256 digest of session token for database lookup."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generates a cryptographically random CSRF token."""
    return secrets.token_urlsafe(32)


def compute_audit_row_hash(secret_key: bytes, row: Dict[str, Any], prev_hash: str) -> str:
    """
    Computes an HMAC-SHA256 signature for a decision row.
    Canonical JSON representation ensures cross-platform determinism.
    """
    # Exclude dynamic/calculated hash fields
    payload_dict = {
        "id": row.get("id"),
        "incident_id": str(row.get("incident_id") or ""),
        "alert_id": str(row.get("alert_id") or ""),
        "action": str(row.get("action") or "").lower(),
        "note": str(row.get("note") or "").strip(),
        "user_id": int(row.get("user_id", 0)),
        "user_role": str(row.get("user_role") or "").lower(),
        "timestamp": str(row.get("timestamp") or ""),
    }
    canonical_json = json.dumps(payload_dict, sort_keys=True, separators=(",", ":"))
    message = f"{canonical_json}|{prev_hash}".encode("utf-8")
    return hmac.new(secret_key, message, hashlib.sha256).hexdigest()


def compute_assistant_audit_row_hash(secret_key: bytes, row: Dict[str, Any], prev_hash: str) -> str:
    """
    Computes an HMAC-SHA256 signature for an assistant audit row covering all event fields:
    event_type, target_type, target_id, user_id, user_role, mode, draft_sha256, notes, timestamp.
    Canonical JSON representation ensures cross-platform determinism.
    """
    payload_dict = {
        "id": row.get("id"),
        "event_type": str(row.get("event_type") or "").strip().lower(),
        "target_type": str(row.get("target_type") or "").strip().lower(),
        "target_id": str(row.get("target_id") or "").strip(),
        "user_id": int(row.get("user_id", 0)),
        "user_role": str(row.get("user_role") or "").strip().lower(),
        "mode": str(row.get("mode") or "").strip().lower(),
        "draft_sha256": str(row.get("draft_sha256") or "").strip(),
        "notes": str(row.get("notes") or "").strip(),
        "timestamp": str(row.get("timestamp") or "").strip(),
    }
    canonical_json = json.dumps(payload_dict, sort_keys=True, separators=(",", ":"))
    message = f"{canonical_json}|{prev_hash}".encode("utf-8")
    return hmac.new(secret_key, message, hashlib.sha256).hexdigest()


# Setup Dedicated Security Event Logger (JSON lines, rotated)
_sec_log_path = Path("data/logs/security.log")
_sec_log_path.parent.mkdir(parents=True, exist_ok=True)
_sec_logger = logging.getLogger("PRISM.SecurityAudit")
_sec_logger.setLevel(logging.INFO)
if not _sec_logger.handlers:
    _handler = RotatingFileHandler(_sec_log_path, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _sec_logger.addHandler(_handler)


def log_security_event(event_type: str, details: Dict[str, Any]) -> None:
    """
    Logs structured security events to data/logs/security.log.
    Guarantees that sensitive data (passwords, tokens, session cookies, CSRF tokens)
    are strictly scrubbed and never persisted to logs.
    """
    forbidden_keys = {"password", "token", "session_token", "csrf_token", "cookie", "prism_session", "current_password", "new_password"}
    safe_details = {k: v for k, v in details.items() if k.lower() not in forbidden_keys and "password" not in k.lower() and "token" not in k.lower()}

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "details": safe_details,
    }
    _sec_logger.info(json.dumps(record, separators=(",", ":")))
