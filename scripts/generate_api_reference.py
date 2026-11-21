"""
PRISM API Reference Documentation Generator
Queries the live FastAPI application and serializes exact, real JSON response payloads
into docs/API_REFERENCE.md with zero hand-typed or synthetic mock numbers across all 16 application routes.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_temp_dir = tempfile.TemporaryDirectory()
os.environ["PRISM_DB_PATH"] = str(Path(_temp_dir.name) / "doc_gen_decisions.db")

from backend.app.main import app
from backend.app.data_store import store

print("Initializing live PRISM DataStore...")
store.load()
client = TestClient(app)

print("Querying live endpoints for all 16 application routes...")
resp_health = client.get("/health").json()
resp_summary = client.get("/api/summary").json()
resp_alerts = client.get("/api/alerts?page=1&limit=2&partition=test").json()
resp_alert_detail = client.get("/api/alerts/ALERT_ML_00265").json()
resp_alert_decision = client.post("/api/alerts/ALERT_ML_00265/decision", json={
    "action": "escalate",
    "note": "Documented sample decision on alert for SAR review.",
    "analyst_id": "analyst_docs_demo"
}).json()
resp_alert_narrative = client.get("/api/alerts/ALERT_ML_00265/narrative").json()
resp_explanation = client.get("/api/alerts/ALERT_ML_00265/explanation").json()

resp_incidents = client.get("/api/incidents?page=1&limit=2").json()
resp_incident_detail = client.get("/api/incidents/INC-25610").json()
resp_incident_decision = client.post("/api/incidents/INC-25610/decision", json={
    "action": "needs-info",
    "note": "Documented sample incident disposition requesting KYC refresh.",
    "analyst_id": "analyst_docs_demo"
}).json()
resp_incident_summary_post = client.post("/api/incidents/INC-25610/summary", json={
    "incident_id": "INC-25610"
}).json()
resp_incident_narrative = client.get("/api/incidents/INC-25610/narrative").json()

resp_account = client.get("/api/accounts/241121-80F01B390").json()
resp_graph = client.get("/api/accounts/241121-80F01B390/graph?hops=1&max_nodes=10").json()
resp_audit = client.get("/api/audit/logs?limit=2").json()
resp_model_card = client.get("/api/model-card").json()

def to_pretty_json(data: dict) -> str:
    return json.dumps(data, indent=2)

doc_content = f"""# PRISM Financial Crime Intelligence API Reference

**Service Version:** `0.1.0`  
**Base URL:** `http://localhost:8000`  
**Specification:** OpenAPI 3.1.0  
**Authentication:** Open local development (analyst review context)  
**CORS Policy:** Whitelisted to `http://localhost:5173` (configurable via `PRISM_CORS_ORIGINS`)  
**Data Provenance:** Every response payload below was generated directly from the live running API (`scripts/generate_api_reference.py`). Zero hand-typed values.

---

## Complete Route Table (16 Routes)

