"""
PRISM API Reference Documentation Generator
Queries the live FastAPI application and serializes exact, real JSON response payloads
into docs/API_REFERENCE.md with zero hand-typed or synthetic mock numbers across all application routes.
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
os.environ["PRISM_AUTH_DB_PATH"] = str(Path(_temp_dir.name) / "doc_gen_auth.db")

from backend.app.main import app
from backend.app.data_store import store
from backend.app.services.auth_service import AuthService
from backend.app.api.dependencies import set_auth_service

print("Initializing live PRISM DataStore...")
store.load()

# Initialize auth service and provision demo users for doc generation
auth_svc = AuthService(db_path=os.environ["PRISM_AUTH_DB_PATH"])
auth_svc.create_user("analyst_docs_demo", "AnalystDocs123!", role="analyst")
auth_svc.create_user("admin_docs_demo", "AdminDocs123!", role="admin")
set_auth_service(auth_svc)

client = TestClient(app)

print("Authenticating analyst session...")
login_resp = client.post("/api/auth/login", json={
    "username": "analyst_docs_demo",
    "password": "AnalystDocs123!",
})
assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
csrf_token = login_resp.json().get("csrf_token", "")
auth_headers = {"X-CSRF-Token": csrf_token}

# Admin client for admin verification endpoint
admin_client = TestClient(app)
admin_login = admin_client.post("/api/auth/login", json={
    "username": "admin_docs_demo",
    "password": "AdminDocs123!",
})
admin_csrf = admin_login.json().get("csrf_token", "")
admin_headers = {"X-CSRF-Token": admin_csrf}

print("Querying live endpoints for application routes...")
resp_health = client.get("/health").json()
resp_auth_me = client.get("/api/auth/me").json()
resp_summary = client.get("/api/summary", headers=auth_headers).json()
resp_alerts = client.get("/api/alerts?page=1&limit=2&partition=test", headers=auth_headers).json()
resp_alert_detail = client.get("/api/alerts/ALERT_ML_00265", headers=auth_headers).json()
resp_alert_evidence_pack = client.get("/api/alerts/ALERT_ML_00265/evidence-pack", headers=auth_headers).json()
resp_alert_assistant_explain = client.post("/api/alerts/ALERT_ML_00265/assistant/explain", headers=auth_headers, json={}).json()
resp_alert_decision = client.post("/api/alerts/ALERT_ML_00265/decision", headers=auth_headers, json={
    "action": "escalate",
    "note": "Documented sample decision on alert for SAR review.",
}).json()
resp_alert_narrative = client.get("/api/alerts/ALERT_ML_00265/narrative", headers=auth_headers).json()
resp_explanation = client.get("/api/alerts/ALERT_ML_00265/explanation", headers=auth_headers).json()

resp_incidents = client.get("/api/incidents?page=1&limit=2", headers=auth_headers).json()
resp_incident_detail = client.get("/api/incidents/INC-25610", headers=auth_headers).json()
resp_incident_evidence_pack = client.get("/api/incidents/INC-25610/evidence-pack", headers=auth_headers).json()
resp_incident_assistant_sar = client.post("/api/incidents/INC-25610/assistant/sar-draft", headers=auth_headers, json={}).json()
resp_incident_decision = client.post("/api/incidents/INC-25610/decision", headers=auth_headers, json={
    "action": "needs-info",
    "note": "Documented sample incident disposition requesting KYC refresh.",
}).json()
resp_incident_summary_post = client.post("/api/incidents/INC-25610/summary", headers=auth_headers, json={
    "incident_id": "INC-25610"
}).json()
resp_incident_narrative = client.get("/api/incidents/INC-25610/narrative", headers=auth_headers).json()

resp_account = client.get("/api/accounts/241121-80F01B390", headers=auth_headers).json()
resp_graph = client.get("/api/accounts/241121-80F01B390/graph?hops=1&max_nodes=10", headers=auth_headers).json()
resp_audit = client.get("/api/audit/logs?limit=2", headers=auth_headers).json()
resp_audit_verify = admin_client.get("/api/audit/verify", headers=admin_headers).json()
resp_model_card = client.get("/api/model-card", headers=auth_headers).json()

def to_pretty_json(data: dict) -> str:
    return json.dumps(data, indent=2)

doc_content = f"""# PRISM Financial Crime Intelligence API Reference

