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


from backend.app.services.auth_service import AuthService
from backend.app.api.dependencies import set_auth_service
import os
import secrets

_TEST_ANALYST_PASSWORD = secrets.token_urlsafe(16) + "Aa1!"
_TEST_ADMIN_PASSWORD = secrets.token_urlsafe(16) + "Aa1!"

@pytest.fixture(scope="module")
def client():
    """Module-scoped test client that runs the lifespan context once and authenticates as analyst."""
    auth_service = AuthService(db_path=os.environ.get("PRISM_AUTH_DB_PATH"))
    set_auth_service(auth_service)
    try:
        auth_service.create_user("test_backend_analyst", _TEST_ANALYST_PASSWORD, "analyst")
    except ValueError:
        pass

    with TestClient(app, base_url="http://testserver") as test_client:
        login_res = test_client.post("/api/auth/login", json={
            "username": "test_backend_analyst",
            "password": _TEST_ANALYST_PASSWORD
        })
        csrf_token = login_res.json().get("csrf_token", "")
        test_client.headers.update({
            "X-CSRF-Token": csrf_token,
            "Origin": "http://testserver",
        })
        yield test_client


def test_01_health_endpoint(client: TestClient):
    """Verify system health check."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"

    res_api = client.get("/api/health")
    assert res_api.status_code == 200
    data_api = res_api.json()
    assert data_api["status"] == "healthy"
    assert data_api["datasets_loaded"] is True
    assert "operational_model" in data_api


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
    }
    res = client.post(f"/api/incidents/{inc_id}/decision", json=payload)
    assert res.status_code == 200
    dec_data = res.json()
    assert dec_data["incident_id"] == inc_id
    assert dec_data["action"] == "escalate"
    assert dec_data["user_role"] == "analyst"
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
    target_inc_obj = store.incidents_list[0]
    target_inc = target_inc_obj["incident_id"]
    alert_id = target_inc_obj["alert_ids"][0]

    # Post decision with alert_id
    payload = {
        "action": "needs-info",
        "note": "Requesting additional KYC documentation from sender counterparty.",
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


def test_15_stage6_distinct_flow_and_detector_limits(client: TestClient):
    """
    Stage 6 verification:
    - Assert alerted volume <= partition total volume.
    - Assert out-of-sample volume > 0 and equals sum of distinct member transaction amounts.
    - Assert incident aggregate flow (e.g. INC-0001) equals sum of distinct member transactions ($60,784.36).
    - Assert typology_details badges match exact read-only graph counts.
    """
    res = client.get("/api/summary")
    assert res.status_code == 200
    data = res.json()
    assert "out_of_sample_summary" in data
    oos = data["out_of_sample_summary"]

    # 1. Assert out-of-sample volume > 0 and <= partition total
    assert oos["total_alert_volume"] > 0, "Out-of-sample volume must be > 0"
    assert oos["total_partition_volume"] > 0
    assert oos["total_alert_volume"] <= oos["total_partition_volume"], "Alerted volume must be <= partition total"
    assert oos["total_alert_volume"] == 5441915003.89
    assert oos["total_partition_volume"] == 6734387865.66

    # 2. Total alerted distinct volume <= total dataset volume
    assert data["total_alert_volume"] == 49759858760.10
    total_txns_vol = data.get("partition_volume_summary", {}).get("total_volume", {}).get("total", 56939365298.52)
    assert data["total_alert_volume"] <= total_txns_vol

    # 3. Incident aggregate flow deduplication (INC-0001)
    res_inc = client.get("/api/incidents/INC-0001")
    assert res_inc.status_code == 200
    inc_data = res_inc.json()
    assert inc_data["total_flow"] == 60784.36

    # Independently compute from transactions.parquet to verify
    import pandas as pd
    from ml.preprocessing.cleaner import clean_and_sort_transactions
    df_raw = pd.read_parquet("data/processed/ibm_aml/transactions.parquet")
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    inc1_member_alerts = [store.alerts_by_id[aid] for aid in inc_data["alert_ids"] if aid in store.alerts_by_id]
    member_txns = []
    for a in inc1_member_alerts:
        u, v = a["entities"][0], a["entities"][1]
        matching = df_clean[(df_clean["sender_id"] == u) & (df_clean["receiver_id"] == v)]
        member_txns.append(matching)
    expected_inc_flow = round(pd.concat(member_txns).drop_duplicates(subset=["transaction_id"])["amount_usd"].sum(), 2)
    assert inc_data["total_flow"] == expected_inc_flow

    # 4. Typology limits badge format checks
    typ_details = data["typology_details"]
    circ = next(t for t in typ_details if t["name"] == "Circular Transaction")
    assert "50 emitted (cap: 50)" in circ["badge"]
    assert "183 cycles examined" in circ["badge"]
    assert "63 rejected by CV > 0.50" in circ["badge"]
    assert "118,629 SCCs excluded by size bound" in circ["badge"]

    layer = next(t for t in typ_details if t["name"] == "Rapid Layering")
    assert "18 emitted; inspected first 500 of 24,336 eligible nodes" in layer["badge"]
    assert "50 met $1k floor, 18 passed 50%-110% ratio" in layer["badge"]
    assert "search limit: 50 emitted" not in layer["badge"]

    funnel = next(t for t in typ_details if t["name"] == "Shell Company Funnel")
    assert "50 emitted (cap: 50); 57 qualified from 274 candidates (in-deg >= 3, out-deg >= 1)" == funnel["badge"]

    dormant = next(t for t in typ_details if t["name"] == "Dormant Activation")
    assert "50 emitted (cap: 50); 389 qualified at >= $5k post-gap flow from 1,557 accounts with >= 7-day dormancy" == dormant["badge"]

    smurf = next(t for t in typ_details if t["name"] == "Smurfing / Structuring")
    assert "all 24 found emitted" in smurf["badge"]
    assert "min 4 senders in $5k-$10k band" in smurf["badge"]

    # 5. Tier 1 volume summary check
    vol_summary = data.get("partition_volume_summary", {})
    t1_distinct_vol = vol_summary.get("tier1_distinct_volume", {})
    assert t1_distinct_vol.get("oos") == 183674531.02
    assert vol_summary.get("tier1_distinct_share", {}).get("oos") == 0.0273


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
    })
    assert res.status_code == 200
    assert res.json()["action"] == "dismiss"

    # Verify temp database exists and received the record
    assert temp_db.exists(), "Isolated temporary database should be created"
    from backend.app.services.decision_service import DecisionService
    temp_svc = DecisionService(db_path=str(temp_db))
    records = temp_svc.get_all_decisions()
    assert len(records) >= 1
    assert any(r["note"] == "Isolation test decision under PRISM_DB_PATH override" for r in records)

    # Verify real database hash is unchanged
    hash_after = hashlib.sha256(real_db.read_bytes()).hexdigest() if real_db.exists() else None
    assert hash_before == hash_after, "Real decisions.db must be bitwise identical"


def test_17_real_database_untouched():
    """Verify that the operational data/decisions.db remains strictly untouched (0 rows or unchanged hash)."""
    import sqlite3
    from pathlib import Path
    real_db = Path("data/decisions.db")
    if real_db.exists():
        with sqlite3.connect(str(real_db)) as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM decisions")
            count = c.fetchone()[0]
            assert count == 0, f"Real data/decisions.db must remain untouched with 0 rows, found {count}"


def test_18_incident_decision_membership_validation(client: TestClient):
    """
    Verify POST /api/incidents/{incident_id}/decision:
    - Rejects with HTTP 422 if alert_id is not a member of that incident.
    - Accepts with HTTP 200 if alert_id is a valid member.
    """
    target_inc = store.incidents_list[0]
    inc_id = target_inc["incident_id"]
    valid_alert_id = target_inc["alert_ids"][0]

    # 1. Non-member alert ID rejection (HTTP 422)
    fake_alert_id = "ALERT_NONEXISTENT_99999"
    res_invalid = client.post(
        f"/api/incidents/{inc_id}/decision",
        json={
            "action": "escalate",
            "note": "Testing non-member alert rejection",
            "alert_id": fake_alert_id,
        },
    )
    assert res_invalid.status_code == 422
    assert "not a member" in res_invalid.json()["detail"]

    # 2. Valid member alert ID acceptance (HTTP 200)
    res_valid = client.post(
        f"/api/incidents/{inc_id}/decision",
        json={
            "action": "escalate",
            "note": "Testing valid member alert acceptance",
            "alert_id": valid_alert_id,
        },
    )
    assert res_valid.status_code == 200
    assert res_valid.json()["alert_id"] == valid_alert_id


def test_19_alert_decision_membership_validation(client: TestClient):
    """
    Verify POST /api/alerts/{alert_id}/decision:
    - Rejects with HTTP 422 if incident_id does not contain this alert.
    - Accepts with HTTP 200 if incident_id is a valid parent incident.
    """
    target_inc = store.incidents_list[0]
    inc_id = target_inc["incident_id"]
    alert_id = target_inc["alert_ids"][0]

    # 1. Mismatched incident ID rejection (HTTP 422)
    mismatched_inc_id = "INC-NONEXISTENT-9999"
    res_mismatched = client.post(
        f"/api/alerts/{alert_id}/decision",
        json={
            "action": "dismiss",
            "note": "Testing mismatched incident rejection",
            "incident_id": mismatched_inc_id,
        },
    )
    assert res_mismatched.status_code == 422
    assert "not a member" in res_mismatched.json()["detail"]

    # 2. Valid matched incident ID acceptance (HTTP 200)
    res_matched = client.post(
        f"/api/alerts/{alert_id}/decision",
        json={
            "action": "dismiss",
            "note": "Testing matched incident acceptance",
            "incident_id": inc_id,
        },
    )
    assert res_matched.status_code == 200
    assert res_matched.json()["incident_id"] == inc_id


def test_20_stage10_linkage_partitions_and_typology_fields(client: TestClient):
    """
    Verify Stage 10 additions:
    1. Alert detail exposes linked parent incident_id.
    2. Incident detail and listing expose partitions and out_of_sample_alert_count.
    3. Typology table details expose eligible, inspected, qualified, emitted, alert_cap, inspection_limit.
    4. Model card exposes false_positive_rate, raw_benchmark_prevalence, and illustrative_precision.
    """
    # 1. Alert detail exposes incident_id
    res_alert = client.get("/api/alerts/ALERT_ML_00001")
    assert res_alert.status_code == 200
    alert_data = res_alert.json()
    assert alert_data["alert_id"] == "ALERT_ML_00001"
    assert alert_data["incident_id"] == "INC-25493"

    # 2. Incident detail exposes partitions and out-of-sample alert count
    res_inc = client.get("/api/incidents/INC-25493")
    assert res_inc.status_code == 200
    inc_data = res_inc.json()
    assert inc_data["incident_id"] == "INC-25493"
    assert "test" in inc_data["partitions"]
    assert inc_data["out_of_sample_alert_count"] > 0
    assert "ALERT_ML_00001" in inc_data["alert_ids"]

    # 3. Incident listing partition filtering
    res_inc_oos = client.get("/api/incidents?partition=oos")
    assert res_inc_oos.status_code == 200
    oos_data = res_inc_oos.json()
    assert oos_data["total"] == 9926
    for item in oos_data["items"]:
        assert item["out_of_sample_alert_count"] > 0

    # 4. Summary typology table fields
    res_sum = client.get("/api/summary")
    assert res_sum.status_code == 200
    sum_data = res_sum.json()
    typos = {t["name"]: t for t in sum_data["typology_details"]}
    assert "Circular Transaction" in typos
    circ = typos["Circular Transaction"]
    assert circ["eligible"] == "118,666 SCCs"
    assert circ["inspected"] == "37 SCCs (183 cycles)"
    assert circ["qualified"] == "50 (cap)"
    assert circ["emitted"] == 50
    assert circ["alert_cap"] == 50
    assert circ["inspection_limit"] == "SCC [3, 150]"

    layer = typos["Rapid Layering"]
    assert layer["eligible"] == "24,336"
    assert layer["inspected"] == "500"
    assert layer["qualified"] == "18"
    assert layer["emitted"] == 18
    assert layer["alert_cap"] == 50
    assert layer["inspection_limit"] == "500 nodes"

    # 5. Model card false positive rate and illustrative precision
    res_mc = client.get("/api/model-card")
    assert res_mc.status_code == 200
    mc_data = res_mc.json()
    t_metrics = mc_data["operational_model"]["test_metrics"]
    assert t_metrics["false_positive_rate"] == 0.4113
    assert t_metrics["raw_benchmark_prevalence"] == 0.00103
    assert t_metrics["illustrative_precision_at_raw_prevalence"] == 0.0022
    assert "uncalibrated_scores" in mc_data["governance_limits"]
    assert "Scores are uncalibrated" in mc_data["governance_limits"]["uncalibrated_scores"]


def test_21_stage11_incidents_scope_and_demo_chain(client: TestClient):
    """Verify Stage 11: default incidents out-of-sample scope (9,926), train-only (15,757), all (25,683), and demo chain."""
    # 1. Default scope: GET /api/incidents without params
    res_default = client.get("/api/incidents?page=1&page_size=50")
    assert res_default.status_code == 200
    def_data = res_default.json()
    assert def_data["total"] == 9926, f"Expected 9,926 out-of-sample incidents by default, got {def_data['total']}"
    for inc in def_data["items"]:
        parts = inc.get("partitions", [])
        assert ("val" in parts or "test" in parts), f"Default incident {inc['incident_id']} has no out-of-sample partition: {parts}"
        assert inc.get("out_of_sample_alert_count", 0) > 0

    # 2. Training-only scope: GET /api/incidents?partition=train
    res_train = client.get("/api/incidents?partition=train&page=1&page_size=50")
    assert res_train.status_code == 200
    train_data = res_train.json()
    assert train_data["total"] == 15757, f"Expected 15,757 training-only incidents, got {train_data['total']}"
    for inc in train_data["items"]:
        assert inc.get("partitions") == ["train"], f"Train-only incident has unexpected partitions: {inc.get('partitions')}"
        assert inc.get("out_of_sample_alert_count", 0) == 0

    # 3. All scope: GET /api/incidents?partition=all
    res_all = client.get("/api/incidents?partition=all&page=1&page_size=50")
    assert res_all.status_code == 200
    all_data = res_all.json()
    assert all_data["total"] == 25683, f"Expected 25,683 all incidents, got {all_data['total']}"

    # 4. Deterministic demo chain
    res_a = client.get("/api/alerts/ALERT_ML_00265")
    assert res_a.status_code == 200
    a_data = res_a.json()
    assert a_data["tier"] == 1
    assert a_data["partition"] == "test"
    assert a_data["incident_id"] == "INC-25610"

    res_inc = client.get("/api/incidents/INC-25610")
    assert res_inc.status_code == 200
    inc_data = res_inc.json()
    assert len(inc_data["alert_ids"]) == 12
    assert len(inc_data["entities"]) == 12
    assert "ALERT_ML_00265" in inc_data["alert_ids"]

    res_g = client.get("/api/accounts/241121-80F01B390/graph?hops=1&max_nodes=50")
    assert res_g.status_code == 200
    g_data = res_g.json()
    assert len(g_data["nodes"]) >= 3
    assert len(g_data["links"]) >= 2


def test_22_stage11_regression_alerts_max_page_size(client: TestClient):
    """
    Regression test for Stage 11:
    - /api/alerts?tier=1&partition=test&page=1&page_size=500 must return HTTP 200 with all items cleanly serialized
      (including rule alerts that lack ml_score and algorithm), NEVER HTTP 500.
    - Exceeding max page_size (e.g. 501) or page_size < 1 must return HTTP 422 with validation error, NEVER 500.
    """
    # 1. Exact query string from smoke_demo Check 3
    res = client.get("/api/alerts?tier=1&partition=test&page=1&page_size=500")
    assert res.status_code == 200, f"Expected 200 OK, got {res.status_code}: {res.text[:500]}"
    data = res.json()
    assert data["total"] > 0
    assert len(data["items"]) == min(data["total"], 500)
    # Verify rule alerts with null ml_score/algorithm are present and cleanly serialized
    rule_items = [it for it in data["items"] if it.get("source") == "rule"]
    assert len(rule_items) > 0, "Expected rule alerts in Tier 1 test partition"
    for r in rule_items:
        assert r["ml_score"] is None
        assert r["algorithm"] is None

    # 2. Page size boundary validation: page_size > 500 must return HTTP 422, NEVER 500
    res_overflow = client.get("/api/alerts?tier=1&partition=test&page=1&page_size=501")
    assert res_overflow.status_code == 422, f"Expected 422 for page_size=501, got {res_overflow.status_code}"

    # 3. Page size boundary validation: page_size < 1 must return HTTP 422, NEVER 500
    res_underflow = client.get("/api/alerts?tier=1&partition=test&page=1&page_size=0")
    assert res_underflow.status_code == 422, f"Expected 422 for page_size=0, got {res_underflow.status_code}"


def test_23_stage14_audit_verify_dual_chains(client: TestClient):
    """
    Stage 14 verification test:
    - Asserts GET /api/audit/verify requires admin role (403 for analyst).
    - Asserts GET /api/audit/verify checks both decisions and assistant_audit chains.
    - Confirms is_valid, decisions_valid, assistant_valid, records_evaluated, head_hash, and assistant_head_hash.
    """
    # 1. Non-admin forbidden
    res_forbidden = client.get("/api/audit/verify")
    assert res_forbidden.status_code == 403, f"Expected 403 for analyst, got {res_forbidden.status_code}"

    # 2. Authenticate as admin
    auth_service = AuthService(db_path=os.environ.get("PRISM_AUTH_DB_PATH"))
    try:
        auth_service.create_user("test_admin_verifier", _TEST_ADMIN_PASSWORD, "admin")
    except ValueError:
        pass

    admin_login = client.post("/api/auth/login", json={
        "username": "test_admin_verifier",
        "password": _TEST_ADMIN_PASSWORD
    })
    assert admin_login.status_code == 200
    csrf = admin_login.json().get("csrf_token", "")
    admin_headers = {
        "X-CSRF-Token": csrf,
        "Origin": "http://testserver",
    }

    res_admin = client.get("/api/audit/verify", headers=admin_headers)
    assert res_admin.status_code == 200
    data = res_admin.json()
    assert data["is_valid"] is True
    assert data["decisions_valid"] is True
    assert data["assistant_valid"] is True
    assert "records_evaluated" in data
    assert "head_hash" in data
    assert "assistant_head_hash" in data

    # 3. Record an assistant event and verify both chains are re-verified
    store.decision_service.record_assistant_event(
        event_type="alert_review",
        target_type="alert",
        target_id="ALERT_ML_00001",
        user_id=1,
        user_role="analyst",
        mode="template",
        draft_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        notes="Stage 14 dual-chain verification test note",
    )

    res_after = client.get("/api/audit/verify", headers=admin_headers)
    assert res_after.status_code == 200
    data_after = res_after.json()
    assert data_after["is_valid"] is True
    assert data_after["assistant_valid"] is True
    assert data_after["assistant_records_evaluated"] >= 1
    assert data_after["assistant_head_hash"] != "0000000000000000000000000000000000000000000000000000000000000000"

    # Switch client session back to analyst
    client.post("/api/auth/login", json={
        "username": "test_backend_analyst",
        "password": _TEST_ANALYST_PASSWORD
    })


def test_24_real_auth_db_untouched():
    """Verify that the real data/auth.db file was completely untouched by backend tests."""
    import hashlib
    import sqlite3
    from pathlib import Path
    from tests.conftest import _INITIAL_AUTH_DB_HASH
    real_auth = Path(__file__).resolve().parent.parent / "data/auth.db"
    assert real_auth.exists(), "data/auth.db missing"
    with open(real_auth, "rb") as f:
        current_hash = hashlib.sha256(f.read()).hexdigest()
    assert current_hash == _INITIAL_AUTH_DB_HASH, (
        f"Real auth.db hash changed during pytest run: start={_INITIAL_AUTH_DB_HASH}, current={current_hash}"
    )
    with sqlite3.connect(str(real_auth)) as conn:
        c = conn.cursor()
        c.execute("SELECT username FROM users ORDER BY id")
        users = [r[0] for r in c.fetchall()]
        assert users == ["admin_demo", "analyst_demo", "viewer_demo"], f"Unexpected users in real auth.db: {users}"
        c.execute("SELECT COUNT(*) FROM sessions")
        sess_count = c.fetchone()[0]
        assert sess_count == 0, f"Real auth.db has {sess_count} sessions!"




