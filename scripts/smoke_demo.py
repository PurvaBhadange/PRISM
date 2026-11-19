"""
PRISM End-to-End Demo Smoke Test
Automates comprehensive health verification for the PRISM surveillance platform.
Validates:
1. System health check (/health)
2. Surveillance macro summary parity against pipeline_summary.json
3. Tier 1 test-partition alert retrieval
4. Incident investigation and entity enrichment
5. Ego-graph topology extraction with node caps
6. Tamper-evident analyst decision logging to isolated temporary database copy
7. Strict compliance narrative safeguards (mandatory disclaimer present; forbidden words absent)
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

BASE_URL = os.getenv("PRISM_API_URL", "http://127.0.0.1:8000")

FORBIDDEN_WORDS = ["guilty", "criminal", "convicted", "proven"]
REQUIRED_PHRASES = ["requires analyst review"]


def http_get(path: str) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "PRISM-SmokeTest/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post(path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "PRISM-SmokeTest/1.0"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_smoke_test() -> int:
    print("=" * 70)
    print("PRISM END-TO-END DEMO SMOKE TEST")
    print(f"Target API: {BASE_URL}")
    print("=" * 70)

    # 1. Health check with startup polling
    print("\n[Step 1/7] Probing /health endpoint (waiting up to 30s if starting)...")
    health = None
    start_time = time.time()
    last_err = None
    while time.time() - start_time < 30:
        try:
            health = http_get("/health")
            if health.get("status") == "healthy" and health.get("datasets_loaded") is True:
                break
        except Exception as e:
            last_err = e
            time.sleep(1)

    if not health or health.get("status") != "healthy":
        print(f"  [FAIL] Failed to reach healthy API at {BASE_URL}: {last_err}")
        print("  Please ensure PRISM backend is running (run ./start_demo.ps1).")
        return 1

    print(f"  [PASS] Health OK (Service: {health.get('service')}, Model: {health.get('operational_model')})")

    # 2. Summary parity check against pipeline_summary.json
    print("\n[Step 2/7] Checking /api/summary against pipeline_summary.json...")
    summary_path = ROOT_DIR / "data/processed/pipeline_outputs_v2/pipeline_summary.json"
    with open(summary_path, "r", encoding="utf-8") as f:
        ground_truth = json.load(f)

    summary = http_get("/api/summary")
    expected_total = ground_truth["tier_summary"]["total"]
    expected_t1 = ground_truth["tier_summary"]["tier1"]
    expected_t2 = ground_truth["tier_summary"]["tier2"]
    expected_t3 = ground_truth["tier_summary"]["tier3"]
    expected_incidents = ground_truth["total_incidents"]

    assert summary["total_alerts"] == expected_total, f"Total alerts mismatch: {summary['total_alerts']} vs {expected_total}"
    assert summary["tier_summary"]["tier1"] == expected_t1, "Tier 1 count mismatch"
    assert summary["tier_summary"]["tier2"] == expected_t2, "Tier 2 count mismatch"
    assert summary["tier_summary"]["tier3"] == expected_t3, "Tier 3 count mismatch"
    assert summary["total_incidents"] == expected_incidents, "Incident count mismatch"
    assert "typology_details" in summary, "Missing typology_details in summary"
    assert len(summary["typology_details"]) == 5, "Expected 5 typology detectors in details"
    print(f"  [PASS] Summary verified: {summary['total_alerts']:,} alerts, {summary['total_incidents']:,} incidents across 3 tiers.")

    # 3. Fetch Tier 1 Alert from Test Partition
    print("\n[Step 3/7] Fetching Tier 1 Alert from Held-Out Test Partition...")
    alerts_res = http_get("/api/alerts?tier=1&partition=test&page=1&page_size=5")
    items = alerts_res.get("items", [])
    assert len(items) > 0, "No Tier 1 alerts found in test partition!"
    target_alert = items[0]
    alert_id = target_alert["alert_id"]
    assert target_alert["tier"] == 1, "Alert tier is not 1"
    assert target_alert["partition"] == "test", "Alert partition is not test"

    # Detail fetch
    detail = http_get(f"/api/alerts/{alert_id}")
    assert detail["alert_id"] == alert_id, "Alert detail ID mismatch"
    assert len(detail.get("entities", [])) >= 2, "Alert must contain sender and receiver entities"
    sender, receiver = detail["entities"][0], detail["entities"][1]
    print(f"  [PASS] Test Partition Tier 1 Alert verified: {alert_id} ({sender} -> {receiver}, ML Score: {detail.get('ml_score')})")

    # 4. Fetch Incident
    print("\n[Step 4/7] Fetching Clustered Incident...")
    incidents_res = http_get("/api/incidents?page=1&page_size=5")
    inc_items = incidents_res.get("items", [])
    assert len(inc_items) > 0, "No incidents returned from /api/incidents"
    inc_id = inc_items[0]["incident_id"]
    inc_detail = http_get(f"/api/incidents/{inc_id}")
    assert inc_detail["incident_id"] == inc_id, "Incident ID mismatch"
    assert len(inc_detail.get("entities", [])) > 0, "Incident has no member entities"
    assert len(inc_detail.get("alert_ids", [])) > 0, "Incident has no linked alert IDs"
    print(f"  [PASS] Incident verified: {inc_id} ({len(inc_detail['entities'])} entities, {len(inc_detail['alert_ids'])} alerts, Flow: ${inc_detail.get('total_flow_usd', 0):,.2f})")

    # 5. Fetch Account Ego-Graph
    print("\n[Step 5/7] Fetching Account Ego-Graph Subgraph...")
    graph = http_get(f"/api/accounts/{sender}/graph?hops=1&max_nodes=50")
    assert graph["account_id"] == sender, "Graph target account mismatch"
    assert len(graph.get("nodes", [])) > 0, "Graph has 0 nodes"
    target_nodes = [n for n in graph["nodes"] if n.get("is_target")]
    assert len(target_nodes) == 1, "Graph must have exactly 1 target node"
    assert len(graph.get("links", [])) <= 150, "Graph links exceeded display threshold"
    print(f"  [PASS] Ego-Graph verified: {sender} ({len(graph['nodes'])} nodes, {len(graph['links'])} links)")

    # 6. Isolated SQLite Decision Audit Test
    print("\n[Step 6/7] Testing Decision Audit Service on isolated temporary database...")
    import gc
    from backend.app.services.decision_service import DecisionService
    tmp_dir = tempfile.mkdtemp()
    try:
        tmp_db = Path(tmp_dir) / "test_decisions.db"
        orig_db = ROOT_DIR / "data/decisions.db"
        if orig_db.exists():
            shutil.copy2(orig_db, tmp_db)

        svc = DecisionService(db_path=str(tmp_db))
        rec = svc.record_decision(
            action="escalate",
            note="Automated smoke test escalation. High-velocity cyclic cluster flagged for SAR draft.",
            analyst_id="smoke_test_analyst",
            alert_id=alert_id,
            incident_id=inc_id,
        )
        assert rec["action"] == "escalate", "Recorded decision action mismatch"
        assert rec["analyst_id"] == "smoke_test_analyst", "Analyst ID mismatch"
        assert "timestamp" in rec, "Timestamp missing"

        # Query back
        audit_logs = svc.get_all_decisions(alert_id=alert_id)
        assert any(d["id"] == rec["id"] for d in audit_logs), "Recorded decision not found in audit trail query"
        print(f"  [PASS] Decision service verified in isolation (Decision ID: {rec['id']}, Timestamp: {rec['timestamp']})")
        del svc
        gc.collect()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # 7. Safe Language & Legal Non-Guilt Policy Verification
    print("\n[Step 7/7] Verifying Narrative Grounding & Legal Non-Guilt Safeguards...")
    # Alert Narrative
    narrative_alert = http_get(f"/api/alerts/{alert_id}/narrative")
    markdown_alert = narrative_alert.get("summary_markdown", "").lower()
    assert narrative_alert.get("requires_analyst_review") is True, "requires_analyst_review must be True"

    for phrase in REQUIRED_PHRASES:
        assert phrase in markdown_alert, f"Mandatory phrase '{phrase}' missing from alert narrative"
    for forbidden in FORBIDDEN_WORDS:
        assert forbidden not in markdown_alert, f"Prejudicial forbidden word '{forbidden}' found in alert narrative!"

    # Incident Narrative
    narrative_inc = http_get(f"/api/incidents/{inc_id}/narrative")
    markdown_inc = narrative_inc.get("summary_markdown", "").lower()
    assert narrative_inc.get("requires_analyst_review") is True, "requires_analyst_review must be True"

    for phrase in REQUIRED_PHRASES:
        assert phrase in markdown_inc, f"Mandatory phrase '{phrase}' missing from incident narrative"
    for forbidden in FORBIDDEN_WORDS:
        assert forbidden not in markdown_inc, f"Prejudicial forbidden word '{forbidden}' found in incident narrative!"

    # TreeSHAP Caveat Check
    explanation = http_get(f"/api/alerts/{alert_id}/explanation")
    caveat = explanation.get("caveat", "").lower()
    for phrase in REQUIRED_PHRASES:
        assert phrase in caveat, f"Mandatory phrase '{phrase}' missing from SHAP caveat"
    for forbidden in FORBIDDEN_WORDS:
        assert forbidden not in caveat, f"Forbidden word '{forbidden}' found in SHAP explanation!"

    print("  [PASS] Compliance language policy verified: 'requires analyst review' present; zero prejudicial words.")

    print("\n" + "=" * 70)
    print("ALL 7 END-TO-END DEMO SMOKE CHECKS PASSED PERFECTLY")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(run_smoke_test())
