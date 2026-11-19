# PRISM Financial Crime Intelligence API Reference

**Service Version:** `0.1.0`  
**Base URL:** `http://localhost:8000`  
**Specification:** OpenAPI 3.1.0  
**Authentication:** Open local development (analyst review context)  
**CORS Policy:** Whitelisted to `http://localhost:5173` (configurable via `PRISM_CORS_ORIGINS`)

---

## Table of Endpoints

1. [System & Health](#1-system--health)
   - `GET /health`
2. [Surveillance Macro Intelligence](#2-surveillance-macro-intelligence)
   - `GET /api/summary`
3. [Alerts Intelligence](#3-alerts-intelligence)
   - `GET /api/alerts`
   - `GET /api/alerts/{alert_id}`
   - `GET /api/alerts/{alert_id}/explanation`
4. [Incident Investigation](#4-incident-investigation)
   - `GET /api/incidents`
   - `GET /api/incidents/{incident_id}`
   - `POST /api/incidents/{incident_id}/decision`
   - `POST /api/incidents/{incident_id}/summary`
   - `GET /api/incidents/{incident_id}/narrative`
5. [Graph & Account Profiles](#5-graph--account-profiles)
   - `GET /api/accounts/{account_id}`
   - `GET /api/accounts/{account_id}/graph`
6. [Audit Trail & Governance](#6-audit-trail--governance)
   - `GET /api/audit/logs`
   - `GET /api/model-card`

---

## 1. System & Health

### `GET /health`
Checks API service health and confirms in-memory surveillance dataset status.

**Response `200 OK` Example:**
```json
{
  "status": "healthy",
  "service": "PRISM Fraud Intelligence API",
  "version": "0.1.0",
  "datasets_loaded": true,
  "operational_model": "XGB_NoType_Seed_0"
}
```

---

## 2. Surveillance Macro Intelligence

### `GET /api/summary`
Retrieves macro surveillance metrics, tier counts, recurrence distributions, typology frequencies, total alert volume, and operational model metadata computed dynamically from the data store.

**Response `200 OK` Example:**
```json
{
  "execution_time_seconds": 435.12,
  "selected_model": "XGB_NoType_Seed_0",
  "optimal_f2_threshold": 0.0094,
  "total_alerts": 39036,
  "tier_summary": {
    "total": 39036,
    "tier1": 1050,
    "tier2": 37956,
    "tier3": 30
  },
  "recurrence_summary": {
    "level1": 17191,
    "level2": 8590,
    "level3": 13255,
    "missing_timestamp_count": 0
  },
  "typology_summary": {
    "Circular Transaction": 220,
    "Shell Company Funnel": 296,
    "Smurfing / Structuring": 507,
    "Rapid Layering": 93,
    "Dormant Activation": 97
  },
  "total_incidents": 25683,
  "total_alert_volume": 390623955.57,
  "model_info": {
    "model_name": "XGB_NoType_Seed_0",
    "optimal_threshold": 0.0094,
    "test_evaluation": {
      "auprc": 0.3473,
      "roc_auc": 0.7973,
      "recall": 0.8968,
      "precision": 0.1981,
      "f2": 0.5259
    }
  },
  "last_generated_timestamp": "2026-11-18T18:32:00Z"
}
```

---

## 3. Alerts Intelligence

### `GET /api/alerts`
Lists and filters surveillance alerts with pagination.

**Query Parameters:**
- `tier` (optional int: 1, 2, or 3)
- `recurrence` (optional int: 1, 2, or 3)
- `min_score` (optional float: 0.0 to 1.0)
- `severity` (optional string: `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`)
- `page` (int, default: 1)
- `page_size` (int, default: 50, max: 500)

**Response `200 OK` Example:**
```json
{
  "total": 39036,
  "page": 1,
  "page_size": 1,
  "total_pages": 39036,
  "items": [
    {
      "alert_id": "ALERT_ML_00001",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 98.4,
      "ml_score": 0.9841,
      "entities": [
        "150240-812D22980",
        "70-100428660"
      ],
      "entity_names": [
        "150240-812D22980",
        "70-100428660"
      ],
      "total_flow": 125430.50,
      "algorithm": "XGB_NoType_Seed_0",
      "source": "ml",
      "description": "ML model (XGB_NoType_Seed_0) flagged the counterparty relationship 150240-812D22980 -> 70-100428660: risk score 0.98 on $125,430.50 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Recurring Pattern (Serial Laundering Ring)",
        "window_count": 5,
        "windows": [0, 1, 3, 4, 6],
        "primary_recurring_entity": "70-100428660",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null
    }
  ]
}
```

### `GET /api/alerts/{alert_id}`
Retrieves details of a single alert by ID, enriched with its latest analyst decision (if recorded).

**Response `200 OK` Example:**
```json
{
  "alert_id": "ALERT_ML_00001",
  "pattern_type": "ML-Detected Anomaly",
  "severity": "CRITICAL",
  "confidence": 98.4,
  "ml_score": 0.9841,
  "entities": [
    "150240-812D22980",
    "70-100428660"
  ],
  "total_flow": 125430.50,
  "algorithm": "XGB_NoType_Seed_0",
  "source": "ml",
  "tier": 1,
  "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
  "corroborated_by": ["Smurfing / Structuring"],
  "latest_decision": {
    "id": 1,
    "incident_id": "INC-0001",
    "alert_id": "ALERT_ML_00001",
    "action": "escalate",
    "note": "Elevated structuring activity corroborated by rule detector.",
    "analyst_id": "analyst_1",
    "timestamp": "2026-11-19T10:15:00Z"
  }
}
```

### `GET /api/alerts/{alert_id}/explanation`
Retrieves TreeSHAP attributions and fired heuristic rule corroboration.

**Response `200 OK` Example:**
```json
{
  "alert_id": "ALERT_ML_00001",
  "entities": ["150240-812D22980", "70-100428660"],
  "ml_score": 0.9841,
  "confidence": 98.4,
  "severity": "CRITICAL",
  "tier": 1,
  "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
  "top_shap_features": [
    {"feature": "sender_log_out_strength", "importance": 1.3519, "direction": "elevated outgoing flow"},
    {"feature": "upi_share", "importance": 1.1361, "direction": "high automated instant payment concentration"}
  ],
  "fired_typology_rules": ["Smurfing / Structuring"],
  "risk_narrative": "The operational XGBoost model flagged directed counterparty edge 150240-812D22980 -> 70-100428660 with an ML risk score of 0.9841...",
  "caveat": "SHAP attributions indicate predictive correlation on historical benchmark data, not causal proof of criminal activity. Requires analyst review."
}
```

---

## 4. Incident Investigation

### `GET /api/incidents`
Lists clustered Incidents formed by Union-Find connected components with anti-snowball hub filtering.

**Response `200 OK` Example:**
```json
{
  "total": 25683,
  "page": 1,
  "page_size": 1,
  "total_pages": 25683,
  "items": [
    {
      "incident_id": "INC-0001",
      "alert_ids": ["ALERT_ML_00001", "ALERT_ML_00042"],
      "alert_count": 2,
      "entities": ["150240-812D22980", "70-100428660", "22019-91A0023"],
      "entity_count": 3,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": ["ML-Detected Anomaly", "Smurfing / Structuring"],
      "max_ml_score": 0.9841,
      "total_flow": 210450.00,
      "clustering_rationale": "Clustered via Union-Find entity overlap across constituent counterparty alerts.",
      "decisions": []
    }
  ]
}
```

### `GET /api/incidents/{incident_id}`
Retrieves incident details enriched with all historical analyst decisions.

### `POST /api/incidents/{incident_id}/decision`
Records an analyst action in the SQLite audit trail (`data/decisions.db`).

**Request Body:**
```json
{
  "action": "escalate",
  "note": "Multi-window structuring corroborated across counterparties.",
  "analyst_id": "analyst_agent_01",
  "alert_id": "ALERT_ML_00001"
}
```

**Response `200 OK` Example:**
```json
{
  "id": 1,
  "incident_id": "INC-0001",
  "alert_id": "ALERT_ML_00001",
  "action": "escalate",
  "note": "Multi-window structuring corroborated across counterparties.",
  "analyst_id": "analyst_agent_01",
  "timestamp": "2026-11-19T10:15:00.000000+00:00"
}
```

### `GET /api/incidents/{incident_id}/narrative` & `POST /api/incidents/{incident_id}/summary`
Retrieves a deterministic, evidence-grounded Markdown narrative tied strictly to genuine alert and transaction IDs. Contains mandatory "requires analyst review" notice and excludes prejudicial language.

**Response `200 OK` Example:**
```json
{
  "incident_id": "INC-0001",
  "summary_markdown": "### Investigation Summary for Incident `INC-0001`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9841`\n**Constituent Alerts (2):** `ALERT_ML_00001`, `ALERT_ML_00042`\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$210,450.00 USD** was transacted across 5 transaction(s).\n- **Corroborated Typologies:** `Smurfing / Structuring`.\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": ["ALERT_ML_00001", "ALERT_ML_00042"],
  "referenced_account_ids": ["150240-812D22980", "70-100428660", "22019-91A0023"],
  "referenced_transaction_ids": ["TXN-10023", "TXN-10089"],
  "requires_analyst_review": true,
  "caveats": [
    "Generated deterministically from retrieved transaction evidence.",
    "Prevalence enriched benchmark (~5.18%).",
    "Requires analyst review before taking action."
  ]
}
```

---

## 5. Graph & Account Profiles

### `GET /api/accounts/{account_id}`
Retrieves transactional summary, in/out degrees, net flows, and flagged status.

**Response `200 OK` Example:**
```json
{
  "account_id": "150240-812D22980",
  "in_degree": 2,
  "out_degree": 4,
  "total_received_usd": 45000.00,
  "total_sent_usd": 125430.50,
  "net_flow_usd": -80430.50,
  "transaction_count": 6,
  "active_days": 1,
  "counterparties": ["70-100428660", "22019-91A0023"],
  "associated_alert_ids": ["ALERT_ML_00001"],
  "associated_incident_ids": ["INC-0001"],
  "is_flagged": true
}
```

### `GET /api/accounts/{account_id}/graph`
Extracts a directed ego-graph neighborhood capped at `max_nodes` (default: 100) and `max_edges` (default: 150) for interactive force-directed canvas rendering.

**Response `200 OK` Example:**
```json
{
  "account_id": "150240-812D22980",
  "hops": 1,
  "node_count": 3,
  "edge_count": 2,
  "nodes": [
    {"id": "150240-812D22980", "in_degree": 2, "out_degree": 4, "total_volume": 170430.50, "is_target": true, "is_flagged": true},
    {"id": "70-100428660", "in_degree": 12, "out_degree": 8, "total_volume": 450000.00, "is_target": false, "is_flagged": true}
  ],
  "links": [
    {"source": "150240-812D22980", "target": "70-100428660", "total_amount": 125430.50, "transaction_count": 1, "is_flagged": true}
  ]
}
```

---

## 6. Audit Trail & Governance

### `GET /api/audit/logs`
Chronological audit log of analyst actions. Supports filtering by `alert_id` and `incident_id`.

**Response `200 OK` Example:**
```json
[
  {
    "id": 1,
    "incident_id": "INC-0001",
    "alert_id": "ALERT_ML_00001",
    "action": "escalate",
    "note": "Multi-window structuring corroborated across counterparties.",
    "analyst_id": "analyst_agent_01",
    "timestamp": "2026-11-19T10:15:00.000000+00:00"
  }
]
```

### `GET /api/model-card`
Retrieves model governance metadata, feature schemas, training splits, and explicit laboratory limitations.