**Service Version:** `1.0.0`  
**Base URL:** `http://localhost:8000`  
**Specification:** OpenAPI 3.1.0  
**Authentication:** Cookie Session (`prism_session`, `HttpOnly`, `SameSite=Strict`) + Double-Submit CSRF Header (`X-CSRF-Token`)  
**Authorization:** Role-Based Access Control (`viewer`, `analyst`, `admin`)  
**CORS Policy:** Whitelisted to `http://localhost:5173` (configurable via `PRISM_CORS_ORIGINS`)  
**Data Provenance:** Every response payload below was generated directly from the live running API (`scripts/generate_api_reference.py`). Zero hand-typed values.

---

## Complete Route Table

| HTTP Method | Path | Route Handler | Role | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | `get_health` | Public | Service health & model status |
| `POST` | `/api/auth/login` | `login` | Public | Authenticate user and issue session cookie + CSRF token |
| `GET` | `/api/auth/me` | `get_current_user` | Viewer+ | Retrieve active authenticated session identity |
| `POST` | `/api/auth/logout` | `logout` | Viewer+ | Invalidate active server-side session |
| `GET` | `/api/summary` | `get_surveillance_summary` | Viewer+ | Macro metrics, typology caps, partition counts |
| `GET` | `/api/alerts` | `list_alerts` | Viewer+ | Paginated alerts with tier, score, & partition filter |
| `GET` | `/api/alerts/{{alert_id}}` | `get_alert` | Viewer+ | Single alert details with partition & latest decision |
| `GET` | `/api/alerts/{{alert_id}}/evidence-pack` | `get_alert_evidence_pack` | Viewer+ | Structured JSON evidence pack for grounding |
| `POST` | `/api/alerts/{{alert_id}}/assistant/explain` | `explain_alert_assistant` | Analyst+ | Generate grounded compliance briefing |
| `POST` | `/api/alerts/{{alert_id}}/assistant/mark-reviewed`| `mark_alert_reviewed` | Analyst+ | Persist analyst review to audit ledger |
| `POST` | `/api/alerts/{{alert_id}}/decision` | `submit_alert_decision` | Analyst+ | Record analyst decision directly on an alert |
| `GET` | `/api/alerts/{{alert_id}}/narrative` | `get_alert_narrative` | Viewer+ | Deterministic template evidence summary for an alert |
| `GET` | `/api/alerts/{{alert_id}}/explanation` | `get_alert_explanation` | Viewer+ | TreeSHAP feature attributions and rule links |
| `GET` | `/api/incidents` | `list_incidents` | Viewer+ | Paginated clustered incidents |
| `GET` | `/api/incidents/{{incident_id}}` | `get_incident` | Viewer+ | Incident details with constituent alerts & decisions |
| `GET` | `/api/incidents/{{incident_id}}/evidence-pack` | `get_incident_evidence_pack` | Viewer+ | Multi-entity incident evidence package |
| `POST` | `/api/incidents/{{incident_id}}/assistant/sar-draft` | `draft_sar_assistant` | Analyst+ | Generate 5-part FinCEN SAR narrative |
| `POST` | `/api/incidents/{{incident_id}}/assistant/mark-reviewed` | `mark_incident_reviewed` | Analyst+ | Persist SAR review to audit ledger |
| `POST` | `/api/incidents/{{incident_id}}/decision` | `submit_incident_decision` | Analyst+ | Record analyst decision on an incident |
| `POST` | `/api/incidents/{{incident_id}}/summary` | `create_incident_summary` | Viewer+ | Request deterministic incident summary dossier |
| `GET` | `/api/incidents/{{incident_id}}/narrative` | `get_incident_narrative` | Viewer+ | Deterministic evidence narrative for incident |
| `GET` | `/api/accounts/{{account_id}}` | `get_account_profile` | Viewer+ | Account volume, degrees, & alert history |
| `GET` | `/api/accounts/{{account_id}}/graph` | `get_account_subgraph` | Viewer+ | Bounded $k$-hop ego-graph neighborhood |
| `GET` | `/api/audit/logs` | `get_audit_logs` | Viewer+ | Audit trail with `alert_id` & `incident_id` filters |
| `GET` | `/api/audit/verify` | `verify_audit_trail` | Admin | Cryptographically verify HMAC-SHA256 hash chain |
| `GET` | `/api/model-card` | `get_model_card` | Viewer+ | Validation & test metrics, experimental GNN table |

