"""
PRISM Backend API Test Suite
Verifies all FastAPI surveillance, intelligence, graph, and decision endpoints.
Includes validation error checks and tests confirming summaries contain only verified real IDs.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.data_store import store


@pytest.fixture(scope="module")
def client():
    """Module-scoped test client that runs the lifespan context once."""
    with TestClient(app) as test_client:
        yield test_client


def test_01_health_endpoint(client: TestClient):
    """Verify system health check."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["datasets_loaded"] is True
    assert "operational_model" in data


def test_02_summary_endpoint(client: TestClient):
    """Verify surveillance macro summary metrics."""
    res = client.get("/api/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["total_alerts"] > 0
    assert data["total_incidents"] > 0
    assert "tier_summary" in data
    assert "recurrence_summary" in data
    assert data["tier_summary"]["tier1"] > 0


def test_03_alerts_list_and_filters(client: TestClient):
    """Verify alerts listing, filtering by tier, recurrence, and pagination."""
    # 1. Base listing
    res = client.get("/api/alerts?page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    assert len(data["items"]) == 10
    assert data["page"] == 1

    # 2. Filter by Tier 1
    res_t1 = client.get("/api/alerts?tier=1&page_size=5")
    assert res_t1.status_code == 200
    data_t1 = res_t1.json()
    for item in data_t1["items"]:
        assert item["tier"] == 1

    # 3. Filter by Recurrence Level 3
    res_rec = client.get("/api/alerts?recurrence=3&page_size=5")
    assert res_rec.status_code == 200
    data_rec = res_rec.json()
    for item in data_rec["items"]:
        assert item["escalation"]["level"] == 3


def test_04_alert_detail_and_404(client: TestClient):
    """Verify fetching an individual alert and 404 for unknown IDs."""
    first_alert_id = store.alerts_list[0]["alert_id"]
    res = client.get(f"/api/alerts/{first_alert_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["alert_id"] == first_alert_id
    assert "entities" in data
    assert "ml_score" in data

    # Unknown ID
    res_404 = client.get("/api/alerts/NON_EXISTENT_ALERT_999999")
    assert res_404.status_code == 404


def test_05_incidents_list_and_detail(client: TestClient):
    """Verify incidents listing and detail retrieval with decisions enrichment."""
    # Listing
    res = client.get("/api/incidents?page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    assert len(data["items"]) == 10

    # Detail
    first_inc_id = store.incidents_list[0]["incident_id"]
    res_detail = client.get(f"/api/incidents/{first_inc_id}")
    assert res_detail.status_code == 200
    inc_data = res_detail.json()
    assert inc_data["incident_id"] == first_inc_id
    assert "decisions" in inc_data

    # Unknown ID
    res_404 = client.get("/api/incidents/INC-NONEXISTENT-999")
    assert res_404.status_code == 404


def test_06_account_profile_and_graph(client: TestClient):
    """Verify account overview and ego graph extraction with node caps."""
    first_entity = store.alerts_list[0]["entities"][0]

    # Profile
    res = client.get(f"/api/accounts/{first_entity}")
    assert res.status_code == 200
    acc_data = res.json()
    assert acc_data["account_id"] == first_entity
    assert "total_sent_usd" in acc_data
    assert "counterparties" in acc_data

    # Subgraph (1 hop)
    res_g = client.get(f"/api/accounts/{first_entity}/graph?hops=1&max_nodes=50")
    assert res_g.status_code == 200
    g_data = res_g.json()
    assert g_data["account_id"] == first_entity
    assert g_data["hops"] == 1
    assert len(g_data["nodes"]) <= 50
    assert len(g_data["links"]) <= 150
    target_nodes = [n for n in g_data["nodes"] if n["is_target"]]
    assert len(target_nodes) == 1

    # 404 on nonexistent account
    res_404 = client.get("/api/accounts/UNKNOWN_ACCOUNT_12345")
    assert res_404.status_code == 404


def test_07_alert_explanation(client: TestClient):
    """Verify TreeSHAP explanation endpoint."""
    first_alert_id = store.alerts_list[0]["alert_id"]
    res = client.get(f"/api/alerts/{first_alert_id}/explanation")
    assert res.status_code == 200
    data = res.json()
    assert data["alert_id"] == first_alert_id
    assert len(data["top_shap_features"]) > 0
    assert "caveat" in data
    assert "analyst review" in data["caveat"].lower()


def test_08_model_card(client: TestClient):
    """Verify model card and governance constraints endpoint."""
    res = client.get("/api/model-card")
    assert res.status_code == 200
    data = res.json()
    assert "model_card" in data
    assert "governance_limits" in data
    assert "5.177%" in data["governance_limits"]["base_rate_shift"]


def test_09_incident_summary_evidence_grounding(client: TestClient):
    """
    CRITICAL TEST: Verify template-based evidence summary references
    ONLY alert and transaction IDs that genuinely exist in the datastore,
    and includes the mandatory wording 'requires analyst review'.
    """
    target_inc = store.incidents_list[0]
    inc_id = target_inc["incident_id"]

    res = client.post(f"/api/incidents/{inc_id}/summary", json={})
    assert res.status_code == 200
    data = res.json()

    assert data["incident_id"] == inc_id
    assert data["requires_analyst_review"] is True
    assert "requires analyst review" in data["summary_markdown"]

    # Verify that every referenced alert ID exists in the datastore
    for a_id in data["referenced_alert_ids"]:
        assert a_id in store.alerts_by_id, f"Summary referenced hallucinated alert ID: {a_id}"

    # Verify that every referenced transaction ID exists in the datastore
    valid_txns = set(store.df_clean["transaction_id"].astype(str)) if not store.df_clean.empty else set()
    for t_id in data["referenced_transaction_ids"]:
        assert t_id in valid_txns


def test_10_analyst_decision_audit_trail(client: TestClient):
    """Verify recording and persistence of analyst decision in SQLite."""
    target_inc = store.incidents_list[0]
    inc_id = target_inc["incident_id"]

    # 1. Record decision
    payload = {
        "action": "escalate",
        "note": "Suspicious circular layering structure detected with high out-velocity. Escalating to Senior AML Officer.",
        "analyst_id": "analyst_agent_01",
    }
    res = client.post(f"/api/incidents/{inc_id}/decision", json=payload)
    assert res.status_code == 200
    dec_data = res.json()
    assert dec_data["incident_id"] == inc_id
    assert dec_data["action"] == "escalate"
    assert dec_data["analyst_id"] == "analyst_agent_01"
    assert "timestamp" in dec_data

    # 2. Verify incident detail now includes the recorded decision
    res_inc = client.get(f"/api/incidents/{inc_id}")
    assert res_inc.status_code == 200
    inc_obj = res_inc.json()
    dec_ids = [d["id"] for d in inc_obj["decisions"]]
    assert dec_data["id"] in dec_ids


def test_11_validation_errors(client: TestClient):
    """Verify input validation and 422 HTTP responses on invalid parameters."""
    # Invalid page number (ge=1 required)
    res_page = client.get("/api/alerts?page=0")
    assert res_page.status_code == 422

    # Invalid tier (le=3 required)
    res_tier = client.get("/api/alerts?tier=5")
    assert res_tier.status_code == 422

    # Invalid hops (le=3 required)
    first_entity = store.alerts_list[0]["entities"][0]
    res_hops = client.get(f"/api/accounts/{first_entity}/graph?hops=5")
    assert res_hops.status_code == 422

def test_12_audit_logs_and_alert_decision(client: TestClient):
    """Verify GET /api/audit/logs filter and latest decision on GET /api/alerts/{id}."""
    target_alert = store.alerts_list[0]
    alert_id = target_alert["alert_id"]
    target_inc = store.incidents_list[0]["incident_id"]

    # Post decision with alert_id
    payload = {
        "action": "needs-info",
        "note": "Requesting additional KYC documentation from sender counterparty.",
        "analyst_id": "analyst_kyc",
        "alert_id": alert_id,
    }
    res_post = client.post(f"/api/incidents/{target_inc}/decision", json=payload)
    assert res_post.status_code == 200
    dec_id = res_post.json()["id"]

    # Verify audit logs with alert_id filter
    res_logs = client.get(f"/api/audit/logs?alert_id={alert_id}")
    assert res_logs.status_code == 200
    logs = res_logs.json()
    assert len(logs) >= 1
    assert any(l["id"] == dec_id for l in logs)

    # Verify GET /api/alerts/{alert_id} includes latest_decision
    res_alert = client.get(f"/api/alerts/{alert_id}")
    assert res_alert.status_code == 200
    alert_data = res_alert.json()
    assert alert_data["latest_decision"] is not None
    assert alert_data["latest_decision"]["id"] == dec_id
    assert alert_data["latest_decision"]["action"] == "needs-info"


def test_13_incident_narrative_and_disclaimer_safeguards(client: TestClient):
    """
    CRITICAL TEST: Verify GET /api/incidents/{id}/narrative
    - All IDs exist in actual data
    - Text contains 'requires analyst review'
    - Text NEVER contains guilt-connoting words: 'guilty', 'criminal', 'convicted', 'proven'
    """
    target_inc = store.incidents_list[0]
    inc_id = target_inc["incident_id"]

    res = client.get(f"/api/incidents/{inc_id}/narrative")
    assert res.status_code == 200
    data = res.json()

    markdown = data["summary_markdown"].lower()

    # 1. Mandatory presence check
    assert "requires analyst review" in markdown

    # 2. Strict absence check for forbidden prejudicial words
    forbidden_words = ["guilty", "criminal", "convicted", "proven"]
    for word in forbidden_words:
        assert word not in markdown, f"Forbidden word '{word}' found in incident narrative!"

    # 3. Referenced IDs exist in store
    for a_id in data["referenced_alert_ids"]:
        assert a_id in store.alerts_by_id

    valid_txns = set(store.df_clean["transaction_id"].astype(str)) if not store.df_clean.empty else set()
    for t_id in data["referenced_transaction_ids"]:
        assert t_id in valid_txns


def test_14_step0_enhancements(client: TestClient):
    """
    Step 0 verification:
    - GET /api/alerts/{id}/narrative and POST /api/alerts/{id}/decision
    - partition field in alerts and partition filter in /api/alerts?partition=val
    - typology_details and partition_summary in /api/summary
    - validation metrics in /api/model-card
    """
    target_alert = store.alerts_list[0]
    alert_id = target_alert["alert_id"]

    # 1. Alert direct decision POST
    res_dec = client.post(f"/api/alerts/{alert_id}/decision", json={
        "action": "dismiss",
        "note": "Low risk false positive reviewed.",
        "analyst_id": "analyst_step0"
    })
    assert res_dec.status_code == 200
    assert res_dec.json()["action"] == "dismiss"

    # 2. Alert narrative GET
    res_narr = client.get(f"/api/alerts/{alert_id}/narrative")
    assert res_narr.status_code == 200
    narr_data = res_narr.json()
    assert narr_data["requires_analyst_review"] is True
    assert "requires analyst review" in narr_data["summary_markdown"].lower()

    # 3. Partition filtering on alerts
    res_part = client.get("/api/alerts?partition=val&page_size=5")
    assert res_part.status_code == 200
    part_items = res_part.json()["items"]
    assert len(part_items) > 0
    for it in part_items:
        assert it["partition"] == "val"
        assert it["recurrence_label"] in ["Seen in 1 window", "Seen in 2 windows", "Seen in 3+ windows"]

    # 4. Summary response enhancements
    res_sum = client.get("/api/summary")
    assert res_sum.status_code == 200
    sum_data = res_sum.json()
    assert "typology_details" in sum_data
    assert len(sum_data["typology_details"]) == 5
    assert sum_data["typology_details"][0]["cap"] == 50
    assert "partition_summary" in sum_data
    assert sum_data["partition_summary"]["train"] > 0
    assert sum_data["partition_summary"]["val"] > 0
    assert sum_data["partition_summary"]["test"] > 0

    # 5. Model card validation & test metrics
    res_mc = client.get("/api/model-card")
    assert res_mc.status_code == 200
    mc = res_mc.json()
    assert "operational_model" in mc
    assert "validation_metrics" in mc["operational_model"]
    assert "test_metrics" in mc["operational_model"]
    assert "fraud_prevalence_by_split" in mc["operational_model"]
    assert mc["operational_model"]["validation_metrics"]["precision"] > 0
    assert mc["operational_model"]["validation_metrics"]["recall"] > 0


def test_15_stage5_headline_flow_and_detector_limits(client: TestClient):
    """
    Stage 5 verification:
    - Assert out-of-sample volume > 0 and equals sum of alert flows in val & test computed independently from prism_alerts.json.
    - Assert typology_details badges match 'at least {N} found (search limit {L})'.
    """
    res = client.get("/api/summary")
    assert res.status_code == 200
    data = res.json()
    assert "out_of_sample_summary" in data
    oos = data["out_of_sample_summary"]

    # 1. Assert out-of-sample volume > 0
    assert oos["total_alert_volume"] > 0, "Out-of-sample volume must be > 0"

    # 2. Compute independently from data store / raw alerts
    from pathlib import Path
    alerts_file = Path("data/processed/pipeline_outputs_v2/prism_alerts.json")
    assert alerts_file.exists(), "prism_alerts.json must exist"

    # Sum using store.alerts_list which holds the loaded alerts partitioned by split
    val_flow = sum(float(a.get("total_flow", 0.0)) for a in store.alerts_list if a.get("partition") == "val")
    test_flow = sum(float(a.get("total_flow", 0.0)) for a in store.alerts_list if a.get("partition") == "test")
    expected_oos_flow = round(val_flow + test_flow, 2)

    assert oos["total_alert_volume"] == expected_oos_flow
    assert oos["total_alert_volume"] == 5829863893.24

    # 3. Typology limits badge format check
    typ_details = data["typology_details"]
    circ = next(t for t in typ_details if t["name"] == "Circular Transaction")
    assert "at least 250 found (search limit: 50 emitted)" in circ["badge"]
    layer = next(t for t in typ_details if t["name"] == "Rapid Layering")
    assert "at least 50 found (search limit: 50 emitted)" in layer["badge"]
    funnel = next(t for t in typ_details if t["name"] == "Shell Company Funnel")
    assert "at least 57 found (search limit: 50 emitted)" in funnel["badge"]
    dormant = next(t for t in typ_details if t["name"] == "Dormant Activation")
    assert "at least 1,998 found (search limit: 50 emitted)" in dormant["badge"]
    smurf = next(t for t in typ_details if t["name"] == "Smurfing / Structuring")
    assert "all 24 found emitted" in smurf["badge"]


def test_16_stage5_prism_db_path_env_isolation(client: TestClient, monkeypatch, tmp_path):
    """
    Stage 5 verification:
    - Test that PRISM_DB_PATH environment variable overrides SQLite decisions database path.
    - Verify real data/decisions.db is untouched.
    """
    import hashlib
    from pathlib import Path
    real_db = Path("data/decisions.db")
    hash_before = hashlib.sha256(real_db.read_bytes()).hexdigest() if real_db.exists() else None

    temp_db = tmp_path / "custom_isolated_decisions.db"
    monkeypatch.setenv("PRISM_DB_PATH", str(temp_db))

    # Send a decision via API
    target_alert = store.alerts_list[0]
    alert_id = target_alert["alert_id"]
    res = client.post(f"/api/alerts/{alert_id}/decision", json={
        "action": "dismiss",
        "note": "Isolation test decision under PRISM_DB_PATH override",
        "analyst_id": "test_isolation_analyst",
    })
    assert res.status_code == 200
    assert res.json()["action"] == "dismiss"

    # Verify temp database exists and received the record
    assert temp_db.exists(), "Isolated temporary database should be created"
    from backend.app.services.decision_service import DecisionService
    temp_svc = DecisionService(db_path=str(temp_db))
    records = temp_svc.get_all_decisions()
    assert len(records) >= 1
    assert any(r["analyst_id"] == "test_isolation_analyst" for r in records)

    # Verify real database hash is unchanged
    hash_after = hashlib.sha256(real_db.read_bytes()).hexdigest() if real_db.exists() else None
    assert hash_before == hash_after, "Real decisions.db must be bitwise identical"
