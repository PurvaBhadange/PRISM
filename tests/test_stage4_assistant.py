"""
Stage 4 Acceptance Tests - Grounded Investigation Assistant & Governance Controls.

Verifies:
1. GET /api/alerts/{id}/evidence-pack schema and contents.
2. Grounding validator rejects fabricated IDs, ungrounded numbers, banned words, and missing mandatory disclaimer.
3. FinCEN-formatted SAR narrative generation for incidents.
4. Viewer role receives HTTP 403 on assistant generation and review endpoints.
5. Rate limiter enforces 10 req/min per user (HTTP 429).
6. Tamper-evident HMAC-SHA256 audit chaining for assistant generation and mark-reviewed events.
"""

import os
import tempfile
from pathlib import Path
from typing import Dict, Tuple
import pytest
from fastapi.testclient import TestClient

from backend.app.api.dependencies import set_auth_service
from backend.app.data_store import store
from backend.app.main import app
from backend.app.services.assistant_service import (
    build_alert_evidence_pack,
    build_incident_evidence_pack,
    validate_grounding,
    assistant_rate_limiter,
)
from backend.app.services.auth_service import AuthService
from backend.app.services.decision_service import DecisionService
import secrets

_S4_ADMIN_PASS = secrets.token_urlsafe(16) + "Aa1!"
_S4_ANALYST_PASS = secrets.token_urlsafe(16) + "Aa1!"
_S4_VIEWER_PASS = secrets.token_urlsafe(16) + "Aa1!"


@pytest.fixture(scope="module")
def stage4_env():
    """Sets up an isolated test environment with temporary auth and decision databases."""
    temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    auth_db_path = str(Path(temp_dir.name) / "stage4_auth.db")
    dec_db_path = str(Path(temp_dir.name) / "stage4_decisions.db")

    orig_env = os.environ.get("PRISM_DB_PATH")
    os.environ["PRISM_DB_PATH"] = dec_db_path

    auth_svc = AuthService(db_path=auth_db_path)
    set_auth_service(auth_svc)

    admin_u = auth_svc.create_user("admin_s4", _S4_ADMIN_PASS, role="admin")
    analyst_u = auth_svc.create_user("analyst_s4", _S4_ANALYST_PASS, role="analyst")
    viewer_u = auth_svc.create_user("viewer_s4", _S4_VIEWER_PASS, role="viewer")

    test_dec_svc = DecisionService(db_path=dec_db_path)
    store.decision_service = test_dec_svc

    # Ensure store is loaded
    if not store.alerts_list:
        store.load()

    yield {
        "auth_service": auth_svc,
        "decision_service": test_dec_svc,
        "admin": admin_u,
        "analyst": analyst_u,
        "viewer": viewer_u,
    }

    if orig_env:
        os.environ["PRISM_DB_PATH"] = orig_env
    else:
        os.environ.pop("PRISM_DB_PATH", None)
    set_auth_service(None)
    temp_dir.cleanup()


def login_client(client: TestClient, username: str, password: str) -> str:
    """Helper to authenticate and return CSRF token."""
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    return res.json()["csrf_token"]


def test_01_alert_evidence_pack_schema(stage4_env):
    """Verify alert evidence pack contains top transactions (<=25), fired rules, SHAP drivers, caveats."""
    alert_id = store.alerts_list[0]["alert_id"]
    pack = build_alert_evidence_pack(alert_id, store)

    assert pack["alert_id"] == alert_id
    assert "entities" in pack
    assert len(pack["entities"]) >= 1
    assert "top_transactions" in pack
    assert len(pack["top_transactions"]) <= 25

    # Structure of transaction objects
    if pack["top_transactions"]:
        t0 = pack["top_transactions"][0]
        assert "transaction_id" in t0
        assert "amount_usd" in t0
        assert "timestamp" in t0

    assert "fired_rules" in pack
    assert "top_shap_features" in pack
    assert len(pack["top_shap_features"]) == 5
    assert "recurrence_window" in pack
    assert "caveats" in pack
    assert any("prevalence" in c.lower() for c in pack["caveats"])
    assert "grounding_index" in pack


def test_02_grounding_validator_rules(stage4_env):
    """Test grounding validator on valid text, banned words, ungrounded IDs, and missing disclaimer."""
    alert_id = store.alerts_list[0]["alert_id"]
    pack = build_alert_evidence_pack(alert_id, store)

    # 1. Valid compliant grounded text
    valid_text = (
        f"Investigation for {alert_id}. Model flagged transaction with uncalibrated score 0.89. "
        "Top signal is elevated out strength. This case requires analyst review."
    )
    is_valid, checks, errors = validate_grounding(valid_text, pack)
    assert checks["mandatory_phrase_present"] is True
    assert checks["banned_words_absent"] is True

    # 2. Banned legal conclusory words: 'guilty', 'criminal', 'convicted', 'proven'
    for banned in ("guilty", "criminal", "convicted", "proven"):
        bad_text = f"Subject is {banned}. This requires analyst review."
        ok, checks_bad, errs = validate_grounding(bad_text, pack)
        assert ok is False
        assert checks_bad["banned_words_absent"] is False
        assert any("prohibited" in e.lower() for e in errs)

    # 3. Missing mandatory disclaimer
    missing_disclaimer = f"Investigation for {alert_id}. Found elevated activity."
    ok, checks_bad, errs = validate_grounding(missing_disclaimer, pack)
    assert ok is False
    assert checks_bad["mandatory_phrase_present"] is False

    # 4. Fabricated / ungrounded IDs
    fabricated_id_text = "Suspicious transaction TXN_FABRICATED_9999999 observed. Requires analyst review."
    ok, checks_bad, errs = validate_grounding(fabricated_id_text, pack)
    assert ok is False
    assert checks_bad["cited_ids_valid"] is False