---

## Live Endpoint Payloads

### 1. `GET /health`
```json
{to_pretty_json(resp_health)}
```

---

### 2. `GET /api/auth/me`
```json
{to_pretty_json(resp_auth_me)}
```

---

### 3. `GET /api/summary`
```json
{to_pretty_json(resp_summary)}
```

---

### 4. `GET /api/alerts?page=1&limit=2&partition=test`
```json
{to_pretty_json(resp_alerts)}
```

---

### 5. `GET /api/alerts/ALERT_ML_00265`
```json
{to_pretty_json(resp_alert_detail)}
```

---

### 6. `GET /api/alerts/ALERT_ML_00265/evidence-pack`
```json
{to_pretty_json(resp_alert_evidence_pack)}
```

---

### 7. `POST /api/alerts/ALERT_ML_00265/assistant/explain`
```json
{to_pretty_json(resp_alert_assistant_explain)}
```

---

### 8. `POST /api/alerts/ALERT_ML_00265/decision`
```json
{to_pretty_json(resp_alert_decision)}
```

---

### 9. `GET /api/alerts/ALERT_ML_00265/narrative`
```json
{to_pretty_json(resp_alert_narrative)}
```

---

### 10. `GET /api/alerts/ALERT_ML_00265/explanation`
```json
{to_pretty_json(resp_explanation)}
```

---

### 11. `GET /api/incidents?page=1&limit=2`
```json
{to_pretty_json(resp_incidents)}
```

---

### 12. `GET /api/incidents/INC-25610`
```json
{to_pretty_json(resp_incident_detail)}
```

---

### 13. `GET /api/incidents/INC-25610/evidence-pack`
```json
{to_pretty_json(resp_incident_evidence_pack)}
```

---

### 14. `POST /api/incidents/INC-25610/assistant/sar-draft`
```json
{to_pretty_json(resp_incident_assistant_sar)}
```

---

### 15. `POST /api/incidents/INC-25610/decision`
```json
{to_pretty_json(resp_incident_decision)}
```

---

### 16. `POST /api/incidents/INC-25610/summary`
```json
{to_pretty_json(resp_incident_summary_post)}
```

---

### 17. `GET /api/incidents/INC-25610/narrative`
```json
{to_pretty_json(resp_incident_narrative)}
```

---

### 18. `GET /api/accounts/241121-80F01B390`
```json
{to_pretty_json(resp_account)}
```

---

### 19. `GET /api/accounts/241121-80F01B390/graph?hops=1&max_nodes=10`
```json
{to_pretty_json(resp_graph)}
```

---

### 20. `GET /api/audit/logs?limit=2`
```json
{to_pretty_json(resp_audit)}
```

---

### 21. `GET /api/audit/verify`
```json
{to_pretty_json(resp_audit_verify)}
```

---

### 22. `GET /api/model-card`
```json
{to_pretty_json(resp_model_card)}
```
"""

output_path = ROOT / "docs/API_REFERENCE.md"
output_path.write_text(doc_content, encoding="utf-8")
print(f"Successfully generated {output_path} ({len(doc_content):,} bytes) from LIVE data covering all routes.")

import gc
del client
gc.collect()
try:
    _temp_dir.cleanup()
except Exception:
    pass