| HTTP Method | Path | Route Handler | Description | Test Coverage |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | `get_health` | Service health & model status | `test_01_health_endpoint` |
| `GET` | `/api/summary` | `get_surveillance_summary` | Macro metrics, typology caps, partition counts | `test_02_summary_endpoint`, `test_14_step0_enhancements`, `test_15_stage6_distinct_flow_and_detector_limits` |
| `GET` | `/api/alerts` | `list_alerts` | Paginated alerts with tier, score, & partition filter | `test_03_alerts_list_and_filters`, `test_14_step0_enhancements` |
| `GET` | `/api/alerts/{{alert_id}}` | `get_alert` | Single alert details with partition & latest decision | `test_04_alert_detail_and_404`, `test_12_audit_logs_and_alert_decision` |
| `POST` | `/api/alerts/{{alert_id}}/decision` | `submit_alert_decision` | Record analyst decision directly on an alert | `test_14_step0_enhancements` |
| `GET` | `/api/alerts/{{alert_id}}/narrative` | `get_alert_narrative` | Deterministic template evidence summary for an alert | `test_14_step0_enhancements` |
| `GET` | `/api/alerts/{{alert_id}}/explanation` | `get_alert_explanation` | TreeSHAP feature attributions and rule links | `test_07_alert_explanation` |
| `GET` | `/api/incidents` | `list_incidents` | Paginated clustered incidents | `test_05_incidents_list_and_detail` |
| `GET` | `/api/incidents/{{incident_id}}` | `get_incident` | Incident details with constituent alerts & decisions | `test_05_incidents_list_and_detail` |
| `POST` | `/api/incidents/{{incident_id}}/decision` | `submit_incident_decision` | Record analyst decision on an incident | `test_10_analyst_decision_audit_trail` |
| `POST` | `/api/incidents/{{incident_id}}/summary` | `create_incident_summary` | Request deterministic incident summary dossier | `test_09_incident_summary_evidence_grounding` |
| `GET` | `/api/incidents/{{incident_id}}/narrative` | `get_incident_narrative` | Deterministic evidence narrative for incident | `test_13_incident_narrative_and_disclaimer_safeguards` |
| `GET` | `/api/accounts/{{account_id}}` | `get_account_profile` | Account volume, degrees, & alert history | `test_06_account_profile_and_graph` |
| `GET` | `/api/accounts/{{account_id}}/graph` | `get_account_subgraph` | Bounded $k$-hop ego-graph neighborhood | `test_06_account_profile_and_graph` |
| `GET` | `/api/audit/logs` | `get_audit_logs` | Audit trail with `alert_id` & `incident_id` filters | `test_12_audit_logs_and_alert_decision` |
| `GET` | `/api/model-card` | `get_model_card` | Validation & test metrics, prevalence, limitations | `test_08_model_card`, `test_14_step0_enhancements` |

---

## Live Endpoint Payloads (All 16 Application Routes)

### 1. `GET /health`
```json
{to_pretty_json(resp_health)}
```

---

### 2. `GET /api/summary`
```json
{to_pretty_json(resp_summary)}
```

---

### 3. `GET /api/alerts?page=1&limit=2&partition=test`
```json
{to_pretty_json(resp_alerts)}
```

---

### 4. `GET /api/alerts/ALERT_ML_00265`
```json
{to_pretty_json(resp_alert_detail)}
```

---

### 5. `POST /api/alerts/ALERT_ML_00265/decision`
```json
{to_pretty_json(resp_alert_decision)}
```

---

### 6. `GET /api/alerts/ALERT_ML_00265/narrative`
```json
{to_pretty_json(resp_alert_narrative)}
```

---

### 7. `GET /api/alerts/ALERT_ML_00265/explanation`
```json
{to_pretty_json(resp_explanation)}
```

---

### 8. `GET /api/incidents?page=1&limit=2`
```json
{to_pretty_json(resp_incidents)}
```

---

### 9. `GET /api/incidents/INC-25610`
```json
{to_pretty_json(resp_incident_detail)}
```

---

### 10. `POST /api/incidents/INC-25610/decision`
```json
{to_pretty_json(resp_incident_decision)}
```

---

### 11. `POST /api/incidents/INC-25610/summary`
```json
{to_pretty_json(resp_incident_summary_post)}
```

---

### 12. `GET /api/incidents/INC-25610/narrative`
```json
{to_pretty_json(resp_incident_narrative)}
```

---

### 13. `GET /api/accounts/241121-80F01B390`
```json
{to_pretty_json(resp_account)}
```

---

### 14. `GET /api/accounts/241121-80F01B390/graph?hops=1&max_nodes=10`
```json
{to_pretty_json(resp_graph)}
```

---

### 15. `GET /api/audit/logs?limit=2`
```json
{to_pretty_json(resp_audit)}
```

---

### 16. `GET /api/model-card`
```json
{to_pretty_json(resp_model_card)}
```
"""

output_path = ROOT / "docs/API_REFERENCE.md"
output_path.write_text(doc_content, encoding="utf-8")
print(f"Successfully generated {output_path} ({len(doc_content):,} bytes) from LIVE data covering all 16 routes.")

import gc
del client
gc.collect()
try:
    _temp_dir.cleanup()
except Exception:
    pass