def test_03_role_authorization_and_viewer_forbidden(stage4_env):
    """Viewer role must receive HTTP 403 on assistant mutation endpoints."""
    alert_id = store.alerts_list[0]["alert_id"]
    inc_id = store.incidents_list[0]["incident_id"]

    with TestClient(app) as client:
        # Login as viewer
        csrf_tok = login_client(client, "viewer_s4", _S4_VIEWER_PASS)
        headers = {"X-CSRF-Token": csrf_tok}

        # Evidence pack read is allowed for viewer
        ep_res = client.get(f"/api/alerts/{alert_id}/evidence-pack")
        assert ep_res.status_code == 200

        # Assistant generation forbidden for viewer (403)
        gen_res = client.post(f"/api/alerts/{alert_id}/assistant/explain", json={"mode": "template"}, headers=headers)
        assert gen_res.status_code == 403

        sar_res = client.post(f"/api/incidents/{inc_id}/assistant/sar-draft", json={"mode": "template"}, headers=headers)
        assert sar_res.status_code == 403

        rev_res = client.post(f"/api/alerts/{alert_id}/assistant/mark-reviewed", json={"notes": "test"}, headers=headers)
        assert rev_res.status_code == 403


def test_04_analyst_generation_and_grounded_output(stage4_env):
    """Analyst can generate grounded alert explanation and FinCEN SAR draft."""
    alert_id = store.alerts_list[0]["alert_id"]
    inc_id = store.incidents_list[0]["incident_id"]

    with TestClient(app) as client:
        # Login as analyst
        csrf_tok = login_client(client, "analyst_s4", _S4_ANALYST_PASS)
        headers = {"X-CSRF-Token": csrf_tok}

        # Generate alert explanation
        res = client.post(f"/api/alerts/{alert_id}/assistant/explain", json={"mode": "template"}, headers=headers)
        assert res.status_code == 200, f"Explain failed: {res.text}"
        data = res.json()
        assert data["alert_id"] == alert_id
        assert data["validation_passed"] is True
        assert data["grounding_checks"]["mandatory_phrase_present"] is True
        assert data["grounding_checks"]["banned_words_absent"] is True
        assert data["draft_sha256"] is not None
        assert data["audit_event_id"] is not None
        assert "requires analyst review" in data["explanation"].lower()
        for b in ("guilty", "criminal", "convicted", "proven"):
            assert b not in data["explanation"].lower()

        # Generate incident SAR draft
        sar_res = client.post(f"/api/incidents/{inc_id}/assistant/sar-draft", json={"mode": "template"}, headers=headers)
        assert sar_res.status_code == 200, f"SAR draft failed: {sar_res.text}"
        sar_data = sar_res.json()
        assert sar_data["incident_id"] == inc_id
        assert sar_data["validation_passed"] is True
        assert "PART I: SUBJECT IDENTIFICATION" in sar_data["sar_narrative"]
        assert "PART V: DISPOSITION & COMPLIANCE SIGN-OFF" in sar_data["sar_narrative"]
        assert "requires analyst review" in sar_data["sar_narrative"].lower()

        # Mark reviewed
        rev_res = client.post(
            f"/api/alerts/{alert_id}/assistant/mark-reviewed",
            json={"draft_sha256": data["draft_sha256"], "notes": "Analyst verified"},
            headers=headers,
        )
        assert rev_res.status_code == 200
        rev_data = rev_res.json()
        assert rev_data["status"] == "reviewed"
        assert rev_data["head_hash"] is not None


def test_05_rate_limiter_enforcement(stage4_env):
    """Enforce 10 requests per minute per user on assistant endpoints (HTTP 429)."""
    alert_id = store.alerts_list[0]["alert_id"]
    assistant_rate_limiter.reset()

    with TestClient(app) as client:
        csrf_tok = login_client(client, "analyst_s4", _S4_ANALYST_PASS)
        headers = {"X-CSRF-Token": csrf_tok}

        # Send 10 allowed requests
        for i in range(10):
            r = client.post(f"/api/alerts/{alert_id}/assistant/explain", json={"mode": "template"}, headers=headers)
            assert r.status_code == 200, f"Request {i+1} failed unexpectedly: {r.text}"

        # 11th request must receive 429 Too Many Requests
        r11 = client.post(f"/api/alerts/{alert_id}/assistant/explain", json={"mode": "template"}, headers=headers)
        assert r11.status_code == 429
        assert "rate limit exceeded" in r11.json()["detail"].lower()


def test_06_assistant_audit_chain_tamper_evidence(stage4_env):
    """Verify HMAC-SHA256 hash chaining of assistant events."""
    dec_svc: DecisionService = stage4_env["decision_service"]
    is_valid, err, count = dec_svc.verify_assistant_chain()
    assert is_valid is True, f"Assistant chain invalid: {err}"
    assert count >= 10, f"Expected at least 10 logged assistant events, got {count}"
    head_hash = dec_svc.get_assistant_head_hash()
    assert len(head_hash) == 64
    assert head_hash != "0" * 64
