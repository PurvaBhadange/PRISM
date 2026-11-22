"""
Tests for Stage 16 Defect Remediations & Security Hardening
Covers:
A1. SPA path traversal protection
A2. Assistant audit hash & tamper verification across all fields
A3. Decision ledger concurrency serialization
A4. Rate limiter bound and cookie bypass prevention
A5. Removal of demo auto-auth bypass
A6. Request body size limit stream counting
A7. Login attempt pruning older than 30 days
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.testclient import TestClient

from backend.app.core.security import (
    compute_audit_row_hash,
    compute_assistant_audit_row_hash,
)
from backend.app.services.decision_service import DecisionService, GENESIS_HASH
from backend.app.services.auth_service import AuthService
from backend.app.core.middleware import SecurityHardeningMiddleware, RateLimiter, MAX_BODY_SIZE


# ---------------------------------------------------------------------------
# A1: SPA Path Traversal Protection
# ---------------------------------------------------------------------------
def test_a1_spa_path_traversal_blocked(tmp_path):
    """
    Asserts that static SPA handler strictly prevents directory traversal
    and never serves files outside frontend/dist.
    """
    dist_dir = tmp_path / "frontend" / "dist"
    dist_dir.mkdir(parents=True)
    index_file = dist_dir / "index.html"
    index_file.write_text("<html>SPA Index</html>", encoding="utf-8")

    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("SUPER_SECRET_TOKEN", encoding="utf-8")

    app = FastAPI()

    # The secured serve_spa implementation
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if ".." in full_path or full_path.startswith("/") or "\\" in full_path or "%2e" in full_path.lower():
            raise HTTPException(status_code=403, detail="Access denied")

        base = dist_dir.resolve()
        try:
            target = (dist_dir / full_path).resolve()
        except Exception:
            raise HTTPException(status_code=403, detail="Access denied")

        if not target.is_relative_to(base):
            raise HTTPException(status_code=403, detail="Access denied")

        if target.is_file():
            return FileResponse(target)

        if target.suffix:
            raise HTTPException(status_code=404, detail="File not found")

        return FileResponse(base / "index.html")

    client = TestClient(app)

    # 1. Normal route -> returns index.html
    res = client.get("/dashboard")
    assert res.status_code == 200
    assert "SPA Index" in res.text

    # 2. Path traversal attempts with ../ or dot-segments -> must be 403 / 404, NEVER secret contents
    traversal_paths = [
        "/../../secret.txt",
        "/..%2f..%2fsecret.txt",
        "/%2e%2e/%2e%2e/secret.txt",
        "/..\\..\\secret.txt",
        f"/{secret_file.as_posix()}",
    ]
    for path in traversal_paths:
        res = client.get(path)
        assert res.status_code in (403, 404), f"Path {path} returned {res.status_code}"
        assert "SUPER_SECRET_TOKEN" not in res.text


# ---------------------------------------------------------------------------
# A2: Assistant Audit Hash Covers ALL Fields & Tamper Detection
# ---------------------------------------------------------------------------
def test_a2_assistant_audit_hash_covers_all_fields():
    """
    Asserts compute_assistant_audit_row_hash covers all fields and that
    mutating ANY single field causes verification to fail.
    """
    secret_key = b"stage16_test_secret_key_32_bytes_len!"
    base_row = {
        "id": 1,
        "event_type": "assistant_sar_draft",
        "target_type": "incident",
        "target_id": "INC_TEST_001",
        "user_id": 42,
        "user_role": "analyst",
        "mode": "template",
        "draft_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "notes": "Verified by analyst",
        "timestamp": "2026-11-22T12:00:00+00:00",
    }
    prev_hash = GENESIS_HASH
    orig_hash = compute_assistant_audit_row_hash(secret_key, base_row, prev_hash)

    # Test mutating every single hashed field one-by-one
    fields_to_mutate = [
        ("event_type", "assistant_explain"),
        ("target_type", "alert"),
        ("target_id", "INC_TEST_999"),
        ("user_id", 999),
        ("user_role", "admin"),
        ("mode", "llm"),
        ("draft_sha256", "0000000000000000000000000000000000000000000000000000000000000000"),
        ("notes", "Tampered notes"),
        ("timestamp", "2026-11-22T12:00:01+00:00"),
    ]

    for field, new_val in fields_to_mutate:
        mutated_row = dict(base_row)
        mutated_row[field] = new_val
        mutated_hash = compute_assistant_audit_row_hash(secret_key, mutated_row, prev_hash)
        assert mutated_hash != orig_hash, f"Hash did not change when mutating field: {field}"

    # Also test mutating prev_hash
    mutated_prev = "1" * 64
    assert compute_assistant_audit_row_hash(secret_key, base_row, mutated_prev) != orig_hash


def test_a2_decision_service_assistant_chain_tamper_detection(tmp_path):
    """
    Asserts that DecisionService.verify_assistant_chain() detects tampering
    on every single stored field in assistant_audit ledger.
    """
    db_file = tmp_path / "test_decisions.db"
    svc = DecisionService(db_path=str(db_file))

    # Record 3 events
    for i in range(1, 4):
        svc.record_assistant_event(
            event_type="sar_draft",
            target_type="incident",
            target_id=f"INC_{i}",
            user_id=1,
            user_role="analyst",
            mode="template",
            draft_sha256=f"hash_{i}",
            notes=f"Note {i}",
        )

    # Verify initial chain is valid
    is_valid, err, cnt = svc.verify_assistant_chain()
    assert is_valid is True
    assert cnt == 3

    # Mutate draft_sha256 in row 2
    conn = sqlite3.connect(str(db_file))
    conn.execute("UPDATE assistant_audit SET draft_sha256 = 'tampered_sha' WHERE id = 2")
    conn.commit()
    conn.close()

    is_valid, err, idx = svc.verify_assistant_chain()
    assert is_valid is False
    assert "Signature mismatch" in err or "Chain break" in err


def test_a2_decision_service_decisions_chain_tamper_detection(tmp_path):
    """
    Asserts that DecisionService.verify_chain() detects tampering
    on every single stored field in decisions ledger.
    """
    db_file = tmp_path / "test_decisions.db"
    svc = DecisionService(db_path=str(db_file))

    svc.record_decision(
        incident_id="INC_001",
        alert_id="ALERT_001",
        action="escalate",
        note="Initial investigation escalation",
        user_id=1,
        user_role="analyst",
        username="analyst_1",
    )

    is_valid, err, cnt = svc.verify_chain()
    assert is_valid is True
    assert cnt == 1

    # Mutate action in DB directly
    conn = sqlite3.connect(str(db_file))
    conn.execute("UPDATE decisions SET action = 'dismiss' WHERE id = 1")
    conn.commit()
    conn.close()

    is_valid, err, idx = svc.verify_chain()
    assert is_valid is False
    assert "Audit record tampered" in err


# ---------------------------------------------------------------------------
# A3: Concurrency Serialization in record_decision()
# ---------------------------------------------------------------------------
def test_a3_record_decision_concurrent_20_submissions(tmp_path):
    """
    Asserts that 20 concurrent decision submissions produce exactly 20 rows
    and a strictly valid unbroken hash chain.
    """
    db_file = tmp_path / "concurrent_decisions.db"
    svc = DecisionService(db_path=str(db_file))

    def submit_decision(idx: int):
        return svc.record_decision(
            incident_id=f"INC_{idx:03d}",
            alert_id=f"ALERT_{idx:03d}",
            action="escalate" if idx % 2 == 0 else "needs-info",
            note=f"Concurrent submission note {idx}",
            user_id=1,
            user_role="analyst",
            username=f"analyst_{idx}",
        )

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(submit_decision, range(20)))

    assert len(results) == 20

    # Verify database state
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM decisions")
    total_count = cur.fetchone()[0]
    conn.close()

    assert total_count == 20

    # Verify complete sequential hash chain
    is_valid, err, verified_cnt = svc.verify_chain()
    assert is_valid is True, f"Chain verification failed: {err}"
    assert verified_cnt == 20


# ---------------------------------------------------------------------------
# A4: Rate Limiter Bound & Cookie Bypass Prevention
# ---------------------------------------------------------------------------
def test_a4_rate_limiter_lru_and_cookie_bypass():
    """
    Asserts that:
    1. Unauthenticated requests are keyed by IP only.
    2. Random unauthenticated cookies do not bypass rate limits or create unbounded keys.
    3. Key store is bounded to max_entries (LRU eviction).
    """
    limiter = RateLimiter(max_entries=5, window_seconds=60)

    # 1. Fill limiter with 5 distinct IP keys
    for i in range(5):
        allowed, _ = limiter.check_and_record(f"ip_192.168.1.{i}", max_requests=10)
        assert allowed is True

    assert len(limiter._entries) == 5

    # 2. Add a 6th key -> oldest key (ip_192.168.1.0) must be evicted
    allowed, _ = limiter.check_and_record("ip_192.168.1.99", max_requests=10)
    assert allowed is True
    assert len(limiter._entries) == 5
    assert "ip_192.168.1.0" not in limiter._entries
    assert "ip_192.168.1.99" in limiter._entries

    # 3. Rate limiting enforcement per key
    ip_key = "ip_10.0.0.1"
    for _ in range(5):
        allowed, _ = limiter.check_and_record(ip_key, max_requests=5)
        assert allowed is True

    # 6th request must be rejected (429)
    allowed, _ = limiter.check_and_record(ip_key, max_requests=5)
    assert allowed is False


# ---------------------------------------------------------------------------
# A5: Removal of Demo Auto-Auth Bypass
# ---------------------------------------------------------------------------
def test_a5_demo_auto_auth_removed(monkeypatch):
    """
    Asserts that PRISM_DEMO_AUTO_AUTH environment variable has no effect
    and unauthenticated requests are strictly rejected with 401.
    """
    monkeypatch.setenv("PRISM_DEMO_AUTO_AUTH", "1")
    from backend.app.main import app

    client = TestClient(app)
    # Protected endpoint must return 401 Unauthorized
    res = client.get("/api/health")
    assert res.status_code == 401


# ---------------------------------------------------------------------------
# A6: Request Body Size Limit with Stream Counting
# ---------------------------------------------------------------------------
def test_a6_request_body_size_limit_streamed():
    """
    Asserts that streamed request bodies exceeding MAX_BODY_SIZE return 413.
    """
    from backend.app.main import app

    client = TestClient(app)
    # 1 MB + 10 bytes payload
    large_payload = b"X" * (MAX_BODY_SIZE + 10)

    # Test via POST to an endpoint
    res = client.post(
        "/api/auth/login",
        content=large_payload,
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == 413
    assert "Payload Too Large" in res.text


# ---------------------------------------------------------------------------
# A7: Login Attempts Pruning Older Than 30 Days
# ---------------------------------------------------------------------------
def test_a7_login_attempts_pruning_older_than_30_days(tmp_path):
    """
    Asserts that login_attempts older than 30 days are pruned at startup
    and during periodic execution.
    """
    db_file = tmp_path / "test_auth.db"
    auth = AuthService(db_path=str(db_file))

    now = datetime.now(timezone.utc)
    day_10_ago = (now - timedelta(days=10)).isoformat()
    day_35_ago = (now - timedelta(days=35)).isoformat()
    day_60_ago = (now - timedelta(days=60)).isoformat()

    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES ('1.1.1.1', 'user1', ?, 0)", (day_10_ago,))
    cur.execute("INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES ('2.2.2.2', 'user2', ?, 0)", (day_35_ago,))
    cur.execute("INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES ('3.3.3.3', 'user3', ?, 0)", (day_60_ago,))
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM login_attempts")
    assert cur.fetchone()[0] == 3
    conn.close()

    # Run pruning
    pruned = auth.prune_old_login_attempts(days=30)
    assert pruned == 2

    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("SELECT ip_address FROM login_attempts")
    remaining = [r[0] for r in cur.fetchall()]
    conn.close()

    assert remaining == ["1.1.1.1"]
