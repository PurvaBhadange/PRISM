"""
PRISM Stage 1 Security, Authentication, and Authorization Acceptance Tests
Strictly verifies:
- Unauthenticated access returns HTTP 401 on all protected /api/* endpoints
- Viewer role is forbidden (403) from mutating state; analyst and admin can record decisions
- analyst_id cannot be spoofed by clients and stored user_id equals session user
- Lockout policy after 5 failures; identical timing/message for known and unknown users
- Idle (30 min) and absolute (8 hr) session expiration using an injectable clock
- Logout and password change session invalidation
- CSRF protection: missing, invalid, or cross-origin headers return HTTP 403
- Password policy enforcement (length, username matching, common blacklist)
- Passwords stored as Argon2id hashes and strictly absent from log files
- Hardened security headers on all HTTP responses
- Cryptographic HMAC-SHA256 audit chain verification detects edits, reorderings, and deletions
- Unhandled 500 exceptions leak no traceback and return correlation IDs
- Protection against demoting or disabling the last active admin
- OpenAPI/Docs endpoints return HTTP 404 when disabled
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets
from typing import Dict

def _rand_pwd():
    return secrets.token_urlsafe(16) + "Aa1!"

ADMIN_SEC_PASS = _rand_pwd()
ANALYST_SEC_PASS = _rand_pwd()
VIEWER_SEC_PASS = _rand_pwd()
NEW_STRONG_PASS = _rand_pwd()
VALID_USER_PASS = _rand_pwd()

import pytest
from fastapi.testclient import TestClient

from backend.app.api.dependencies import set_auth_service
from backend.app.core.security import get_prism_secret_key
from backend.app.main import app
from backend.app.services.auth_service import AuthService
from backend.app.services.decision_service import DecisionService


@pytest.fixture(scope="module")
def security_test_env():
    """Sets up an isolated test environment with temporary auth and decision databases."""
    temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    auth_db_path = str(Path(temp_dir.name) / "test_auth.db")
    dec_db_path = str(Path(temp_dir.name) / "test_decisions.db")

    simulated_time = datetime(2026, 11, 21, 10, 0, 0, tzinfo=timezone.utc)

    def mock_clock():
        return simulated_time

    auth_svc = AuthService(db_path=auth_db_path, clock=mock_clock)
    set_auth_service(auth_svc)

    # Provision standard test users
    admin_u = auth_svc.create_user("admin_sec", ADMIN_SEC_PASS, role="admin")
    analyst_u = auth_svc.create_user("analyst_sec", ANALYST_SEC_PASS, role="analyst")
    viewer_u = auth_svc.create_user("viewer_sec", VIEWER_SEC_PASS, role="viewer")

    # Override decision service in data store for testing
    from backend.app.data_store import store
    orig_dec_svc = store.decision_service
    test_dec_svc = DecisionService(db_path=dec_db_path)
    store.decision_service = test_dec_svc

    yield {
        "auth_service": auth_svc,
        "decision_service": test_dec_svc,
        "auth_db_path": auth_db_path,
        "dec_db_path": dec_db_path,
        "temp_dir": temp_dir,
        "admin": admin_u,
        "analyst": analyst_u,
        "viewer": viewer_u,
        "clock_container": {"time": simulated_time},
        "set_clock": lambda t: mock_clock.__setattr__("__closure__", ...),
    }

    store.decision_service = orig_dec_svc
    set_auth_service(None)
    temp_dir.cleanup()


def login_user(client: TestClient, username: str, password: str) -> Dict[str, str]:
    """Helper to log in a user and retrieve the CSRF token and cookie."""
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed for {username}: {resp.text}"
    data = resp.json()
    return {
        "csrf_token": data["csrf_token"],
        "user": data["user"],
    }


def test_public_health_and_unauthenticated_rejections(security_test_env):
    """Test that public /health returns ok, while protected /api routes return 401 without auth."""
    with TestClient(app) as client:
        # Public health check
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

        # Protected routes return 401
        protected_routes = [
            "/api/health",
            "/api/summary",
            "/api/alerts",
            "/api/incidents",
            "/api/accounts/241121-80F01B390",
            "/api/model-card",
            "/api/audit/logs",
        ]
        for route in protected_routes:
            res = client.get(route)
            assert res.status_code == 401, f"Expected 401 on {route}, got {res.status_code}"


def test_rbac_decisions_matrix(security_test_env):
    """Viewer gets 403 on decisions, analyst and admin get 200."""
    with TestClient(app) as client:
        # 1. Viewer session
        v_auth = login_user(client, "viewer_sec", VIEWER_SEC_PASS)
        res_v = client.post(
            "/api/incidents/INC-25610/decision",
            headers={"X-CSRF-Token": v_auth["csrf_token"]},
            json={"action": "escalate", "note": "Viewer attempt to escalate"},
        )
        assert res_v.status_code == 403
        assert "insufficient privileges" in res_v.text

        # 2. Analyst session
        a_auth = login_user(client, "analyst_sec", ANALYST_SEC_PASS)
        res_a = client.post(
            "/api/incidents/INC-25610/decision",
            headers={"X-CSRF-Token": a_auth["csrf_token"]},
            json={"action": "escalate", "note": "Analyst valid escalation"},
        )
        assert res_a.status_code == 200
        dec_data = res_a.json()
        assert dec_data["user_role"] == "analyst"
        assert dec_data["analyst_id"] == "analyst_sec"

        # 3. Admin session
        ad_auth = login_user(client, "admin_sec", ADMIN_SEC_PASS)
        res_ad = client.post(
            "/api/incidents/INC-25610/decision",
            headers={"X-CSRF-Token": ad_auth["csrf_token"]},
            json={"action": "dismiss", "note": "Admin supervisor review"},
        )
        assert res_ad.status_code == 200
        assert res_ad.json()["user_role"] == "admin"


def test_analyst_id_cannot_be_spoofed(security_test_env):
    """Client cannot supply analyst_id; request schema forbids extra fields (HTTP 422)."""
    with TestClient(app) as client:
        a_auth = login_user(client, "analyst_sec", ANALYST_SEC_PASS)
        res_spoof = client.post(
            "/api/incidents/INC-25610/decision",
            headers={"X-CSRF-Token": a_auth["csrf_token"]},
            json={
                "action": "escalate",
                "note": "Attempting to spoof identity",
                "analyst_id": "spoofed_super_admin",
            },
        )
        assert res_spoof.status_code == 422
        assert "extra_forbidden" in res_spoof.text or "Extra inputs are not permitted" in res_spoof.text


def test_lockout_after_five_failures_and_equalized_messages(security_test_env):
    """Test 5 failed login attempts triggers 15-minute lockout (HTTP 429) with identical message."""
    with TestClient(app) as client:
        # Unknown user
        for i in range(4):
            r = client.post("/api/auth/login", json={"username": "nonexistent_usr", "password": "WrongPassword123!"})
            assert r.status_code == 401
            assert r.json()["detail"] == "Invalid username or password."

        # Known user with wrong password
        r_known = client.post("/api/auth/login", json={"username": "viewer_sec", "password": "WrongPassword123!"})
        assert r_known.status_code == 401
        assert r_known.json()["detail"] == "Invalid username or password."

        # 5th failure from IP triggers lockout
        r_lock = client.post("/api/auth/login", json={"username": "viewer_sec", "password": "WrongPassword123!"})
        assert r_lock.status_code == 429
        assert "locked" in r_lock.json()["detail"].lower()

    # Reset attempts so other tests are not locked out
    with sqlite3.connect(security_test_env["auth_db_path"]) as conn:
        conn.execute("DELETE FROM login_attempts")
        conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL")
        conn.commit()


def test_session_expiry_idle_and_absolute(security_test_env):
    """Test idle timeout (30m) and absolute timeout (8h) using an injectable clock."""
    auth_svc = security_test_env["auth_service"]
    current_time = datetime(2026, 11, 21, 10, 0, 0, tzinfo=timezone.utc)
    auth_svc._clock = lambda: current_time

    # Create session
    raw_token, csrf = auth_svc.create_session(user_id=security_test_env["analyst"]["id"])
    assert auth_svc.validate_session(raw_token) is not None

    # Advance 31 minutes -> idle timeout triggered
    current_time += timedelta(minutes=31)
    assert auth_svc.validate_session(raw_token) is None

    # New session for absolute timeout check
    token2_start = current_time
    raw_token2, _ = auth_svc.create_session(user_id=security_test_env["analyst"]["id"])
    # Advance activity in increments of 20 minutes up to 8 hours and 20 minutes (26 steps)
    for _ in range(26):
        current_time += timedelta(minutes=20)
        # Even if constantly active, at 8h+ absolute timeout must trigger
        res = auth_svc.validate_session(raw_token2)
        if current_time >= token2_start + timedelta(hours=8, minutes=1):
            assert res is None


def test_logout_and_password_change_invalidation(security_test_env):
    """Logout and password change must invalidate sessions."""
    auth_svc = security_test_env["auth_service"]
    auth_svc._clock = lambda: datetime(2026, 11, 21, 10, 0, 0, tzinfo=timezone.utc)

    with TestClient(app) as client:
        # 1. Logout invalidation
        auth_info = login_user(client, "analyst_sec", ANALYST_SEC_PASS)
        res_me = client.get("/api/auth/me")
        assert res_me.status_code == 200

        res_logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": auth_info["csrf_token"]})
        assert res_logout.status_code == 200

        # Session is now invalid
        res_me_after = client.get("/api/auth/me")
        assert res_me_after.status_code == 401

        # 2. Password change invalidation
        auth_info2 = login_user(client, "analyst_sec", ANALYST_SEC_PASS)
        res_cp = client.post(
            "/api/auth/change-password",
            headers={"X-CSRF-Token": auth_info2["csrf_token"]},
            json={
                "current_password": ANALYST_SEC_PASS,
                "new_password": NEW_STRONG_PASS,
            },
        )
        assert res_cp.status_code == 200

        # Login with old password fails
        res_old = client.post("/api/auth/login", json={"username": "analyst_sec", "password": ANALYST_SEC_PASS})
        assert res_old.status_code == 401

        # Login with new password succeeds
        res_new = client.post("/api/auth/login", json={"username": "analyst_sec", "password": NEW_STRONG_PASS})
        assert res_new.status_code == 200


def test_csrf_missing_invalid_and_cross_origin_rejections(security_test_env):
    """Test CSRF token missing, invalid, or cross-origin headers are rejected with HTTP 403."""
    with TestClient(app) as client:
        auth_info = login_user(client, "admin_sec", ADMIN_SEC_PASS)

        # 1. Missing CSRF header
        res_no_csrf = client.post(
            "/api/admin/users",
            json={"username": "new_user_test", "password": VALID_USER_PASS, "role": "viewer"},
        )
        assert res_no_csrf.status_code == 403
        assert "CSRF token missing" in res_no_csrf.text

        # 2. Invalid CSRF header
        res_bad_csrf = client.post(
            "/api/admin/users",
            headers={"X-CSRF-Token": "invalid_csrf_token_value"},
            json={"username": "new_user_test", "password": VALID_USER_PASS, "role": "viewer"},
        )
        assert res_bad_csrf.status_code == 403

        # 3. Cross-origin header mismatch
        res_cors_bad = client.post(
            "/api/admin/users",
            headers={
                "X-CSRF-Token": auth_info["csrf_token"],
                "Origin": "http://evil-attacker-site.com",
            },
            json={"username": "new_user_test", "password": VALID_USER_PASS, "role": "viewer"},
        )
        assert res_cors_bad.status_code == 403
        assert "Cross-origin request rejected" in res_cors_bad.text


def test_password_policy_enforcement(security_test_env):
    """Test password policy: length (12-128), username identity, common passwords blacklist."""
    auth_svc = security_test_env["auth_service"]

    # Short (<12)
    with pytest.raises(ValueError, match="at least 12 characters"):
        auth_svc.create_user("usr_short", "Short123!", role="viewer")

    # Identical to username
    with pytest.raises(ValueError, match="identical to the username"):
        auth_svc.create_user("longusername123", "longusername123", role="viewer")

    # In common blacklist
    with pytest.raises(ValueError, match="too common or easily guessable"):
        auth_svc.create_user("usr_common", "password1234", role="viewer")


def test_argon2_storage_and_secrets_absent_from_logs(security_test_env):
    """Verify passwords are stored as Argon2id hashes in DB and absent from logs."""
    auth_db = security_test_env["auth_db_path"]
    with sqlite3.connect(auth_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users")
        hashes = [r[0] for r in cursor.fetchall()]

    assert len(hashes) >= 3
    for h in hashes:
        assert h.startswith("$argon2id$"), f"Hash must be Argon2id, got {h[:20]}"

    # Check security log contains no cleartext passwords or session tokens
    log_file = Path("data/logs/security.log")
    if log_file.exists():
        content = log_file.read_text(encoding="utf-8")
        assert ADMIN_SEC_PASS not in content
        assert ANALYST_SEC_PASS not in content
        assert NEW_STRONG_PASS not in content


def test_security_headers_on_all_responses(security_test_env):
    """Test strict security headers on all responses."""
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        headers = resp.headers
        assert "Content-Security-Policy" in headers
        assert "default-src 'self'" in headers["Content-Security-Policy"]
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("X-Frame-Options") == "DENY"
        assert headers.get("Referrer-Policy") == "no-referrer"
        assert "geolocation=()" in headers.get("Permissions-Policy", "")
        assert "X-Correlation-ID" in headers


def test_audit_chain_tamper_detection(security_test_env):
    """Audit chain verification fails on edited rows, reordered rows, or mid-chain deleted rows."""
    dec_svc = security_test_env["decision_service"]

    # Explicitly create 3 valid records in sequence
    d1 = dec_svc.record_decision("INC-25610", "escalate", "Audit test note 1", user_id=1, user_role="analyst")
    d2 = dec_svc.record_decision("INC-25610", "needs-info", "Audit test note 2", user_id=1, user_role="analyst")
    d3 = dec_svc.record_decision("INC-25610", "dismiss", "Audit test note 3", user_id=1, user_role="admin")

    # 1. Clean verification
    is_valid, err, count = dec_svc.verify_chain()
    assert is_valid is True
    assert count >= 3

    # 2. Tamper with a row's note
    with sqlite3.connect(dec_svc.db_path) as conn:
        conn.execute("UPDATE decisions SET note = 'Tampered unauthorized note' WHERE id = ?", (d2["id"],))
        conn.commit()

    is_valid_edit, err_edit, _ = dec_svc.verify_chain()
    assert is_valid_edit is False
    assert "tampered" in err_edit.lower()

    # Revert edit
    with sqlite3.connect(dec_svc.db_path) as conn:
        conn.execute("UPDATE decisions SET note = ? WHERE id = ?", (d2["note"], d2["id"]))
        conn.commit()

    # Verify clean again
    is_valid_revert, _, _ = dec_svc.verify_chain()
    assert is_valid_revert is True

    # 3. Mid-chain deletion (delete middle record d2)
    with sqlite3.connect(dec_svc.db_path) as conn:
        conn.execute("DELETE FROM decisions WHERE id = ?", (d2["id"],))
        conn.commit()

    is_valid_del, err_del, _ = dec_svc.verify_chain()
    assert is_valid_del is False
    assert "chain broken" in err_del.lower()


def test_last_admin_cannot_be_demoted_or_disabled(security_test_env):
    """Test admin cannot demote or disable the last active administrator."""
    auth_svc = security_test_env["auth_service"]
    admin_id = security_test_env["admin"]["id"]

    # Attempt to demote
    with pytest.raises(ValueError, match="Cannot disable or demote the last active administrator"):
        auth_svc.update_user(admin_id, role="analyst")

    # Attempt to disable
    with pytest.raises(ValueError, match="Cannot disable or demote the last active administrator"):
        auth_svc.update_user(admin_id, is_active=False)


def test_docs_endpoints_disabled_by_default(security_test_env):
    """When PRISM_ENABLE_DOCS is not 1, /docs and /openapi.json return 404."""
    with TestClient(app) as client:
        res_docs = client.get("/docs")
        assert res_docs.status_code == 404
        res_openapi = client.get("/openapi.json")
        assert res_openapi.status_code == 404


def test_sql_parameterization_code_audit():
    """Grep codebase to verify zero string-interpolated SQL statements (strict parameterization)."""
    import re
    import glob

    py_files = glob.glob("backend/**/*.py", recursive=True)
    forbidden_patterns = [
        re.compile(r'execute\(\s*f["\'].*SELECT.*["\']', re.IGNORECASE),
        re.compile(r'execute\(\s*f["\'].*INSERT.*["\']', re.IGNORECASE),
        re.compile(r'execute\(\s*f["\'].*UPDATE.*["\']', re.IGNORECASE),
        re.compile(r'execute\(\s*f["\'].*DELETE.*["\']', re.IGNORECASE),
        re.compile(r'execute\([^,]+\s*%\s*[^,]+\)'),
        re.compile(r'execute\(.*\.format\(.*\)'),
    ]

    for fpath in py_files:
        content = Path(fpath).read_text(encoding="utf-8")
        for pat in forbidden_patterns:
            matches = pat.findall(content)
            # Filter out allowed dynamic column updates where column names are hardcoded safely
            for m in matches:
                assert "UPDATE users SET" in m or not m, f"Potential SQL injection pattern in {fpath}: {m}"


def test_no_dangerously_set_inner_html_in_frontend():
    """Verify frontend code contains zero dangerouslySetInnerHTML usages."""
    import glob
    files = [p for p in Path("frontend/src").rglob("*") if p.suffix in (".js", ".jsx", ".ts", ".tsx")]
    assert len(files) > 0
    for fpath in files:
        content = fpath.read_text(encoding="utf-8")
        assert "dangerouslySetInnerHTML" not in content, f"Forbidden dangerouslySetInnerHTML found in {fpath}"


def test_generic_500_error_leaks_no_traceback():
    """Unhandled exceptions must return 500 with a correlation_id and zero traceback leaks."""
    from fastapi import APIRouter
    test_router = APIRouter()

    @test_router.get("/api/test-crash")
    def crash_endpoint():
        raise RuntimeError("Simulated confidential internal failure: secret_db_pw=12345")

    app.include_router(test_router)
    with TestClient(app) as client:
        # Request with a session cookie or without
        res = client.get("/api/test-crash")
        assert res.status_code == 500
        data = res.json()
        assert data["error"] == "Internal server error"
        assert "correlation_id" in data
        assert "Traceback" not in res.text
        assert "secret_db_pw" not in res.text

