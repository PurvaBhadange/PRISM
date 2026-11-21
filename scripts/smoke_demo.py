"""
PRISM End-to-End Demo Smoke Test
Automates comprehensive health and integrity verification for the PRISM surveillance platform.
Validates:
1. System health check (/health)
2. Surveillance macro summary parity against pipeline_summary.json
3. Tier 1 test-partition alert retrieval
4. Incident investigation, deduplicated flow grounding against transactions.parquet
5. Ego-graph topology extraction with node caps
6. Tamper-evident analyst decision logging to isolated temporary database copy with real DB row count immutability
7. Decision validation: POST incident decision with non-member alert_id rejected (HTTP 422)
8. Decision validation: POST alert decision with mismatched incident_id rejected (HTTP 422)
9. Strict compliance narrative safeguards (mandatory disclaimer present; forbidden words absent)
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import secrets
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.app.services.auth_service import AuthService

BASE_URL = os.getenv("PRISM_API_URL", "http://127.0.0.1:8000")

FORBIDDEN_WORDS = ["guilty", "criminal", "convicted", "proven"]
REQUIRED_PHRASES = ["requires analyst review"]

checks_results: List[Tuple[str, str]] = []
SESSION_COOKIE: str = ""
CSRF_TOKEN: str = ""
_EPHEMERAL_AUTH_DIR = None
_START_AUTH_HASH = None
if (ROOT_DIR / "data/auth.db").exists():
    _START_AUTH_HASH = hashlib.sha256((ROOT_DIR / "data/auth.db").read_bytes()).hexdigest()


def record_check(name: str, result: str) -> None:
    checks_results.append((name, result))


def init_session():
    global SESSION_COOKIE, CSRF_TOKEN, _EPHEMERAL_AUTH_DIR
    try:
        auth_db_env = os.getenv("PRISM_AUTH_DB_PATH")
        real_auth = (ROOT_DIR / "data/auth.db").resolve()
        if not auth_db_env or Path(auth_db_env).resolve() == real_auth:
            _EPHEMERAL_AUTH_DIR = tempfile.mkdtemp(prefix="prism_smoke_auth_")
            temp_auth_file = Path(_EPHEMERAL_AUTH_DIR) / "smoke_auth.db"
            if real_auth.exists():
                shutil.copy2(real_auth, temp_auth_file)
            auth_db_env = str(temp_auth_file)
            os.environ["PRISM_AUTH_DB_PATH"] = auth_db_env

        auth = AuthService(db_path=auth_db_env)
        with auth._get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT id FROM users WHERE role IN ('analyst', 'admin') AND is_active = 1")
            row = c.fetchone()
            if row:
                uid = row["id"]
            else:
                rand_pwd = secrets.token_urlsafe(16) + "Aa1!"
                user = auth.create_user("smoke_analyst", rand_pwd, "analyst")
                uid = user["id"]
        raw_token, csrf = auth.create_session(uid)
        SESSION_COOKIE = f"prism_session={raw_token}"
        CSRF_TOKEN = csrf
    except Exception as e:
        print(f"Warning: could not initialize session from local auth.db: {e}")


def http_get(path: str) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    headers = {"User-Agent": "PRISM-SmokeTest/1.0"}
    if SESSION_COOKIE:
        headers["Cookie"] = SESSION_COOKIE
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post(path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "PRISM-SmokeTest/1.0",
        "Origin": BASE_URL,
    }
    if SESSION_COOKIE:
        headers["Cookie"] = SESSION_COOKIE
    if CSRF_TOKEN:
        headers["X-CSRF-Token"] = CSRF_TOKEN
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_smoke_test() -> int:
    init_session()
    print("=" * 70)
    print("PRISM END-TO-END DEMO SMOKE TEST")
    print(f"Target API: {BASE_URL}")
    print("=" * 70)

    # 1. Health check with startup polling
    print("\n[Check 1/9] Probing /health (unauthenticated) and /api/health (authenticated)...")
    start_time = time.time()
    last_err = None
    public_ok = False
    api_health = None
    while time.time() - start_time < 30:
        try:
            # Unauthenticated public health check: no cookies
            req_pub = urllib.request.Request(f"{BASE_URL}/health", headers={"User-Agent": "PRISM-SmokeTest/1.0"})
            with urllib.request.urlopen(req_pub, timeout=5) as resp:
                pub_data = json.loads(resp.read().decode("utf-8"))
                if pub_data == {"status": "ok"}:
                    public_ok = True

            # Authenticated API health check: with session cookie
            api_health = http_get("/api/health")
            if public_ok and api_health.get("datasets_loaded") is True and "operational_model" in api_health:
                break
        except Exception as e:
            last_err = e
            time.sleep(1)

    if not public_ok or not api_health or api_health.get("status") != "healthy":
        print(f"  [FAIL] Failed to reach healthy API at {BASE_URL}: {last_err}")
        print("  Please ensure PRISM backend is running (run ./start_demo.ps1).")
        record_check("System Health Endpoint (/health)", "FAIL")
        return 1

    assert pub_data == {"status": "ok"}, f"Expected {{'status': 'ok'}} from /health, got {pub_data}"
    assert "operational_model" in api_health, "Missing operational_model in /api/health"

    print(f"  [PASS] Health OK: /health returned {pub_data}; /api/health Model: {api_health.get('operational_model')}")
    record_check("System Health Endpoint (/health)", "PASS")

    # 2. Summary parity check against pipeline_summary.json
    print("\n[Check 2/9] Checking /api/summary against pipeline_summary.json...")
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
    record_check("Macro Surveillance Summary Parity against pipeline_summary.json", "PASS")

    # 3. Select Deterministic Live Demo Chain (Tier 1 Test Alert -> Comprehensible Incident 4-12 alerts, <=12 entities -> Entity Ego Graph >=3 nodes, >=2 links)
    print("\n[Check 3/9] Selecting Deterministic Live Demo Chain from Test Partition...")
    alerts_res = http_get("/api/alerts?tier=1&partition=test&page=1&page_size=500")
    items = alerts_res.get("items", [])
    assert len(items) > 0, "No Tier 1 alerts found in test partition!"

    # Sort deterministically by highest ml_score, then alert_id
    items.sort(key=lambda a: (-float(a.get("ml_score") or 0.0), a.get("alert_id", "")))

    selected_chain = None
    relaxation_tiers = [
        {"min_alerts": 4, "max_alerts": 12, "max_ents": 12, "min_nodes": 3, "min_links": 2, "label": "4-12 alerts, <=12 entities, >=3 nodes, >=2 links"},
        {"min_alerts": 2, "max_alerts": 20, "max_ents": 20, "min_nodes": 2, "min_links": 1, "label": "relaxed: 2-20 alerts, <=20 entities, >=2 nodes, >=1 link"},
        {"min_alerts": 1, "max_alerts": 100, "max_ents": 50, "min_nodes": 1, "min_links": 0, "label": "relaxed: 1-100 alerts, <=50 entities"},
    ]

    for r_tier in relaxation_tiers:
        for cand_alert in items:
            c_inc_id = cand_alert.get("incident_id")
            if not c_inc_id:
                continue
            c_inc = http_get(f"/api/incidents/{c_inc_id}")
            n_alerts = len(c_inc.get("alert_ids", []))
            n_ents = len(c_inc.get("entities", []))
            if not (r_tier["min_alerts"] <= n_alerts <= r_tier["max_alerts"]):
                continue
            if n_ents > r_tier["max_ents"]:
                continue

            cand_entities = cand_alert.get("entities", []) + c_inc.get("entities", [])
            for ent in cand_entities:
                g = http_get(f"/api/accounts/{ent}/graph?hops=1&max_nodes=50")
                if len(g.get("nodes", [])) >= r_tier["min_nodes"] and len(g.get("links", [])) >= r_tier["min_links"]:
                    selected_chain = {
                        "alert": cand_alert,
                        "incident": c_inc,
                        "entity": ent,
                        "graph": g,
                        "limit_label": r_tier["label"]
                    }
                    break
            if selected_chain:
                break
        if selected_chain:
            break

    assert selected_chain is not None, "Could not find a valid demo chain!"
    target_alert = selected_chain["alert"]
    alert_id = target_alert["alert_id"]
    inc_detail = selected_chain["incident"]
    inc_id = inc_detail["incident_id"]
    chosen_entity = selected_chain["entity"]
    graph = selected_chain["graph"]
    limit_label = selected_chain["limit_label"]

    detail = http_get(f"/api/alerts/{alert_id}")
    assert detail["alert_id"] == alert_id, "Alert detail ID mismatch"
    assert detail["tier"] == 1, "Alert tier is not 1"
    assert detail["partition"] == "test", "Alert partition is not test"
    sender, receiver = detail["entities"][0], detail["entities"][1]
    print(f"  [PASS] Test Partition Tier 1 Alert verified: {alert_id} ({sender} -> {receiver}, ML Score: {detail.get('ml_score')}, Parent Incident: {inc_id}, Criterion: {limit_label})")
    record_check("Test Partition Tier 1 Alert Retrieval (/api/alerts)", "PASS")

    # 4. Fetch Linked Incident and Validate Deduplicated Flow Against Raw Transactions
    print(f"\n[Check 4/9] Fetching Linked Incident {inc_id} & Verifying Deduplicated Flow against transactions.parquet...")
    assert inc_detail["incident_id"] == inc_id, "Incident ID mismatch"
    assert alert_id in inc_detail.get("alert_ids", []), f"Alert {alert_id} must be in incident {inc_id} alert_ids"
    assert len(inc_detail.get("entities", [])) > 0, "Incident has no member entities"
    assert "test" in inc_detail.get("partitions", []), f"Incident {inc_id} partitions must include 'test'"
    assert inc_detail.get("out_of_sample_alert_count", 0) > 0, "Incident out_of_sample_alert_count must be > 0"
    inc_flow = inc_detail.get("total_flow", 0.0)
    assert inc_flow > 0, f"Incident total_flow must be > 0, got {inc_flow}"

    # Compute sum of DISTINCT member-transaction amount_usd from transactions.parquet independently
    import pandas as pd
    from ml.preprocessing.cleaner import clean_and_sort_transactions

    df_raw = pd.read_parquet(ROOT_DIR / "data/processed/ibm_aml/transactions.parquet")
    df_clean = clean_and_sort_transactions(df_raw, apply_fx=True)

    with open(ROOT_DIR / "data/processed/pipeline_outputs_v2/prism_alerts.json", "r", encoding="utf-8") as f:
        all_alerts_dict = {a["alert_id"]: a for a in json.load(f)}

    edge_txns: Dict[Tuple[str, str], List[Tuple[str, float]]] = {}
    node_txns: Dict[str, List[Tuple[str, float]]] = {}
    for row in df_clean[["transaction_id", "sender_id", "receiver_id", "amount_usd"]].itertuples(index=False):
        tid = str(row[0])
        s = str(row[1])
        r = str(row[2])
        amt = float(row[3])
        edge_txns.setdefault((s, r), []).append((tid, amt))
        node_txns.setdefault(s, []).append((tid, amt))
        node_txns.setdefault(r, []).append((tid, amt))

    inc_member_txns: Dict[str, float] = {}
    for aid in inc_detail["alert_ids"]:
        a = all_alerts_dict.get(aid, {})
        pt = a.get("pattern_type", "")
        src = a.get("source", "")
        ents = a.get("entities", [])
        if src == "ml" or pt == "ML-Detected Anomaly":
            if len(ents) >= 2:
                for tid, amt in edge_txns.get((ents[0], ents[1]), []):
                    inc_member_txns[tid] = amt
        elif pt == "Circular Transaction":
            for i in range(len(ents)):
                u, v = ents[i], ents[(i + 1) % len(ents)]
                for tid, amt in edge_txns.get((u, v), []):
                    inc_member_txns[tid] = amt
        elif pt == "Rapid Layering":
            for i in range(len(ents) - 1):
                u, v = ents[i], ents[i + 1]
                for tid, amt in edge_txns.get((u, v), []):
                    inc_member_txns[tid] = amt
        elif pt == "Smurfing / Structuring":
            target = ents[0]
            for sender_ent in ents[1:]:
                for tid, amt in edge_txns.get((sender_ent, target), []):
                    inc_member_txns[tid] = amt
        elif pt == "Shell Company Funnel":
            target = ents[0]
            for tid, amt in node_txns.get(target, []):
                inc_member_txns[tid] = amt
        elif pt == "Dormant Activation":
            target = ents[0]
            for (u, v), txns in edge_txns.items():
                if u == target:
                    for tid, amt in txns:
                        inc_member_txns[tid] = amt

    calculated_distinct_flow = round(sum(inc_member_txns.values()), 2)
    assert abs(inc_flow - calculated_distinct_flow) < 0.01, (
        f"Incident flow mismatch: API reports {inc_flow}, independent distinct sum is {calculated_distinct_flow}"
    )
    print(f"  [PASS] Incident verified: {inc_id} ({len(inc_detail['entities'])} entities, {len(inc_detail['alert_ids'])} alerts, Partitions: {inc_detail.get('partitions')}, Deduplicated Flow: ${inc_flow:,.2f})")
    record_check("Incident Flow Deduplication Grounding against transactions.parquet", "PASS")

    # 5. Fetch Account Ego-Graph along the Coherent Chain (assert non-trivial >= 3 nodes, >= 2 links)
    print("\n[Check 5/9] Fetching Account Ego-Graph along Coherent Chain...")
    graph = http_get(f"/api/accounts/{chosen_entity}/graph?hops=1&max_nodes=50")
    assert graph["account_id"] == chosen_entity, "Graph target account mismatch"
    assert len(graph.get("nodes", [])) >= 3, f"Ego graph for {chosen_entity} must have >= 3 nodes, got {len(graph.get('nodes', []))}"
    assert len(graph.get("links", [])) >= 2, f"Ego graph for {chosen_entity} must have >= 2 links, got {len(graph.get('links', []))}"
    target_nodes = [n for n in graph["nodes"] if n.get("is_target")]
    assert len(target_nodes) == 1, "Graph must have exactly 1 target node"
    assert len(graph.get("links", [])) <= 150, "Graph links exceeded display threshold"
    print(f"  [PASS] Coherent Chain verified: {alert_id} -> {inc_id} -> {chosen_entity} ({len(graph['nodes'])} nodes, {len(graph['links'])} links)")
    record_check("Account Ego-Graph Topology Extraction (/api/accounts/{id}/graph)", "PASS")

    # 6. Isolated SQLite Decision Audit Test via Real API POST Route & Immutability
    print("\n[Check 6/9] Testing Decision Audit Service on isolated temporary database with Real DB Immutability...")
    import gc
    import hashlib
    import subprocess

    real_db = ROOT_DIR / "data/decisions.db"
    real_auth_file = ROOT_DIR / "data/auth.db"
    real_db_hash_before = hashlib.sha256(real_db.read_bytes()).hexdigest() if real_db.exists() else None
    real_auth_hash_before = hashlib.sha256(real_auth_file.read_bytes()).hexdigest() if real_auth_file.exists() else None
    real_row_count_before = 0
    if real_db.exists():
        with sqlite3.connect(str(real_db)) as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM decisions")
            real_row_count_before = c.fetchone()[0]

    tmp_dir = tempfile.mkdtemp()
    test_proc = None
    try:
        tmp_db = Path(tmp_dir) / "test_decisions.db"
        tmp_auth_db = Path(tmp_dir) / "test_auth.db"
        test_env = os.environ.copy()
        test_env["PRISM_DB_PATH"] = str(tmp_db)
        test_env["PRISM_AUTH_DB_PATH"] = str(tmp_auth_db)
        test_port = 8009
        test_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", str(test_port), "--log-level", "warning"],
            env=test_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        test_url = f"http://127.0.0.1:{test_port}"
        ready = False
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{test_url}/health", timeout=1) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.5)
        assert ready, "Isolated test API instance failed to start on port 8009"

        # Provision analyst session in isolated instance
        iso_auth = AuthService(db_path=str(tmp_auth_db))
        iso_user = iso_auth.create_user("smoke_iso_analyst", secrets.token_urlsafe(16) + "Aa1!", "analyst")
        iso_token, iso_csrf = iso_auth.create_session(iso_user["id"])
        iso_headers = {
            "Content-Type": "application/json",
            "Cookie": f"prism_session={iso_token}",
            "X-CSRF-Token": iso_csrf,
            "Origin": test_url,
        }

        # (a) Post valid decision to isolated instance
        post_data = json.dumps({
            "action": "escalate",
            "note": "Automated smoke test escalation. High-velocity cyclic cluster flagged for SAR draft.",
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{test_url}/api/incidents/{inc_id}/decision",
            data=post_data,
            headers=iso_headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200, f"Decision POST failed with status {resp.status}"
            rec = json.loads(resp.read().decode("utf-8"))

        assert rec["action"] == "escalate", "Recorded decision action mismatch"
        assert rec["user_role"] == "analyst", "User role mismatch"
        assert "timestamp" in rec, "Timestamp missing"

        # Query back via GET /api/audit/logs on isolated instance
        audit_req = urllib.request.Request(
            f"{test_url}/api/audit/logs?incident_id={inc_id}",
            headers={"Cookie": f"prism_session={iso_token}"},
        )
        with urllib.request.urlopen(audit_req, timeout=5) as resp:
            audit_logs = json.loads(resp.read().decode("utf-8"))
        assert any(d["id"] == rec["id"] for d in audit_logs), "Recorded decision not found in isolated audit log!"

        # Verify real database row count and hash are completely unchanged
        real_row_count_after = 0
        if real_db.exists():
            with sqlite3.connect(str(real_db)) as conn:
                c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM decisions")
                real_row_count_after = c.fetchone()[0]
        assert real_row_count_before == real_row_count_after, (
            f"Real database row count changed from {real_row_count_before} to {real_row_count_after}!"
        )
        real_db_hash_after = hashlib.sha256(real_db.read_bytes()).hexdigest() if real_db.exists() else None
        assert real_db_hash_before == real_db_hash_after, "Real decisions.db hash changed during isolated test!"
        real_auth_hash_after = hashlib.sha256(real_auth_file.read_bytes()).hexdigest() if real_auth_file.exists() else None
        assert real_auth_hash_before == real_auth_hash_after, "Real auth.db hash changed during isolated test!"
        print(f"  [PASS] Isolated instance audit log contains posted decision #{rec['id']} and real DBs unchanged ({real_row_count_after} rows).")
        record_check("Decision Service Isolation & Real DB Row Count Immutability", "PASS")

        # 7. Check (b): POST with non-member alert_id is rejected (HTTP 422)
        print("\n[Check 7/9] Testing Decision Validation: Incident Non-Member Alert ID Rejection (HTTP 422)...")
        bad_post_data = json.dumps({
            "action": "escalate",
            "note": "Testing non-member alert rejection",
            "alert_id": "ALERT_NONEXISTENT_99999",
        }).encode("utf-8")
        bad_req = urllib.request.Request(
            f"{test_url}/api/incidents/{inc_id}/decision",
            data=bad_post_data,
            headers=iso_headers,
            method="POST",
        )
        rejected = False
        try:
            with urllib.request.urlopen(bad_req, timeout=5) as resp:
                pass
        except urllib.error.HTTPError as e:
            if e.code == 422:
                rejected = True
        assert rejected, "POST with non-member alert_id was NOT rejected with HTTP 422!"
        print(f"  [PASS] Incident decision POST with non-member alert_id correctly rejected with HTTP 422.")
        record_check("Incident Decision Non-Member Alert Rejection (HTTP 422)", "PASS")

        # 8. Check: Alert POST with mismatched incident_id is rejected (HTTP 422)
        print("\n[Check 8/9] Testing Decision Validation: Alert Mismatched Incident Rejection (HTTP 422)...")
        bad_alert_post = json.dumps({
            "action": "dismiss",
            "note": "Testing mismatched incident rejection",
            "incident_id": "INC-NONEXISTENT-9999",
        }).encode("utf-8")
        bad_alert_req = urllib.request.Request(
            f"{test_url}/api/alerts/{alert_id}/decision",
            data=bad_alert_post,
            headers=iso_headers,
            method="POST",
        )
        alert_rejected = False
        try:
            with urllib.request.urlopen(bad_alert_req, timeout=5) as resp:
                pass
        except urllib.error.HTTPError as e:
            if e.code == 422:
                alert_rejected = True
        assert alert_rejected, "Alert decision POST with mismatched incident_id was NOT rejected with HTTP 422!"
        print(f"  [PASS] Alert decision POST with mismatched incident_id correctly rejected with HTTP 422.")
        record_check("Alert Decision Mismatched Incident Rejection (HTTP 422)", "PASS")

        # Terminate test process
        test_proc.terminate()
        try:
            test_proc.wait(timeout=5)
        except Exception:
            test_proc.kill()
        test_proc = None

    finally:
        if test_proc and test_proc.poll() is None:
            test_proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # 9. Safe Language & Legal Non-Guilt Policy Verification
    print("\n[Check 9/9] Verifying Narrative Grounding & Legal Non-Guilt Safeguards...")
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
    record_check("Compliance Safe Language & Legal Safeguards", "PASS")

    print("\n" + "=" * 70)
    print(f"SMOKE TEST COMPLETE: {len(checks_results)} CHECKS EVALUATED")
    print("=" * 70)
    for idx, (cname, cres) in enumerate(checks_results, 1):
        print(f"  Check {idx:02d}: {cres} - {cname}")
    print("-" * 70)
    passed_cnt = sum(1 for _, r in checks_results if r == "PASS")
    print(f"TOTAL CHECKS: {len(checks_results)} | PASSED: {passed_cnt} | FAILED: {len(checks_results) - passed_cnt}")
    print("=" * 70)

    # Cleanup any ephemeral auth directory created for isolated execution
    if _EPHEMERAL_AUTH_DIR:
        try:
            shutil.rmtree(_EPHEMERAL_AUTH_DIR, ignore_errors=True)
        except Exception:
            pass

    # Final assertion: real auth.db was never touched
    real_auth = ROOT_DIR / "data/auth.db"
    if real_auth.exists() and _START_AUTH_HASH:
        cur_hash = hashlib.sha256(real_auth.read_bytes()).hexdigest()
        assert cur_hash == _START_AUTH_HASH, (
            f"Audit integrity failure: data/auth.db was modified during smoke test! Before: {_START_AUTH_HASH}, After: {cur_hash}"
        )

    return 0


if __name__ == "__main__":
    sys.exit(run_smoke_test())
