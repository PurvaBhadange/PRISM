# PRISM Financial Crime Intelligence API Reference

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
| `GET` | `/api/alerts/{alert_id}` | `get_alert` | Viewer+ | Single alert details with partition & latest decision |
| `GET` | `/api/alerts/{alert_id}/evidence-pack` | `get_alert_evidence_pack` | Viewer+ | Structured JSON evidence pack for grounding |
| `POST` | `/api/alerts/{alert_id}/assistant/explain` | `explain_alert_assistant` | Analyst+ | Generate grounded compliance briefing |
| `POST` | `/api/alerts/{alert_id}/assistant/mark-reviewed`| `mark_alert_reviewed` | Analyst+ | Persist analyst review to audit ledger |
| `POST` | `/api/alerts/{alert_id}/decision` | `submit_alert_decision` | Analyst+ | Record analyst decision directly on an alert |
| `GET` | `/api/alerts/{alert_id}/narrative` | `get_alert_narrative` | Viewer+ | Deterministic template evidence summary for an alert |
| `GET` | `/api/alerts/{alert_id}/explanation` | `get_alert_explanation` | Viewer+ | TreeSHAP feature attributions and rule links |
| `GET` | `/api/incidents` | `list_incidents` | Viewer+ | Paginated clustered incidents |
| `GET` | `/api/incidents/{incident_id}` | `get_incident` | Viewer+ | Incident details with constituent alerts & decisions |
| `GET` | `/api/incidents/{incident_id}/evidence-pack` | `get_incident_evidence_pack` | Viewer+ | Multi-entity incident evidence package |
| `POST` | `/api/incidents/{incident_id}/assistant/sar-draft` | `draft_sar_assistant` | Analyst+ | Generate 5-part generic Suspicious Activity Report (SAR) narrative draft |
| `POST` | `/api/incidents/{incident_id}/assistant/mark-reviewed` | `mark_incident_reviewed` | Analyst+ | Persist SAR review to audit ledger |
| `POST` | `/api/incidents/{incident_id}/decision` | `submit_incident_decision` | Analyst+ | Record analyst decision on an incident |
| `POST` | `/api/incidents/{incident_id}/summary` | `create_incident_summary` | Viewer+ | Request deterministic incident summary dossier |
| `GET` | `/api/incidents/{incident_id}/narrative` | `get_incident_narrative` | Viewer+ | Deterministic evidence narrative for incident |
| `GET` | `/api/accounts/{account_id}` | `get_account_profile` | Viewer+ | Account volume, degrees, & alert history |
| `GET` | `/api/accounts/{account_id}/graph` | `get_account_subgraph` | Viewer+ | Bounded $k$-hop ego-graph neighborhood |
| `GET` | `/api/audit/logs` | `get_audit_logs` | Viewer+ | Audit trail with `alert_id` & `incident_id` filters |
| `GET` | `/api/audit/verify` | `verify_audit_trail` | Admin | Cryptographically verify HMAC-SHA256 hash chain |
| `GET` | `/api/model-card` | `get_model_card` | Viewer+ | Validation & test metrics, experimental GNN table |

---

## Live Endpoint Payloads

### 1. `GET /health`
```json
{
  "status": "ok"
}
```

---

### 2. `GET /api/auth/me`
```json
{
  "user": {
    "id": 1,
    "username": "analyst_docs_demo",
    "role": "analyst",
    "is_active": true,
    "must_change_password": false,
    "created_at": "2026-11-21T11:26:24.515993+00:00"
  },
  "csrf_token": "nzV-F8XklyNIhCrn1MFbLdsMKOkxtWbqUGlVjM7mdDY"
}
```

---

### 3. `GET /api/summary`
```json
{
  "execution_time_seconds": 435.12,
  "selected_model": "XGBoost_Model",
  "optimal_f2_threshold": 0.0094,
  "total_alerts": 39036,
  "tier_summary": {
    "tier1": 1050,
    "tier2": 37956,
    "tier3": 30,
    "total": 39036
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
  "typology_details": [
    {
      "name": "Circular Transaction",
      "alerts": 50,
      "candidates_before_cap": 183,
      "cap": 50,
      "selection_order": "first found in graph order",
      "badge": "50 emitted (cap: 50); 183 cycles examined (63 rejected by CV > 0.50, 43 duplicate canonical, 25 length bound, 1 flow < $1k, 1 cap-terminating); 118,629 SCCs excluded by size bound (single-node/trivial components)",
      "search_limit_note": "SCC component size bound [3, 150] excluded 118,629 SCCs (single-node/trivial components, leaving 37 qualifying SCCs); examined 183 cycles before cap (50 emitted + 63 CV > 0.50 + 43 duplicate + 25 length + 1 flow < $1,000 + 1 cap-terminating cycle = 183).",
      "examined": null,
      "eligible": "118,666 SCCs",
      "inspected": "37 SCCs (183 cycles)",
      "qualified": "50 (cap)",
      "emitted": 50,
      "alert_cap": 50,
      "inspection_limit": "SCC [3, 150]"
    },
    {
      "name": "Rapid Layering",
      "alerts": 18,
      "candidates_before_cap": 24336,
      "cap": 50,
      "selection_order": "first found in graph order",
      "badge": "18 emitted; inspected first 500 of 24,336 eligible nodes (50 met $1k floor, 18 passed 50%-110% ratio)",
      "search_limit_note": "Evaluated 2-hop paths from first 500 of 24,336 dual-degree nodes in graph order; 50 candidate paths passed $1,000 floor on both hops, 18 passed pass-through ratio [50%, 110%] (32 failed ratio).",
      "examined": null,
      "eligible": "24,336",
      "inspected": "500",
      "qualified": "18",
      "emitted": 18,
      "alert_cap": 50,
      "inspection_limit": "500 nodes"
    },
    {
      "name": "Smurfing / Structuring",
      "alerts": 24,
      "candidates_before_cap": 24,
      "cap": 50,
      "selection_order": "first found in graph order",
      "badge": "all 24 found emitted (search: full graph, uncapped; min 4 senders in $5k-$10k band)",
      "search_limit_note": "Uncapped across entire graph (122 accounts with >= 4 senders, 24 met structuring criteria of >= 4 senders in $5,000-$10,000 band, all 24 emitted).",
      "examined": null,
      "eligible": "118,911",
      "inspected": "118,911",
      "qualified": "24",
      "emitted": 24,
      "alert_cap": 50,
      "inspection_limit": "-"
    },
    {
      "name": "Shell Company Funnel",
      "alerts": 50,
      "candidates_before_cap": 57,
      "cap": 50,
      "selection_order": "first found in graph order",
      "badge": "50 emitted (cap: 50); 57 qualified from 274 candidates (in-deg >= 3, out-deg >= 1)",
      "search_limit_note": "Full graph search; 274 candidates with in-deg >= 3 & out-deg >= 1, 57 passed $5,000 flow floor and 80% pass-through threshold, capped at 50 emitted.",
      "examined": null,
      "eligible": "118,911 (274 hubs)",
      "inspected": "274",
      "qualified": "57",
      "emitted": 50,
      "alert_cap": 50,
      "inspection_limit": "-"
    },
    {
      "name": "Dormant Activation",
      "alerts": 50,
      "candidates_before_cap": 389,
      "cap": 50,
      "selection_order": "first found in sender iteration order",
      "badge": "50 emitted (cap: 50); 389 qualified at >= $5k post-gap flow from 1,557 accounts with >= 7-day dormancy",
      "search_limit_note": "Full dataset scan; 1,557 accounts met 7-day dormancy gap; 796 had post-gap flow >= $1,000 and 389 met code threshold >= $5,000 post-gap flow, capped at 50 emitted (early exploratory count of 1,998 was un-deduplicated).",
      "examined": null,
      "eligible": "64,403 senders (1,557 accounts)",
      "inspected": "1,557",
      "qualified": "389",
      "emitted": 50,
      "alert_cap": 50,
      "inspection_limit": "-"
    }
  ],
  "partition_summary": {
    "train": 25212,
    "val": 6246,
    "test": 7578
  },
  "partition_tier_summary": {
    "train": {
      "tier1": 445,
      "tier2": 24754,
      "tier3": 13,
      "total": 25212
    },
    "val": {
      "tier1": 151,
      "tier2": 6093,
      "tier3": 2,
      "total": 6246
    },
    "test": {
      "tier1": 454,
      "tier2": 7109,
      "tier3": 15,
      "total": 7578
    }
  },
  "out_of_sample_summary": {
    "total_alerts": 13824,
    "total_incidents": 9926,
    "tier1": 605,
    "tier2": 13202,
    "tier3": 17,
    "total_alert_volume": 5441915003.89,
    "total_partition_volume": 6734387865.66,
    "alerted_volume_share": 0.8081
  },
  "partition_volume_summary": {
    "total_volume": {
      "train": 50204977432.86,
      "val": 2576172647.33,
      "test": 4158215218.33,
      "oos": 6734387865.66,
      "total": 56939365298.52
    },
    "distinct_alerted_volume": {
      "train": 44317943756.21,
      "val": 1789108349.08,
      "test": 3652806654.81,
      "oos": 5441915003.89,
      "total": 49759858760.1
    },
    "distinct_alerted_share": {
      "train": 0.8827,
      "val": 0.6945,
      "test": 0.8785,
      "oos": 0.8081,
      "total": 0.8739
    },
    "tier1_distinct_volume": {
      "train": 881528751.25,
      "val": 89695931.71,
      "test": 93978599.31,
      "oos": 183674531.02,
      "total": 1065203282.27
    },
    "tier1_distinct_share": {
      "train": 0.0176,
      "val": 0.0348,
      "test": 0.0226,
      "oos": 0.0273,
      "total": 0.0187
    }
  },
  "corroboration_summary": {
    "ml_corroborated_by_rule": 888,
    "rule_promoted": 162,
    "total_tier1": 1050,
    "multi_rule_corroborated_ml_alerts": 133,
    "rule_corroboration_instances": 1021,
    "corroboration_note": "Corroboration is by shared entity, not by the same transaction."
  },
  "total_incidents": 25683,
  "total_alert_volume": 49759858760.1,
  "model_info": {
    "model_name": "XGBoost_Model",
    "optimal_threshold": 0.0094,
    "test_evaluation": {
      "model_name": "XGB_NoType_Seed_0",
      "threshold": 0.0094,
      "precision": 0.1981,
      "recall": 0.8968,
      "f1": 0.3245,
      "f2": 0.5259,
      "auprc": 0.3473,
      "roc_auc": 0.7973,
      "true_positives": 1338,
      "false_positives": 5416,
      "true_negatives": 7752,
      "false_negatives": 154,
      "total_samples": 14660,
      "fraud_prevalence": 0.1018
    },
    "operational_card": {}
  },
  "last_generated_timestamp": "2026-11-18T11:14:01.702014+00:00",
  "test_evaluation": {
    "model_name": "XGB_NoType_Seed_0",
    "threshold": 0.0094,
    "precision": 0.1981,
    "recall": 0.8968,
    "f1": 0.3245,
    "f2": 0.5259,
    "auprc": 0.3473,
    "roc_auc": 0.7973,
    "true_positives": 1338,
    "false_positives": 5416,
    "true_negatives": 7752,
    "false_negatives": 154,
    "total_samples": 14660,
    "fraud_prevalence": 0.1018
  },
  "global_shap_importance": []
}
```

---

### 4. `GET /api/alerts?page=1&limit=2&partition=test`
```json
{
  "total": 7578,
  "page": 1,
  "page_size": 50,
  "total_pages": 152,
  "items": [
    {
      "alert_id": "ALERT_ML_00001",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "150240-812D22980",
        "119-811C597B0"
      ],
      "entity_names": [
        "150240-812D22980",
        "119-811C597B0"
      ],
      "total_flow": 63278.65,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 150240-812D22980 -> 119-811C597B0: risk score 1.00 on $63,278.65 across 7 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          12,
          13,
          14
        ],
        "primary_recurring_entity": "150240-812D22980",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00002",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "222-811B83280",
        "48309-811C599A0"
      ],
      "entity_names": [
        "222-811B83280",
        "48309-811C599A0"
      ],
      "total_flow": 76557.95,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 222-811B83280 -> 48309-811C599A0: risk score 1.00 on $76,557.95 across 7 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          13,
          14,
          16
        ],
        "primary_recurring_entity": "48309-811C599A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00004",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "118-811B6E170",
        "222-811D80C30"
      ],
      "entity_names": [
        "118-811B6E170",
        "222-811D80C30"
      ],
      "total_flow": 17676.06,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 222-811D80C30: risk score 1.00 on $17,676.06 across 2 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00005",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "119-811C597B0",
        "150240-812D22980"
      ],
      "entity_names": [
        "119-811C597B0",
        "150240-812D22980"
      ],
      "total_flow": 30525.58,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 119-811C597B0 -> 150240-812D22980: risk score 1.00 on $30,525.58 across 3 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          12,
          13,
          14
        ],
        "primary_recurring_entity": "119-811C597B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00006",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "119-81235E8B0",
        "118-811A67510"
      ],
      "entity_names": [
        "119-81235E8B0",
        "118-811A67510"
      ],
      "total_flow": 12801.63,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 119-81235E8B0 -> 118-811A67510: risk score 1.00 on $12,801.63 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "119-81235E8B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00007",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 1.0,
      "entities": [
        "118-811A67510",
        "119-81235E8B0"
      ],
      "entity_names": [
        "118-811A67510",
        "119-81235E8B0"
      ],
      "total_flow": 12072.47,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811A67510 -> 119-81235E8B0: risk score 1.00 on $12,072.47 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811A67510",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00009",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "119-811C597B0",
        "222-811B83280"
      ],
      "entity_names": [
        "119-811C597B0",
        "222-811B83280"
      ],
      "total_flow": 44945.97,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 119-811C597B0 -> 222-811B83280: risk score 1.00 on $44,945.97 across 7 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          12,
          13,
          14
        ],
        "primary_recurring_entity": "119-811C597B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00010",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "150240-812D22980",
        "222-811B83280"
      ],
      "entity_names": [
        "150240-812D22980",
        "222-811B83280"
      ],
      "total_flow": 78503.56,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 150240-812D22980 -> 222-811B83280: risk score 1.00 on $78,503.56 across 7 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          12,
          13,
          14
        ],
        "primary_recurring_entity": "150240-812D22980",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00011",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "48308-811ED7DF0",
        "48309-81235EAA0"
      ],
      "entity_names": [
        "48308-811ED7DF0",
        "48309-81235EAA0"
      ],
      "total_flow": 13948.02,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 48308-811ED7DF0 -> 48309-81235EAA0: risk score 1.00 on $13,948.02 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 13,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12
        ],
        "primary_recurring_entity": "48308-811ED7DF0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00014",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "121-8000E1590",
        "228101-80B0C3F40"
      ],
      "entity_names": [
        "121-8000E1590",
        "228101-80B0C3F40"
      ],
      "total_flow": 20330.37,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 121-8000E1590 -> 228101-80B0C3F40: risk score 1.00 on $20,330.37 across 2 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 13,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "121-8000E1590",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00016",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "23-8000FE1F0",
        "12-800063D30"
      ],
      "entity_names": [
        "23-8000FE1F0",
        "12-800063D30"
      ],
      "total_flow": 16324.89,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 23-8000FE1F0 -> 12-800063D30: risk score 1.00 on $16,324.89 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 7,
        "windows": [
          1,
          2,
          5,
          7,
          8,
          9,
          10
        ],
        "primary_recurring_entity": "12-800063D30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-21486"
    },
    {
      "alert_id": "ALERT_ML_00017",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "223-812D1A410",
        "119-81235E8B0"
      ],
      "entity_names": [
        "223-812D1A410",
        "119-81235E8B0"
      ],
      "total_flow": 10066.8,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 223-812D1A410 -> 119-81235E8B0: risk score 1.00 on $10,066.80 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "119-81235E8B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00019",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "118-811A67510",
        "251264-812D1B280"
      ],
      "entity_names": [
        "118-811A67510",
        "251264-812D1B280"
      ],
      "total_flow": 13078.65,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811A67510 -> 251264-812D1B280: risk score 1.00 on $13,078.65 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811A67510",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00020",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "48308-811ED7DF0",
        "119-81235E8B0"
      ],
      "entity_names": [
        "48308-811ED7DF0",
        "119-81235E8B0"
      ],
      "total_flow": 3775.48,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 48308-811ED7DF0 -> 119-81235E8B0: risk score 1.00 on $3,775.48 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "119-81235E8B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00021",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "222-811D80C30",
        "118-811B6E170"
      ],
      "entity_names": [
        "222-811D80C30",
        "118-811B6E170"
      ],
      "total_flow": 9349.96,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 222-811D80C30 -> 118-811B6E170: risk score 1.00 on $9,349.96 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "222-811D80C30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00023",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9999,
      "entities": [
        "148016-811FCA7B0",
        "223-811EDA940"
      ],
      "entity_names": [
        "148016-811FCA7B0",
        "223-811EDA940"
      ],
      "total_flow": 13073.72,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 148016-811FCA7B0 -> 223-811EDA940: risk score 1.00 on $13,073.72 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 11,
        "windows": [
          1,
          2,
          3,
          4,
          5,
          6,
          8,
          9,
          10,
          11,
          12
        ],
        "primary_recurring_entity": "148016-811FCA7B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00024",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "251264-812D1B280",
        "148016-811FCA7B0"
      ],
      "entity_names": [
        "251264-812D1B280",
        "148016-811FCA7B0"
      ],
      "total_flow": 12999.01,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 251264-812D1B280 -> 148016-811FCA7B0: risk score 1.00 on $12,999.01 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 11,
        "windows": [
          1,
          2,
          3,
          4,
          5,
          6,
          8,
          9,
          10,
          11,
          12
        ],
        "primary_recurring_entity": "148016-811FCA7B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00025",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "150240-812D22980",
        "48309-811C599A0"
      ],
      "entity_names": [
        "150240-812D22980",
        "48309-811C599A0"
      ],
      "total_flow": 116896.53,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 150240-812D22980 -> 48309-811C599A0: risk score 1.00 on $116,896.53 across 10 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          13,
          14,
          16
        ],
        "primary_recurring_entity": "48309-811C599A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00027",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "121-8000E1590",
        "118-811A67510"
      ],
      "entity_names": [
        "121-8000E1590",
        "118-811A67510"
      ],
      "total_flow": 7479.83,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 121-8000E1590 -> 118-811A67510: risk score 1.00 on $7,479.83 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811A67510",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00028",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "121-8000E1590",
        "223-811A65E30"
      ],
      "entity_names": [
        "121-8000E1590",
        "223-811A65E30"
      ],
      "total_flow": 16675.6,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 121-8000E1590 -> 223-811A65E30: risk score 1.00 on $16,675.60 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 13,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "121-8000E1590",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00030",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "118-811B6E170",
        "119-811B88600"
      ],
      "entity_names": [
        "118-811B6E170",
        "119-811B88600"
      ],
      "total_flow": 14105.47,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 119-811B88600: risk score 1.00 on $14,105.47 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00032",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "222-811D80C30",
        "118-811B9B110"
      ],
      "entity_names": [
        "222-811D80C30",
        "118-811B9B110"
      ],
      "total_flow": 4693.34,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 222-811D80C30 -> 118-811B9B110: risk score 1.00 on $4,693.34 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "222-811D80C30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00038",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9998,
      "entities": [
        "118-811B6E170",
        "121-8000E1590"
      ],
      "entity_names": [
        "118-811B6E170",
        "121-8000E1590"
      ],
      "total_flow": 10663.76,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 121-8000E1590: risk score 1.00 on $10,663.76 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00042",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "116715-80D41E7A0",
        "17854-811AF2F80"
      ],
      "entity_names": [
        "116715-80D41E7A0",
        "17854-811AF2F80"
      ],
      "total_flow": 12715.37,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 116715-80D41E7A0 -> 17854-811AF2F80: risk score 1.00 on $12,715.37 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 1,
        "label": "Seen in 1 window",
        "window_count": 1,
        "windows": [
          9
        ],
        "primary_recurring_entity": "116715-80D41E7A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 1 window",
      "incident_id": "INC-10417"
    },
    {
      "alert_id": "ALERT_ML_00044",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "1467-800728800",
        "222268-8083A8800"
      ],
      "entity_names": [
        "1467-800728800",
        "222268-8083A8800"
      ],
      "total_flow": 12439.43,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 1467-800728800 -> 222268-8083A8800: risk score 1.00 on $12,439.43 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          9,
          10
        ],
        "primary_recurring_entity": "1467-800728800",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-10417"
    },
    {
      "alert_id": "ALERT_ML_00045",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "48309-811C599A0",
        "222-811B83280"
      ],
      "entity_names": [
        "48309-811C599A0",
        "222-811B83280"
      ],
      "total_flow": 23950.81,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 48309-811C599A0 -> 222-811B83280: risk score 1.00 on $23,950.81 across 3 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          13,
          14,
          16
        ],
        "primary_recurring_entity": "48309-811C599A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00046",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "222268-8083A8800",
        "1412-801434090"
      ],
      "entity_names": [
        "222268-8083A8800",
        "1412-801434090"
      ],
      "total_flow": 14094.27,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 222268-8083A8800 -> 1412-801434090: risk score 1.00 on $14,094.27 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 4,
        "windows": [
          1,
          5,
          6,
          10
        ],
        "primary_recurring_entity": "1412-801434090",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-10417"
    },
    {
      "alert_id": "ALERT_ML_00047",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "223-811A65E30",
        "119-81235E8B0"
      ],
      "entity_names": [
        "223-811A65E30",
        "119-81235E8B0"
      ],
      "total_flow": 8534.46,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 223-811A65E30 -> 119-81235E8B0: risk score 1.00 on $8,534.46 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "119-81235E8B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00049",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "17854-811AF2F80",
        "1467-800728800"
      ],
      "entity_names": [
        "17854-811AF2F80",
        "1467-800728800"
      ],
      "total_flow": 14655.44,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 17854-811AF2F80 -> 1467-800728800: risk score 1.00 on $14,655.44 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          9,
          10
        ],
        "primary_recurring_entity": "1467-800728800",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-10417"
    },
    {
      "alert_id": "ALERT_ML_00052",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "119-8000DB3C0",
        "118-811B6E170"
      ],
      "entity_names": [
        "119-8000DB3C0",
        "118-811B6E170"
      ],
      "total_flow": 18673.54,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 119-8000DB3C0 -> 118-811B6E170: risk score 1.00 on $18,673.54 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00053",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "48309-811C599A0",
        "150240-812D22980"
      ],
      "entity_names": [
        "48309-811C599A0",
        "150240-812D22980"
      ],
      "total_flow": 38708117.15,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 48309-811C599A0 -> 150240-812D22980: risk score 1.00 on $38,708,117.15 across 4 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 16,
        "windows": [
          0,
          1,
          2,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          12,
          13,
          14,
          16
        ],
        "primary_recurring_entity": "48309-811C599A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00055",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9997,
      "entities": [
        "118-811B6E170",
        "222-800051110"
      ],
      "entity_names": [
        "118-811B6E170",
        "222-800051110"
      ],
      "total_flow": 12889.75,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 222-800051110: risk score 1.00 on $12,889.75 across 2 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00057",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9996,
      "entities": [
        "119-811DCA9B0",
        "222-811D80C30"
      ],
      "entity_names": [
        "119-811DCA9B0",
        "222-811D80C30"
      ],
      "total_flow": 5168.07,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 119-811DCA9B0 -> 222-811D80C30: risk score 1.00 on $5,168.07 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Smurfing / Structuring"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          10,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "222-811D80C30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00059",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9996,
      "entities": [
        "249176-81235EC40",
        "223-812D1A410"
      ],
      "entity_names": [
        "249176-81235EC40",
        "223-812D1A410"
      ],
      "total_flow": 14125.78,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 249176-81235EC40 -> 223-812D1A410: risk score 1.00 on $14,125.78 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 6,
        "windows": [
          3,
          5,
          8,
          9,
          10,
          12
        ],
        "primary_recurring_entity": "223-812D1A410",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00063",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9996,
      "entities": [
        "223-811EDA940",
        "48308-811E3C9F0"
      ],
      "entity_names": [
        "223-811EDA940",
        "48308-811E3C9F0"
      ],
      "total_flow": 14130.29,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 223-811EDA940 -> 48308-811E3C9F0: risk score 1.00 on $14,130.29 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 8,
        "windows": [
          1,
          2,
          3,
          5,
          8,
          9,
          10,
          12
        ],
        "primary_recurring_entity": "223-811EDA940",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00066",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9996,
      "entities": [
        "118-811B6E170",
        "249118-814965B00"
      ],
      "entity_names": [
        "118-811B6E170",
        "249118-814965B00"
      ],
      "total_flow": 10822.14,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 249118-814965B00: risk score 1.00 on $10,822.14 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00070",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9996,
      "entities": [
        "118-811B6E170",
        "223-811B9B160"
      ],
      "entity_names": [
        "118-811B6E170",
        "223-811B9B160"
      ],
      "total_flow": 12981.07,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 223-811B9B160: risk score 1.00 on $12,981.07 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00072",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9995,
      "entities": [
        "25637-808FC9C70",
        "123288-80C3B54A0"
      ],
      "entity_names": [
        "25637-808FC9C70",
        "123288-80C3B54A0"
      ],
      "total_flow": 16479.04,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 25637-808FC9C70 -> 123288-80C3B54A0: risk score 1.00 on $16,479.04 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          7,
          9
        ],
        "primary_recurring_entity": "25637-808FC9C70",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-0001"
    },
    {
      "alert_id": "ALERT_ML_00073",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 100.0,
      "ml_score": 0.9995,
      "entities": [
        "127593-80A3DE9A0",
        "116715-80D41E7A0"
      ],
      "entity_names": [
        "127593-80A3DE9A0",
        "116715-80D41E7A0"
      ],
      "total_flow": 16409.59,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 127593-80A3DE9A0 -> 116715-80D41E7A0: risk score 1.00 on $16,409.59 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          7,
          9
        ],
        "primary_recurring_entity": "127593-80A3DE9A0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-10417"
    },
    {
      "alert_id": "ALERT_ML_00081",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9995,
      "entities": [
        "18200-803616220",
        "21258-8028E8460"
      ],
      "entity_names": [
        "18200-803616220",
        "21258-8028E8460"
      ],
      "total_flow": 15291.64,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 18200-803616220 -> 21258-8028E8460: risk score 1.00 on $15,291.64 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 4,
        "windows": [
          8,
          9,
          10,
          11
        ],
        "primary_recurring_entity": "21258-8028E8460",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25101"
    },
    {
      "alert_id": "ALERT_ML_00087",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9994,
      "entities": [
        "1665-800F24BE0",
        "21258-8028E8460"
      ],
      "entity_names": [
        "1665-800F24BE0",
        "21258-8028E8460"
      ],
      "total_flow": 16389.14,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 1665-800F24BE0 -> 21258-8028E8460: risk score 1.00 on $16,389.14 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 4,
        "windows": [
          8,
          9,
          10,
          11
        ],
        "primary_recurring_entity": "21258-8028E8460",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25101"
    },
    {
      "alert_id": "ALERT_ML_00088",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9994,
      "entities": [
        "20-80010ECB0",
        "410-800248110"
      ],
      "entity_names": [
        "20-80010ECB0",
        "410-800248110"
      ],
      "total_flow": 11608.67,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 20-80010ECB0 -> 410-800248110: risk score 1.00 on $11,608.67 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 3,
        "windows": [
          1,
          9,
          11
        ],
        "primary_recurring_entity": "410-800248110",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-10071"
    },
    {
      "alert_id": "ALERT_ML_00090",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9994,
      "entities": [
        "23-8002BCFF0",
        "22-800060E60"
      ],
      "entity_names": [
        "23-8002BCFF0",
        "22-800060E60"
      ],
      "total_flow": 14053.59,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 23-8002BCFF0 -> 22-800060E60: risk score 1.00 on $14,053.59 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 3,
        "windows": [
          6,
          8,
          9
        ],
        "primary_recurring_entity": "22-800060E60",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-21486"
    },
    {
      "alert_id": "ALERT_ML_00097",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9994,
      "entities": [
        "118-811B6E170",
        "119-8000DB3C0"
      ],
      "entity_names": [
        "118-811B6E170",
        "119-8000DB3C0"
      ],
      "total_flow": 7252.86,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 118-811B6E170 -> 119-8000DB3C0: risk score 1.00 on $7,252.86 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction",
        "Shell Company Funnel"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 14,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          13,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "118-811B6E170",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00098",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9994,
      "entities": [
        "11-80022DF30",
        "20-80016A6A0"
      ],
      "entity_names": [
        "11-80022DF30",
        "20-80016A6A0"
      ],
      "total_flow": 14838.4,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 11-80022DF30 -> 20-80016A6A0: risk score 1.00 on $14,838.40 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 4,
        "windows": [
          4,
          6,
          8,
          10
        ],
        "primary_recurring_entity": "11-80022DF30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-21486"
    },
    {
      "alert_id": "ALERT_ML_00101",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9993,
      "entities": [
        "12719-807214430",
        "214529-80567CFE0"
      ],
      "entity_names": [
        "12719-807214430",
        "214529-80567CFE0"
      ],
      "total_flow": 8170.63,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 12719-807214430 -> 214529-80567CFE0: risk score 1.00 on $8,170.63 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          7,
          9
        ],
        "primary_recurring_entity": "12719-807214430",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-19578"
    },
    {
      "alert_id": "ALERT_ML_00105",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9993,
      "entities": [
        "1-800459750",
        "21258-8028E8460"
      ],
      "entity_names": [
        "1-800459750",
        "21258-8028E8460"
      ],
      "total_flow": 13313.45,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 1-800459750 -> 21258-8028E8460: risk score 1.00 on $13,313.45 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 4,
        "windows": [
          8,
          9,
          10,
          11
        ],
        "primary_recurring_entity": "21258-8028E8460",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25101"
    },
    {
      "alert_id": "ALERT_ML_00106",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9993,
      "entities": [
        "15231-8042E41B0",
        "220888-808112D30"
      ],
      "entity_names": [
        "15231-8042E41B0",
        "220888-808112D30"
      ],
      "total_flow": 8169.53,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 15231-8042E41B0 -> 220888-808112D30: risk score 1.00 on $8,169.53 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          10,
          11
        ],
        "primary_recurring_entity": "220888-808112D30",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-19578"
    },
    {
      "alert_id": "ALERT_ML_00108",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9993,
      "entities": [
        "121-8000E1590",
        "118-811B9B110"
      ],
      "entity_names": [
        "121-8000E1590",
        "118-811B9B110"
      ],
      "total_flow": 9800.08,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 121-8000E1590 -> 118-811B9B110: risk score 1.00 on $9,800.08 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 1,
      "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
      "corroborated_by": [
        "Circular Transaction"
      ],
      "corroboration_type": "weak_entity_level",
      "corroboration_caveat": "Entity-level account sharing only; does not establish edge-level or topological agreement.",
      "escalation": {
        "level": 3,
        "label": "Seen in 3+ windows",
        "window_count": 13,
        "windows": [
          0,
          1,
          3,
          4,
          5,
          6,
          7,
          8,
          9,
          11,
          14,
          15,
          16
        ],
        "primary_recurring_entity": "121-8000E1590",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 3+ windows",
      "incident_id": "INC-25493"
    },
    {
      "alert_id": "ALERT_ML_00109",
      "pattern_type": "ML-Detected Anomaly",
      "severity": "CRITICAL",
      "confidence": 99.9,
      "ml_score": 0.9993,
      "entities": [
        "1547-8002E86B0",
        "1686-8010D33A0"
      ],
      "entity_names": [
        "1547-8002E86B0",
        "1686-8010D33A0"
      ],
      "total_flow": 10388.14,
      "algorithm": "XGBoost_Model",
      "source": "ml",
      "description": "ML model (XGBoost_Model) flagged the counterparty relationship 1547-8002E86B0 -> 1686-8010D33A0: risk score 1.00 on $10,388.14 across 1 transaction(s).",
      "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
      "tier": 2,
      "tier_label": "Tier 2 (ML Anomaly)",
      "corroborated_by": [],
      "corroboration_type": "none",
      "corroboration_caveat": null,
      "escalation": {
        "level": 2,
        "label": "Seen in 2 windows",
        "window_count": 2,
        "windows": [
          9,
          11
        ],
        "primary_recurring_entity": "1547-8002E86B0",
        "missing_timestamp": false,
        "status": "resolved"
      },
      "latest_decision": null,
      "partition": "test",
      "recurrence_label": "Seen in 2 windows",
      "incident_id": "INC-0005"
    }
  ]
}
```

---

### 5. `GET /api/alerts/ALERT_ML_00265`
```json
{
  "alert_id": "ALERT_ML_00265",
  "pattern_type": "ML-Detected Anomaly",
  "severity": "CRITICAL",
  "confidence": 99.8,
  "ml_score": 0.9982,
  "entities": [
    "241121-80F01B390",
    "17863-810C289B0"
  ],
  "entity_names": [
    "241121-80F01B390",
    "17863-810C289B0"
  ],
  "total_flow": 10627.58,
  "algorithm": "XGBoost_Model",
  "source": "ml",
  "description": "ML model (XGBoost_Model) flagged the counterparty relationship 241121-80F01B390 -> 17863-810C289B0: risk score 1.00 on $10,627.58 across 1 transaction(s).",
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
    "label": "Seen in 3+ windows",
    "window_count": 4,
    "windows": [
      7,
      9,
      10,
      11
    ],
    "primary_recurring_entity": "17863-810C289B0",
    "missing_timestamp": false,
    "status": "resolved"
  },
  "latest_decision": null,
  "partition": "test",
  "recurrence_label": "Seen in 3+ windows",
  "incident_id": "INC-25610"
}
```

---

### 6. `GET /api/alerts/ALERT_ML_00265/evidence-pack`
```json
{
  "alert_id": "ALERT_ML_00265",
  "pattern_type": "ML-Detected Anomaly",
  "severity": "CRITICAL",
  "tier": 1,
  "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
  "ml_score": 0.9982,
  "total_flow": 10627.58,
  "partition": "test",
  "entities": [
    "241121-80F01B390",
    "17863-810C289B0"
  ],
  "top_transactions": [
    {
      "transaction_id": "IBM00016878",
      "timestamp": "2022-09-10 11:38:00",
      "sender_id": "241121-80F01B390",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 10627.58,
      "payment_format": "ACH",
      "is_fraud": true
    }
  ],
  "recurrence_window": {
    "start_time": "2022-09-10 11:38:00",
    "end_time": "2022-09-10 11:38:00",
    "transaction_count": 1,
    "total_window_amount_usd": 10627.58
  },
  "fired_rules": [
    {
      "rule_name": "Smurfing / Structuring",
      "threshold": "Fan-in >= 4 senders, structured amounts between $5,000.00 and $10,000.00 USD",
      "description": "Multiple correlated senders structuring transfers just below regulatory reporting thresholds"
    }
  ],
  "top_shap_features": [
    {
      "feature": "sender_log_out_strength",
      "importance": 1.3519,
      "direction": "elevated outgoing flow velocity"
    },
    {
      "feature": "upi_share",
      "importance": 1.1361,
      "direction": "high automated instant payment concentration"
    },
    {
      "feature": "log_min_amount",
      "importance": 0.4104,
      "direction": "structured minimum transaction threshold"
    },
    {
      "feature": "high_value_rail_share",
      "importance": 0.3522,
      "direction": "routing through large-value payment rails"
    },
    {
      "feature": "weekend_ratio",
      "importance": 0.3378,
      "direction": "atypical non-business-hours activity"
    }
  ],
  "linked_incident": {
    "incident_id": "INC-25610",
    "total_flow": 99677.77,
    "worst_severity": "CRITICAL",
    "primary_pattern": "ML-Detected Anomaly",
    "alert_count": 12,
    "entity_count": 12
  },
  "caveats": [
    "Synthetic enriched benchmark prevalence (50x uplift over IBM AML HI-Small source: 0.103% enriched to 5.177%).",
    "Uncalibrated risk scores saturate near 1.00; score ordering among top alerts is not meaningful.",
    "TreeSHAP attributions indicate predictive tree path weights, not causal or legal evidence.",
    "Rule detectors enforce an emission cap of 50 alerts per typology; counts are not prevalence.",
    "Decision-support surveillance output: strictly requires analyst review before regulatory filing or account actions."
  ],
  "grounding_index": {
    "allowed_ids": [
      "17863-810C289B0",
      "241121-80F01B390",
      "ALERT_ML_00265",
      "IBM00016878",
      "INC-25610"
    ],
    "allowed_numbers": [
      0.0,
      0.001,
      0.103,
      0.3378,
      0.3522,
      0.4104,
      0.5,
      0.8,
      0.9982,
      1.0,
      1.1,
      1.1361,
      1.3519,
      2.0,
      3.0,
      4.0,
      5.0,
      5.177,
      5.18,
      6.0,
      7.0,
      10.0,
      12.0,
      15.0,
      20.0,
      24.0,
      25.0,
      50.0,
      100.0,
      150.0,
      500.0,
      1000.0,
      5000.0,
      10000.0,
      10627.58,
      99677.77
    ]
  }
}
```

---

### 7. `POST /api/alerts/ALERT_ML_00265/assistant/explain`
```json
{
  "alert_id": "ALERT_ML_00265",
  "mode": "template",
  "explanation": "### Compliance Investigation Brief: Alert `ALERT_ML_00265`\n\n**Classification:** `Tier 1 (Weak Entity-Level Corroboration - Shared Account)` (CRITICAL Severity) | **Pattern:** `ML-Detected Anomaly` | **ML Risk Score (Uncalibrated):** `0.9982`\n**Primary Entity Relationship:** `241121-80F01B390` -> `17863-810C289B0`\n**Cumulative Associated Volume:** `$10,627.58 USD`\n\n#### 1. Factual Transaction Context & Recurrence\n- Observation window: `2022-09-10 11:38:00` to `2022-09-10 11:38:00`.\n- Retrieved `1` representative transaction(s) associated with this relationship.\n- Highest value transfer: Transaction `IBM00016878` of `$10,627.58 USD` via `ACH`.\n- Linked Case: Consolidated under Incident `INC-25610` with 12 total alert(s).\n\n#### 2. Corroborating Heuristic Typologies\n- **Smurfing / Structuring**: Threshold criteria `Fan-in >= 4 senders, structured amounts between $5,000.00 and $10,000.00 USD`. Multiple correlated senders structuring transfers just below regulatory reporting thresholds.\n\n#### 3. Key Model Attributions (TreeSHAP)\n- Top predictive signal: `sender_log_out_strength` (weight: `1.3519`) indicating `elevated outgoing flow velocity`.\n- Secondary channel signal: `upi_share` (weight: `1.1361`) indicating `high automated instant payment concentration`.\n\n#### 4. Compliance Caveats & Operational Status\n- **Statistical Anomaly**: High risk score indicates divergence from peer baseline behaviors in synthetic laboratory benchmarks; it is not legal proof.\n- **Base-Rate Uplift**: Model benchmark uses a 50x enriched fraud prevalence (~5.18%).\n\n> **MANDATORY NOTICE**: This investigative brief **requires analyst review** before escalation, SAR filing, or customer outreach.",
  "grounding_checks": {
    "mandatory_phrase_present": true,
    "banned_words_absent": true,
    "cited_ids_valid": true,
    "numeric_values_grounded": true
  },
  "validation_passed": true,
  "validation_errors": [],
  "draft_sha256": "f169f7c215e510a5363dcae5559b8f1c0acd2c40b52fd903be0f88dd7f918e1c",
  "audit_event_id": 1
}
```

---

### 8. `POST /api/alerts/ALERT_ML_00265/decision`
```json
{
  "id": 1,
  "incident_id": "INC-25610",
  "alert_id": "ALERT_ML_00265",
  "action": "escalate",
  "note": "Documented sample decision on alert for SAR review.",
  "user_id": 1,
  "user_role": "analyst",
  "analyst_id": "analyst_docs_demo",
  "timestamp": "2026-11-21T11:26:26.067557+00:00",
  "prev_hash": "0000000000000000000000000000000000000000000000000000000000000000",
  "row_hash": "df23fff0914ed798e64ac6fa9af86c4c1181e41c08b9417856c28a170958bd6b"
}
```

---

### 9. `GET /api/alerts/ALERT_ML_00265/narrative`
```json
{
  "incident_id": "INC-ALERT_ML_00265",
  "summary_markdown": "### Investigation Summary for Incident `INC-ALERT_ML_00265`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9982`\n**Constituent Alerts (1):** `ALERT_ML_00265`\n**Associated Accounts (2):** `241121-80F01B390`, `17863-810C289B0`\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$10,627.58 USD** was transacted across 11 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-06 01:21:00`, with latest activity observed at `2022-09-12 09:18:00`.\n- **Corroborated Typologies:** `Smurfing / Structuring`.\n- **Verified Transaction References (10 of 11):** `IBM00099646`, `IBM00034696`, `IBM00073992`, `IBM00016878`, `IBM00095948`, `IBM00034663`, `IBM00075926`, `IBM00087776`, `IBM00081896`, `IBM00045424`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00265"
  ],
  "referenced_account_ids": [
    "241121-80F01B390",
    "17863-810C289B0"
  ],
  "referenced_transaction_ids": [
    "IBM00099646",
    "IBM00034696",
    "IBM00073992",
    "IBM00016878",
    "IBM00095948",
    "IBM00034663",
    "IBM00075926",
    "IBM00087776",
    "IBM00081896",
    "IBM00045424",
    "IBM00017434"
  ],
  "requires_analyst_review": true,
  "caveats": [
    "Generated deterministically from retrieved transaction evidence.",
    "Prevalence enriched benchmark (~5.18%).",
    "Requires analyst review before taking action."
  ]
}
```

---

### 10. `GET /api/alerts/ALERT_ML_00265/explanation`
```json
{
  "alert_id": "ALERT_ML_00265",
  "entities": [
    "241121-80F01B390",
    "17863-810C289B0"
  ],
  "ml_score": 0.9982,
  "confidence": 99.8,
  "severity": "CRITICAL",
  "tier": 1,
  "tier_label": "Tier 1 (Weak Entity-Level Corroboration - Shared Account)",
  "top_shap_features": [
    {
      "feature": "sender_log_out_strength",
      "importance": 1.3519,
      "direction": "elevated outgoing flow"
    },
    {
      "feature": "upi_share",
      "importance": 1.1361,
      "direction": "high automated instant payment concentration"
    },
    {
      "feature": "log_min_amount",
      "importance": 0.4104,
      "direction": "structured minimum transaction threshold"
    },
    {
      "feature": "high_value_rail_share",
      "importance": 0.3522,
      "direction": "routing through large-value payment rails"
    },
    {
      "feature": "weekend_ratio",
      "importance": 0.3378,
      "direction": "atypical non-business-hours activity"
    }
  ],
  "fired_typology_rules": [
    "Smurfing / Structuring"
  ],
  "risk_narrative": "The operational XGBoost model flagged directed counterparty edge 241121-80F01B390 -> 17863-810C289B0 with a model score (uncalibrated) of 0.9982. Key risk drivers include elevated transaction velocity and payment channel concentration. The counterparty relationship was corroborated by rule detector(s): Smurfing / Structuring.",
  "caveat": "SHAP attributions indicate predictive correlation on historical benchmark data, not causal confirmation of suspicious activity. Requires analyst review."
}
```

---

### 11. `GET /api/incidents?page=1&limit=2`
```json
{
  "total": 9926,
  "page": 1,
  "page_size": 50,
  "total_pages": 199,
  "items": [
    {
      "incident_id": "INC-0001",
      "alert_ids": [
        "ALERT_ML_00072",
        "ALERT_ML_00123",
        "ALERT_ML_00131",
        "ALERT_ML_00159"
      ],
      "alert_count": 4,
      "entities": [
        "123288-80C3B54A0",
        "239453-80E57ABE0",
        "25637-808FC9C70",
        "2843-80FBDD530"
      ],
      "entity_count": 4,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9995,
      "total_flow": 60784.36,
      "clustering_rationale": "Grouped 4 alert(s) sharing 4 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 2
    },
    {
      "incident_id": "INC-0002",
      "alert_ids": [
        "ALERT_ML_00082",
        "ALERT_ML_00083",
        "ALERT_ML_00086",
        "ALERT_ML_00156",
        "ALERT_ML_00180"
      ],
      "alert_count": 5,
      "entities": [
        "11107-80171C720",
        "18200-803118000",
        "215803-806CBBE20",
        "217125-8073CD950",
        "2454-806E8ADD0"
      ],
      "entity_count": 5,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9995,
      "total_flow": 74017.35,
      "clustering_rationale": "Grouped 5 alert(s) sharing 5 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 5
    },
    {
      "incident_id": "INC-0004",
      "alert_ids": [
        "ALERT_ML_00115",
        "ALERT_ML_00143",
        "ALERT_ML_00310",
        "ALERT_ML_00327",
        "ALERT_ML_00379",
        "ALERT_ML_00997"
      ],
      "alert_count": 6,
      "entities": [
        "148350-811FFF630",
        "148350-812D0C3C0",
        "50528-812D0C600"
      ],
      "entity_count": 3,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9993,
      "total_flow": 326025.36,
      "clustering_rationale": "Grouped 6 alert(s) sharing 3 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 6
    },
    {
      "incident_id": "INC-0005",
      "alert_ids": [
        "ALERT_ML_00109",
        "ALERT_ML_00213",
        "ALERT_ML_00321",
        "ALERT_ML_00342"
      ],
      "alert_count": 4,
      "entities": [
        "10-806194950",
        "1547-8002E86B0",
        "1686-8010D33A0",
        "19740-80E93E900"
      ],
      "entity_count": 4,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9993,
      "total_flow": 41154.64,
      "clustering_rationale": "Grouped 4 alert(s) sharing 4 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 4
    },
    {
      "incident_id": "INC-0007",
      "alert_ids": [
        "ALERT_ML_00192",
        "ALERT_ML_00275",
        "ALERT_ML_00418",
        "ALERT_ML_00529",
        "ALERT_ML_02036"
      ],
      "alert_count": 5,
      "entities": [
        "17400-80DFAB280",
        "24811-80B8C9580",
        "2824-801DAF060",
        "3489-8014C0730"
      ],
      "entity_count": 4,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9987,
      "total_flow": 59523.99,
      "clustering_rationale": "Grouped 5 alert(s) sharing 4 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0008",
      "alert_ids": [
        "ALERT_ML_00289",
        "ALERT_ML_00315",
        "ALERT_ML_00448",
        "ALERT_ML_00538",
        "ALERT_ML_00600",
        "ALERT_ML_00714",
        "ALERT_ML_00716",
        "ALERT_ML_00724",
        "ALERT_ML_00870",
        "ALERT_ML_01026",
        "ALERT_ML_18983",
        "ALERT_ML_35981",
        "ALERT_RULE_FUNNEL_0046"
      ],
      "alert_count": 13,
      "entities": [
        "10709-80692A790",
        "113935-807B6EA00",
        "1665-8005A25A0",
        "1674-801DB6940",
        "17222-8041EDC70",
        "17729-80720B3B0",
        "18819-805B9B260",
        "20-801A29950",
        "22-8078DC6E0",
        "25536-8043410B0",
        "3149-8032FADC0"
      ],
      "entity_count": 11,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly",
        "Shell Company Funnel"
      ],
      "max_ml_score": 0.9981,
      "total_flow": 57000.94,
      "clustering_rationale": "Grouped 13 alert(s) sharing 11 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "test"
      ],
      "out_of_sample_alert_count": 10
    },
    {
      "incident_id": "INC-0009",
      "alert_ids": [
        "ALERT_ML_00376",
        "ALERT_ML_00603",
        "ALERT_ML_00641",
        "ALERT_ML_00745",
        "ALERT_ML_00783",
        "ALERT_ML_00794",
        "ALERT_ML_00813",
        "ALERT_ML_00821",
        "ALERT_ML_01238",
        "ALERT_ML_18123"
      ],
      "alert_count": 10,
      "entities": [
        "1-80C707860",
        "10-8060EC5E0",
        "116843-80633DF30",
        "1241-8040A5960",
        "13264-8022CFEB0",
        "23402-8022CFF00",
        "240971-80EEC7720",
        "29069-807CD84A0",
        "3149-808582E80"
      ],
      "entity_count": 9,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9976,
      "total_flow": 10139687.54,
      "clustering_rationale": "Grouped 10 alert(s) sharing 9 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 6
    },
    {
      "incident_id": "INC-0010",
      "alert_ids": [
        "ALERT_ML_00228",
        "ALERT_ML_00232",
        "ALERT_ML_00233",
        "ALERT_ML_00333",
        "ALERT_ML_00546",
        "ALERT_ML_00658",
        "ALERT_ML_00676",
        "ALERT_ML_00777",
        "ALERT_ML_00802",
        "ALERT_ML_00910",
        "ALERT_ML_01110",
        "ALERT_ML_01385",
        "ALERT_ML_01397",
        "ALERT_ML_01501"
      ],
      "alert_count": 14,
      "entities": [
        "1-8029FC480",
        "116214-80CD829F0",
        "12979-80593EE80",
        "17863-81198DE10",
        "235509-80CEC5700",
        "235509-80D86A880",
        "26174-8099B03F0",
        "43735-8107BB990",
        "9371-8081AFAE0"
      ],
      "entity_count": 9,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9985,
      "total_flow": 192013.92,
      "clustering_rationale": "Grouped 14 alert(s) sharing 9 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 14
    },
    {
      "incident_id": "INC-0012",
      "alert_ids": [
        "ALERT_ML_01800"
      ],
      "alert_count": 1,
      "entities": [
        "123288-8127528B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9189,
      "total_flow": 13201.75,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0014",
      "alert_ids": [
        "ALERT_ML_00972",
        "ALERT_ML_01622",
        "ALERT_ML_01623",
        "ALERT_ML_01641",
        "ALERT_ML_01657",
        "ALERT_ML_01664",
        "ALERT_ML_01666",
        "ALERT_ML_01667",
        "ALERT_ML_01735",
        "ALERT_ML_01749",
        "ALERT_ML_02028",
        "ALERT_ML_09587"
      ],
      "alert_count": 12,
      "entities": [
        "11852-8088A4AE0",
        "119880-8078AF360",
        "130637-80D286160",
        "16224-809E8F160",
        "19535-806A570E0",
        "221374-80854F3A0",
        "227786-80E47F580",
        "2439-8019B4700",
        "28183-8093F1270",
        "28693-80DE5AFC0",
        "2915-8069EB270",
        "29191-8114B6040"
      ],
      "entity_count": 12,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9886,
      "total_flow": 18383.76,
      "clustering_rationale": "Grouped 12 alert(s) sharing 12 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0015",
      "alert_ids": [
        "ALERT_ML_02042"
      ],
      "alert_count": 1,
      "entities": [
        "12803-8116B7A00",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "HIGH",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.8501,
      "total_flow": 65412662.46,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0016",
      "alert_ids": [
        "ALERT_ML_01515",
        "ALERT_ML_01799",
        "ALERT_ML_01825",
        "ALERT_ML_01927",
        "ALERT_ML_01982",
        "ALERT_ML_02002",
        "ALERT_ML_02007",
        "ALERT_ML_02055",
        "ALERT_ML_02066",
        "ALERT_ML_02186",
        "ALERT_ML_02435",
        "ALERT_ML_29541",
        "ALERT_ML_31528",
        "ALERT_ML_36272",
        "ALERT_ML_38390",
        "ALERT_RULE_FUNNEL_0025"
      ],
      "alert_count": 16,
      "entities": [
        "10441-80B964800",
        "116-80E5C0180",
        "117-80E628160",
        "13154-8122474B0",
        "142836-811243150",
        "16927-806B12730",
        "16941-811B16940",
        "17554-806B5EBC0",
        "220-802AB9080",
        "231490-80E736F40",
        "239604-80F034CC0",
        "249118-811F76830",
        "25309-80A3FD9C0",
        "49365-812392F90"
      ],
      "entity_count": 14,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly",
        "Shell Company Funnel"
      ],
      "max_ml_score": 0.9627,
      "total_flow": 289846.88,
      "clustering_rationale": "Grouped 16 alert(s) sharing 14 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val"
      ],
      "out_of_sample_alert_count": 2
    },
    {
      "incident_id": "INC-0017",
      "alert_ids": [
        "ALERT_ML_01909",
        "ALERT_ML_02068"
      ],
      "alert_count": 2,
      "entities": [
        "410-805279430",
        "6010-802BA93F0",
        "70-100428660"
      ],
      "entity_count": 3,
      "worst_severity": "HIGH",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.8923,
      "total_flow": 28462.15,
      "clustering_rationale": "Grouped 2 alert(s) sharing 3 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0019",
      "alert_ids": [
        "ALERT_ML_01412",
        "ALERT_ML_01445",
        "ALERT_ML_01538",
        "ALERT_ML_01544",
        "ALERT_ML_01721",
        "ALERT_ML_01722",
        "ALERT_ML_01827",
        "ALERT_ML_01833",
        "ALERT_ML_02052",
        "ALERT_ML_02077",
        "ALERT_ML_02443",
        "ALERT_ML_06141",
        "ALERT_ML_07703",
        "ALERT_ML_08021",
        "ALERT_ML_11229",
        "ALERT_ML_21430",
        "ALERT_ML_30455",
        "ALERT_ML_31733",
        "ALERT_ML_34220"
      ],
      "alert_count": 19,
      "entities": [
        "11-8020BFF10",
        "12963-801BA1830",
        "1299-8010F8CE0",
        "13083-8025EF980",
        "13083-803CF7A80",
        "14766-805C42580",
        "15180-80BA603D0",
        "1522-802126270",
        "15863-8029A03B0",
        "220541-8083C1550",
        "223090-80BAEADA0",
        "23833-80426FC30",
        "23842-804EE25D0",
        "2439-80604C300",
        "25981-804EE2580",
        "2824-805DFF260",
        "410-80098E620",
        "70-1004286A8",
        "8539-805586820"
      ],
      "entity_count": 19,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9717,
      "total_flow": 124691461.15,
      "clustering_rationale": "Grouped 19 alert(s) sharing 19 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 16
    },
    {
      "incident_id": "INC-0020",
      "alert_ids": [
        "ALERT_ML_02109"
      ],
      "alert_count": 1,
      "entities": [
        "25075-8024290A0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "HIGH",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.8168,
      "total_flow": 19841.82,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0022",
      "alert_ids": [
        "ALERT_ML_00209",
        "ALERT_ML_00711",
        "ALERT_ML_00780",
        "ALERT_ML_00781",
        "ALERT_ML_00782",
        "ALERT_ML_00834",
        "ALERT_ML_00876",
        "ALERT_ML_00917",
        "ALERT_ML_00933",
        "ALERT_ML_01016",
        "ALERT_ML_01143",
        "ALERT_ML_02135",
        "ALERT_ML_25627"
      ],
      "alert_count": 13,
      "entities": [
        "138335-80F181A50",
        "13917-80E16D0B0",
        "14549-8112C4010",
        "16643-80762FE70",
        "18405-806ED11A0",
        "19329-807A249F0",
        "21258-80088E940",
        "21575-8105CFDC0",
        "27365-80DE18E90",
        "28-80A114780",
        "28827-806DEA990",
        "41407-80F454910",
        "42373-8124B1D90"
      ],
      "entity_count": 13,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9986,
      "total_flow": 711659.71,
      "clustering_rationale": "Grouped 13 alert(s) sharing 13 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 13
    },
    {
      "incident_id": "INC-0023",
      "alert_ids": [
        "ALERT_ML_02136"
      ],
      "alert_count": 1,
      "entities": [
        "250508-813094F40",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "HIGH",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.8008,
      "total_flow": 261.4,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0024",
      "alert_ids": [
        "ALERT_ML_02145"
      ],
      "alert_count": 1,
      "entities": [
        "5836-81336FCC0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7944,
      "total_flow": 15801.1,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0026",
      "alert_ids": [
        "ALERT_ML_02177"
      ],
      "alert_count": 1,
      "entities": [
        "219184-80C0D8D70",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7802,
      "total_flow": 1865828.03,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0031",
      "alert_ids": [
        "ALERT_ML_02215"
      ],
      "alert_count": 1,
      "entities": [
        "111425-8051886C0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7559,
      "total_flow": 2319256.66,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0034",
      "alert_ids": [
        "ALERT_ML_02235",
        "ALERT_ML_02242"
      ],
      "alert_count": 2,
      "entities": [
        "14387-808D6DF20",
        "19-8095843D0",
        "23402-80498D100"
      ],
      "entity_count": 3,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7464,
      "total_flow": 25035.99,
      "clustering_rationale": "Grouped 2 alert(s) sharing 3 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 2
    },
    {
      "incident_id": "INC-0035",
      "alert_ids": [
        "ALERT_ML_00116",
        "ALERT_ML_00119",
        "ALERT_ML_00152",
        "ALERT_ML_00181",
        "ALERT_ML_00202",
        "ALERT_ML_00230",
        "ALERT_ML_00251",
        "ALERT_ML_00268",
        "ALERT_ML_00377",
        "ALERT_ML_00621",
        "ALERT_ML_01221",
        "ALERT_ML_01222",
        "ALERT_ML_01292",
        "ALERT_ML_01293",
        "ALERT_ML_01301",
        "ALERT_ML_01335",
        "ALERT_ML_01356",
        "ALERT_ML_01391",
        "ALERT_ML_01407",
        "ALERT_ML_01483",
        "ALERT_ML_01528",
        "ALERT_ML_01555",
        "ALERT_ML_01796",
        "ALERT_ML_01973",
        "ALERT_ML_02156",
        "ALERT_ML_02245",
        "ALERT_ML_03262",
        "ALERT_ML_06437",
        "ALERT_ML_30378",
        "ALERT_ML_37554"
      ],
      "alert_count": 30,
      "entities": [
        "10-800E9F0B0",
        "116845-8080939D0",
        "117-80E50A610",
        "12803-80C815B70",
        "13327-8021BC810",
        "1411-8035F0020",
        "147241-812A129E0",
        "15085-81121FAB0",
        "21615-80B0F1830",
        "222697-8087F4940",
        "22422-808682AC0",
        "225454-80974CBF0",
        "228054-80A49BA50",
        "2591-801A8B2F0",
        "27120-809F77020",
        "3149-80156DE70",
        "4403-802555EE0",
        "5836-80DEE3B40",
        "70-100428660"
      ],
      "entity_count": 19,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9993,
      "total_flow": 14985533.84,
      "clustering_rationale": "Grouped 30 alert(s) sharing 19 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 20
    },
    {
      "incident_id": "INC-0036",
      "alert_ids": [
        "ALERT_ML_02246"
      ],
      "alert_count": 1,
      "entities": [
        "26592-80ADF67A0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.74,
      "total_flow": 579408.91,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0037",
      "alert_ids": [
        "ALERT_ML_02251"
      ],
      "alert_count": 1,
      "entities": [
        "23402-8022AA470",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7355,
      "total_flow": 23895.56,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0038",
      "alert_ids": [
        "ALERT_ML_02253"
      ],
      "alert_count": 1,
      "entities": [
        "19329-80AE91D70",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7353,
      "total_flow": 307.31,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0039",
      "alert_ids": [
        "ALERT_ML_02256"
      ],
      "alert_count": 1,
      "entities": [
        "111491-80DCAC300",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7338,
      "total_flow": 4.56,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0041",
      "alert_ids": [
        "ALERT_ML_02283"
      ],
      "alert_count": 1,
      "entities": [
        "3149-802435F70",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7165,
      "total_flow": 696633.07,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0042",
      "alert_ids": [
        "ALERT_ML_02285"
      ],
      "alert_count": 1,
      "entities": [
        "46504-813ECCF90",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7161,
      "total_flow": 46510866.6,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0043",
      "alert_ids": [
        "ALERT_ML_02287"
      ],
      "alert_count": 1,
      "entities": [
        "1124-80087FCB0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7155,
      "total_flow": 182.14,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0047",
      "alert_ids": [
        "ALERT_ML_02305"
      ],
      "alert_count": 1,
      "entities": [
        "1729-8008069F0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7029,
      "total_flow": 24158.75,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0048",
      "alert_ids": [
        "ALERT_ML_02308"
      ],
      "alert_count": 1,
      "entities": [
        "149488-813D0DB90",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7003,
      "total_flow": 32709.7,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0051",
      "alert_ids": [
        "ALERT_ML_02311"
      ],
      "alert_count": 1,
      "entities": [
        "16586-80B391A00",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6986,
      "total_flow": 11976.68,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0052",
      "alert_ids": [
        "ALERT_ML_02312"
      ],
      "alert_count": 1,
      "entities": [
        "19601-80C26C8B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6986,
      "total_flow": 15871.94,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0053",
      "alert_ids": [
        "ALERT_ML_02319"
      ],
      "alert_count": 1,
      "entities": [
        "11904-801A758E0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6925,
      "total_flow": 331304.81,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0055",
      "alert_ids": [
        "ALERT_ML_02321"
      ],
      "alert_count": 1,
      "entities": [
        "225156-809C31A60",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6908,
      "total_flow": 423.23,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0056",
      "alert_ids": [
        "ALERT_ML_02324"
      ],
      "alert_count": 1,
      "entities": [
        "45951-811108EA0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6881,
      "total_flow": 27015765.68,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0058",
      "alert_ids": [
        "ALERT_ML_02333"
      ],
      "alert_count": 1,
      "entities": [
        "1412-802D514B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6818,
      "total_flow": 5955950.52,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0059",
      "alert_ids": [
        "ALERT_ML_02337"
      ],
      "alert_count": 1,
      "entities": [
        "228597-812B466F0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6804,
      "total_flow": 296.53,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0060",
      "alert_ids": [
        "ALERT_ML_02338"
      ],
      "alert_count": 1,
      "entities": [
        "221332-807F3B7B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6787,
      "total_flow": 698.88,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0064",
      "alert_ids": [
        "ALERT_ML_02353"
      ],
      "alert_count": 1,
      "entities": [
        "219184-80FEA8640",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6668,
      "total_flow": 20099.66,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0068",
      "alert_ids": [
        "ALERT_ML_00452",
        "ALERT_ML_00614",
        "ALERT_ML_00687",
        "ALERT_ML_00727",
        "ALERT_ML_00769",
        "ALERT_ML_00774",
        "ALERT_ML_01076",
        "ALERT_ML_01125",
        "ALERT_ML_01179",
        "ALERT_ML_01788",
        "ALERT_ML_01848",
        "ALERT_ML_01917",
        "ALERT_ML_02041",
        "ALERT_ML_02090",
        "ALERT_ML_02365",
        "ALERT_ML_04517",
        "ALERT_ML_06620",
        "ALERT_ML_16255",
        "ALERT_ML_25787"
      ],
      "alert_count": 19,
      "entities": [
        "10-80049A310",
        "122055-80932E380",
        "12461-81286FA70",
        "1292-8003B00D0",
        "1420-80437D050",
        "1522-8009C77C0",
        "1522-800C78E20",
        "1522-802D0FB40",
        "16163-807CA3510",
        "1665-8005D13F0",
        "16787-806C896A0",
        "1853-8055AE170",
        "212818-804A8B6A0",
        "21749-800B68E00",
        "219805-807B705E0",
        "22164-800EF3D90",
        "24811-802043170",
        "26024-802DB2F60",
        "2915-800C64BB0",
        "513-8007354D0"
      ],
      "entity_count": 20,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9969,
      "total_flow": 2319511.42,
      "clustering_rationale": "Grouped 19 alert(s) sharing 20 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train",
        "val",
        "test"
      ],
      "out_of_sample_alert_count": 3
    },
    {
      "incident_id": "INC-0069",
      "alert_ids": [
        "ALERT_ML_02368"
      ],
      "alert_count": 1,
      "entities": [
        "22736-80D4CE170",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6572,
      "total_flow": 11890.63,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0072",
      "alert_ids": [
        "ALERT_ML_02373"
      ],
      "alert_count": 1,
      "entities": [
        "1292-8042727B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6549,
      "total_flow": 67.39,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0073",
      "alert_ids": [
        "ALERT_ML_02379"
      ],
      "alert_count": 1,
      "entities": [
        "152980-813FE9B60",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.651,
      "total_flow": 10708.6,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0075",
      "alert_ids": [
        "ALERT_ML_02394"
      ],
      "alert_count": 1,
      "entities": [
        "12-8032F7300",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6457,
      "total_flow": 236.94,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0076",
      "alert_ids": [
        "ALERT_ML_02395"
      ],
      "alert_count": 1,
      "entities": [
        "2439-807D71BD0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6454,
      "total_flow": 1178589.54,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0077",
      "alert_ids": [
        "ALERT_ML_02400"
      ],
      "alert_count": 1,
      "entities": [
        "18902-803842940",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6444,
      "total_flow": 12393.22,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0078",
      "alert_ids": [
        "ALERT_ML_02402"
      ],
      "alert_count": 1,
      "entities": [
        "10-807D4B1C0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6438,
      "total_flow": 168.85,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "test"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0081",
      "alert_ids": [
        "ALERT_ML_02418"
      ],
      "alert_count": 1,
      "entities": [
        "4503-80A1C1A40",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6353,
      "total_flow": 12720.52,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    },
    {
      "incident_id": "INC-0082",
      "alert_ids": [
        "ALERT_ML_02420"
      ],
      "alert_count": 1,
      "entities": [
        "16136-80E5DCF10",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6344,
      "total_flow": 13664463.76,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "val"
      ],
      "out_of_sample_alert_count": 1
    }
  ]
}
```

---

### 12. `GET /api/incidents/INC-25610`
```json
{
  "incident_id": "INC-25610",
  "alert_ids": [
    "ALERT_ML_00265",
    "ALERT_ML_00748",
    "ALERT_ML_00843",
    "ALERT_ML_00864",
    "ALERT_ML_00960",
    "ALERT_ML_00961",
    "ALERT_ML_00964",
    "ALERT_ML_00989",
    "ALERT_ML_01013",
    "ALERT_ML_01489",
    "ALERT_ML_05151",
    "ALERT_RULE_SMURF_0017"
  ],
  "alert_count": 12,
  "entities": [
    "116425-806478850",
    "117143-8064AAA20",
    "13554-810F5ED30",
    "139298-80E95D6A0",
    "14277-8067EE4E0",
    "14549-804E76DF0",
    "17863-810C289B0",
    "18067-8038A96B0",
    "228540-810E62EB0",
    "231744-80C1898B0",
    "241121-80F01B390",
    "28800-80BF6C070"
  ],
  "entity_count": 12,
  "worst_severity": "CRITICAL",
  "primary_pattern": "ML-Detected Anomaly",
  "patterns": [
    "ML-Detected Anomaly",
    "Smurfing / Structuring"
  ],
  "max_ml_score": 0.9982,
  "total_flow": 99677.77,
  "clustering_rationale": "Grouped 12 alert(s) sharing 12 counterparty account(s).",
  "decisions": [
    {
      "id": 1,
      "incident_id": "INC-25610",
      "alert_id": "ALERT_ML_00265",
      "action": "escalate",
      "note": "Documented sample decision on alert for SAR review.",
      "user_id": 1,
      "user_role": "analyst",
      "analyst_id": "analyst_docs_demo",
      "timestamp": "2026-11-21T11:26:26.067557+00:00",
      "prev_hash": "0000000000000000000000000000000000000000000000000000000000000000",
      "row_hash": "df23fff0914ed798e64ac6fa9af86c4c1181e41c08b9417856c28a170958bd6b"
    }
  ],
  "partitions": [
    "train",
    "val",
    "test"
  ],
  "out_of_sample_alert_count": 10
}
```

---

### 13. `GET /api/incidents/INC-25610/evidence-pack`
```json
{
  "incident_id": "INC-25610",
  "worst_severity": "CRITICAL",
  "primary_pattern": "ML-Detected Anomaly",
  "total_flow": 99677.77,
  "alert_count": 12,
  "entity_count": 12,
  "alert_ids": [
    "ALERT_ML_00265",
    "ALERT_ML_00748",
    "ALERT_ML_00843",
    "ALERT_ML_00864",
    "ALERT_ML_00960",
    "ALERT_ML_00961",
    "ALERT_ML_00964",
    "ALERT_ML_00989",
    "ALERT_ML_01013",
    "ALERT_ML_01489",
    "ALERT_ML_05151",
    "ALERT_RULE_SMURF_0017"
  ],
  "entities": [
    "116425-806478850",
    "117143-8064AAA20",
    "13554-810F5ED30",
    "139298-80E95D6A0",
    "14277-8067EE4E0",
    "14549-804E76DF0",
    "17863-810C289B0",
    "18067-8038A96B0",
    "228540-810E62EB0",
    "231744-80C1898B0",
    "241121-80F01B390",
    "28800-80BF6C070"
  ],
  "partitions": [
    "train",
    "val",
    "test"
  ],
  "top_transactions": [
    {
      "transaction_id": "IBM00034696",
      "timestamp": "2022-09-08 11:27:00",
      "sender_id": "231744-80C1898B0",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 15113.51,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00087776",
      "timestamp": "2022-09-10 18:52:00",
      "sender_id": "18067-8038A96B0",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 14968.7,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00017434",
      "timestamp": "2022-09-12 09:18:00",
      "sender_id": "116425-806478850",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 13159.22,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00045424",
      "timestamp": "2022-09-11 10:22:00",
      "sender_id": "13554-810F5ED30",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 11292.71,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00016878",
      "timestamp": "2022-09-10 11:38:00",
      "sender_id": "241121-80F01B390",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 10627.58,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00099646",
      "timestamp": "2022-09-06 01:21:00",
      "sender_id": "139298-80E95D6A0",
      "receiver_id": "241121-80F01B390",
      "amount_usd": 8390.23,
      "payment_format": "ACH",
      "is_fraud": false
    },
    {
      "transaction_id": "IBM00095948",
      "timestamp": "2022-09-10 12:39:00",
      "sender_id": "14549-804E76DF0",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 6609.33,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00075926",
      "timestamp": "2022-09-10 16:16:00",
      "sender_id": "117143-8064AAA20",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 6281.83,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00081896",
      "timestamp": "2022-09-11 09:50:00",
      "sender_id": "228540-810E62EB0",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 6074.88,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00034663",
      "timestamp": "2022-09-10 15:08:00",
      "sender_id": "14277-8067EE4E0",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 5768.58,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00070945",
      "timestamp": "2022-09-09 19:31:00",
      "sender_id": "1420-80153BC30",
      "receiver_id": "14549-804E76DF0",
      "amount_usd": 1825.55,
      "payment_format": "ACH",
      "is_fraud": false
    },
    {
      "transaction_id": "IBM00073992",
      "timestamp": "2022-09-08 18:56:00",
      "sender_id": "28800-80BF6C070",
      "receiver_id": "17863-810C289B0",
      "amount_usd": 1391.2,
      "payment_format": "ACH",
      "is_fraud": true
    },
    {
      "transaction_id": "IBM00081337",
      "timestamp": "2022-09-06 00:30:00",
      "sender_id": "1420-80153BC30",
      "receiver_id": "14549-804E76DF0",
      "amount_usd": 187.65,
      "payment_format": "ACH",
      "is_fraud": false
    }
  ],
  "recurrence_window": {
    "start_time": "2022-09-06 00:30:00",
    "end_time": "2022-09-12 09:18:00",
    "transaction_count": 13
  },
  "fired_rules": [
    {
      "rule_name": "Smurfing / Structuring",
      "threshold": "Fan-in >= 4 senders, structured amounts between $5,000.00 and $10,000.00 USD",
      "description": "Multiple correlated senders structuring transfers just below regulatory reporting thresholds"
    }
  ],
  "caveats": [
    "Generated deterministically from linked alerts and verified graph topology.",
    "Enriched benchmark dataset (~5.18% base rate).",
    "Generic SAR draft format is for internal compliance review; requires analyst review."
  ],
  "grounding_index": {
    "allowed_ids": [
      "116425-806478850",
      "117143-8064AAA20",
      "13554-810F5ED30",
      "139298-80E95D6A0",
      "1420-80153BC30",
      "14277-8067EE4E0",
      "14549-804E76DF0",
      "17863-810C289B0",
      "18067-8038A96B0",
      "228540-810E62EB0",
      "231744-80C1898B0",
      "241121-80F01B390",
      "28800-80BF6C070",
      "ALERT_ML_00265",
      "ALERT_ML_00748",
      "ALERT_ML_00843",
      "ALERT_ML_00864",
      "ALERT_ML_00960",
      "ALERT_ML_00961",
      "ALERT_ML_00964",
      "ALERT_ML_00989",
      "ALERT_ML_01013",
      "ALERT_ML_01489",
      "ALERT_ML_05151",
      "ALERT_RULE_SMURF_0017",
      "IBM00016878",
      "IBM00017434",
      "IBM00034663",
      "IBM00034696",
      "IBM00045424",
      "IBM00070945",
      "IBM00073992",
      "IBM00075926",
      "IBM00081337",
      "IBM00081896",
      "IBM00087776",
      "IBM00095948",
      "IBM00099646",
      "INC-25610"
    ],
    "allowed_numbers": [
      0.0,
      0.001,
      0.103,
      0.2647,
      0.5,
      0.8,
      0.9654,
      0.9871,
      0.9879,
      0.9887,
      0.9888,
      0.9906,
      0.9908,
      0.9923,
      0.9982,
      1.0,
      1.1,
      2.0,
      3.0,
      4.0,
      5.0,
      5.177,
      5.18,
      6.0,
      7.0,
      8.0,
      10.0,
      12.0,
      13.0,
      15.0,
      20.0,
      24.0,
      25.0,
      50.0,
      100.0,
      150.0,
      187.65,
      500.0,
      1000.0,
      1391.2,
      1825.55,
      5000.0,
      5768.58,
      6074.88,
      6281.83,
      6609.33,
      8390.23,
      10000.0,
      10627.58,
      11292.71,
      13159.22,
      14968.7,
      15113.51,
      24734.62,
      99677.77
    ]
  }
}
```

---

### 14. `POST /api/incidents/INC-25610/assistant/sar-draft`
```json
{
  "incident_id": "INC-25610",
  "mode": "template",
  "sar_narrative": "### FinCEN Suspicious Activity Report (SAR) Draft Narrative \u2014 Case `INC-25610`\n\n#### PART I: SUBJECT IDENTIFICATION\nThis investigative dossier covers 12 designated subject account(s): `116425-806478850`, `117143-8064AAA20`, `13554-810F5ED30`, `139298-80E95D6A0`, `14277-8067EE4E0`, `14549-804E76DF0`, `17863-810C289B0`, `18067-8038A96B0`....\nThe accounts were identified during periodic surveillance exhibiting coordinated `ML-Detected Anomaly` topological activity.\n\n#### PART II: SUMMARY OF SUSPICIOUS ACTIVITY\nDuring the surveillance window from `2022-09-06 00:30:00` to `2022-09-12 09:18:00`, the subjects transacted a total volume of approximately `$99,677.77 USD`. Activity triggered 12 distinct alert(s) across priority monitoring queues.\nAssigned severity rating: `CRITICAL`.\n\n#### PART III: CHRONOLOGICAL TRANSACTION BREAKDOWN\nA total of 13 verified transactions were retrieved for this incident cluster.\n- At `2022-09-08 11:27:00`, account `231744-80C1898B0` transferred `$15,113.51 USD` to `17863-810C289B0` via `ACH` (Ref: `IBM00034696`).\n- At `2022-09-10 18:52:00`, account `18067-8038A96B0` transferred `$14,968.70 USD` to `17863-810C289B0` via `ACH` (Ref: `IBM00087776`).\n- At `2022-09-12 09:18:00`, account `116425-806478850` transferred `$13,159.22 USD` to `17863-810C289B0` via `ACH` (Ref: `IBM00017434`).\n- At `2022-09-11 10:22:00`, account `13554-810F5ED30` transferred `$11,292.71 USD` to `17863-810C289B0` via `ACH` (Ref: `IBM00045424`).\n- At `2022-09-10 11:38:00`, account `241121-80F01B390` transferred `$10,627.58 USD` to `17863-810C289B0` via `ACH` (Ref: `IBM00016878`).\n\n#### PART IV: TYPOLOGY CORROBORATION & GRAPH TOPOLOGY\nThe counterparty pattern was corroborated by the following automated rule detector(s):\n- **Smurfing / Structuring**: `Fan-in >= 4 senders, structured amounts between $5,000.00 and $10,000.00 USD`. Multiple correlated senders structuring transfers just below regulatory reporting thresholds.\n\n#### PART V: DISPOSITION & COMPLIANCE SIGN-OFF\nThe patterns identified in this draft narrative exhibit anomalous structuring, rapid velocity, and atypical counterparty concentration consistent with money laundering typologies. This narrative is drafted for compliance records and regulatory evaluation.\n\n> **DISPOSITION**: Suspicious Activity Narrative drafted for compliance review. This case **requires analyst review** before formal submission to FinCEN or regulatory authorities.",
  "grounding_checks": {
    "mandatory_phrase_present": true,
    "banned_words_absent": true,
    "cited_ids_valid": true,
    "numeric_values_grounded": true
  },
  "validation_passed": true,
  "validation_errors": [],
  "draft_sha256": "66761d763af68355e13a08bd856fdfae324b002581fd3490b1d8b64c1f25169f",
  "audit_event_id": 2
}
```

---

### 15. `POST /api/incidents/INC-25610/decision`
```json
{
  "id": 2,
  "incident_id": "INC-25610",
  "alert_id": null,
  "action": "needs-info",
  "note": "Documented sample incident disposition requesting KYC refresh.",
  "user_id": 1,
  "user_role": "analyst",
  "analyst_id": "analyst_docs_demo",
  "timestamp": "2026-11-21T11:26:26.422262+00:00",
  "prev_hash": "df23fff0914ed798e64ac6fa9af86c4c1181e41c08b9417856c28a170958bd6b",
  "row_hash": "4e111517347b1f6f7705ace0084e565c8d0596583538ef4977f247deca14e44d"
}
```

---

### 16. `POST /api/incidents/INC-25610/summary`
```json
{
  "incident_id": "INC-25610",
  "summary_markdown": "### Investigation Summary for Incident `INC-25610`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9982`\n**Constituent Alerts (12):** `ALERT_ML_00265`, `ALERT_ML_00748`, `ALERT_ML_00843`, `ALERT_ML_00864`, `ALERT_ML_00960`, `ALERT_ML_00961`, `ALERT_ML_00964`, `ALERT_ML_00989`, `ALERT_ML_01013`, `ALERT_ML_01489`, `ALERT_ML_05151`, `ALERT_RULE_SMURF_0017`\n**Associated Accounts (12):** `116425-806478850`, `117143-8064AAA20`, `13554-810F5ED30`, `139298-80E95D6A0`, `14277-8067EE4E0`, `14549-804E76DF0`, `17863-810C289B0`, `18067-8038A96B0`...\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$99,677.77 USD** was transacted across 13 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-06 00:30:00`, with latest activity observed at `2022-09-12 09:18:00`.\n- **Corroborated Typologies:** `Smurfing / Structuring`, `ML-Detected Anomaly`.\n- **Verified Transaction References (10 of 13):** `IBM00081337`, `IBM00099646`, `IBM00034696`, `IBM00073992`, `IBM00070945`, `IBM00016878`, `IBM00095948`, `IBM00034663`, `IBM00075926`, `IBM00087776`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00265",
    "ALERT_ML_00748",
    "ALERT_ML_00843",
    "ALERT_ML_00864",
    "ALERT_ML_00960",
    "ALERT_ML_00961",
    "ALERT_ML_00964",
    "ALERT_ML_00989",
    "ALERT_ML_01013",
    "ALERT_ML_01489",
    "ALERT_ML_05151",
    "ALERT_RULE_SMURF_0017"
  ],
  "referenced_account_ids": [
    "116425-806478850",
    "117143-8064AAA20",
    "13554-810F5ED30",
    "139298-80E95D6A0",
    "14277-8067EE4E0",
    "14549-804E76DF0",
    "17863-810C289B0",
    "18067-8038A96B0",
    "228540-810E62EB0",
    "231744-80C1898B0",
    "241121-80F01B390",
    "28800-80BF6C070"
  ],
  "referenced_transaction_ids": [
    "IBM00081337",
    "IBM00099646",
    "IBM00034696",
    "IBM00073992",
    "IBM00070945",
    "IBM00016878",
    "IBM00095948",
    "IBM00034663",
    "IBM00075926",
    "IBM00087776",
    "IBM00081896",
    "IBM00045424",
    "IBM00017434"
  ],
  "requires_analyst_review": true,
  "caveats": [
    "Generated deterministically from retrieved transaction evidence.",
    "Prevalence enriched benchmark (~5.18%).",
    "Requires analyst review before taking action."
  ]
}
```

---

### 17. `GET /api/incidents/INC-25610/narrative`
```json
{
  "incident_id": "INC-25610",
  "summary_markdown": "### Investigation Summary for Incident `INC-25610`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9982`\n**Constituent Alerts (12):** `ALERT_ML_00265`, `ALERT_ML_00748`, `ALERT_ML_00843`, `ALERT_ML_00864`, `ALERT_ML_00960`, `ALERT_ML_00961`, `ALERT_ML_00964`, `ALERT_ML_00989`, `ALERT_ML_01013`, `ALERT_ML_01489`, `ALERT_ML_05151`, `ALERT_RULE_SMURF_0017`\n**Associated Accounts (12):** `116425-806478850`, `117143-8064AAA20`, `13554-810F5ED30`, `139298-80E95D6A0`, `14277-8067EE4E0`, `14549-804E76DF0`, `17863-810C289B0`, `18067-8038A96B0`...\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$99,677.77 USD** was transacted across 13 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-06 00:30:00`, with latest activity observed at `2022-09-12 09:18:00`.\n- **Corroborated Typologies:** `Smurfing / Structuring`, `ML-Detected Anomaly`.\n- **Verified Transaction References (10 of 13):** `IBM00081337`, `IBM00099646`, `IBM00034696`, `IBM00073992`, `IBM00070945`, `IBM00016878`, `IBM00095948`, `IBM00034663`, `IBM00075926`, `IBM00087776`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00265",
    "ALERT_ML_00748",
    "ALERT_ML_00843",
    "ALERT_ML_00864",
    "ALERT_ML_00960",
    "ALERT_ML_00961",
    "ALERT_ML_00964",
    "ALERT_ML_00989",
    "ALERT_ML_01013",
    "ALERT_ML_01489",
    "ALERT_ML_05151",
    "ALERT_RULE_SMURF_0017"
  ],
  "referenced_account_ids": [
    "116425-806478850",
    "117143-8064AAA20",
    "13554-810F5ED30",
    "139298-80E95D6A0",
    "14277-8067EE4E0",
    "14549-804E76DF0",
    "17863-810C289B0",
    "18067-8038A96B0",
    "228540-810E62EB0",
    "231744-80C1898B0",
    "241121-80F01B390",
    "28800-80BF6C070"
  ],
  "referenced_transaction_ids": [
    "IBM00081337",
    "IBM00099646",
    "IBM00034696",
    "IBM00073992",
    "IBM00070945",
    "IBM00016878",
    "IBM00095948",
    "IBM00034663",
    "IBM00075926",
    "IBM00087776",
    "IBM00081896",
    "IBM00045424",
    "IBM00017434"
  ],
  "requires_analyst_review": true,
  "caveats": [
    "Generated deterministically from retrieved transaction evidence.",
    "Prevalence enriched benchmark (~5.18%).",
    "Requires analyst review before taking action."
  ]
}
```

---

### 18. `GET /api/accounts/241121-80F01B390`
```json
{
  "account_id": "241121-80F01B390",
  "in_degree": 1,
  "out_degree": 1,
  "total_received_usd": 8390.2255,
  "total_sent_usd": 10627.58,
  "net_flow_usd": -2237.3544999999995,
  "transaction_count": 2,
  "active_days": 1,
  "counterparties": [
    "139298-80E95D6A0",
    "17863-810C289B0"
  ],
  "associated_alert_ids": [
    "ALERT_ML_00265",
    "ALERT_ML_05151"
  ],
  "associated_incident_ids": [
    "INC-25610"
  ],
  "is_flagged": true
}
```

---

### 19. `GET /api/accounts/241121-80F01B390/graph?hops=1&max_nodes=10`
```json
{
  "account_id": "241121-80F01B390",
  "hops": 1,
  "node_count": 3,
  "edge_count": 2,
  "nodes": [
    {
      "id": "241121-80F01B390",
      "in_degree": 1,
      "out_degree": 1,
      "total_volume": 19017.805500000002,
      "is_target": true,
      "is_flagged": true
    },
    {
      "id": "139298-80E95D6A0",
      "in_degree": 0,
      "out_degree": 1,
      "total_volume": 8390.2255,
      "is_target": false,
      "is_flagged": true
    },
    {
      "id": "17863-810C289B0",
      "in_degree": 10,
      "out_degree": 0,
      "total_volume": 91287.54,
      "is_target": false,
      "is_flagged": true
    }
  ],
  "links": [
    {
      "source": "241121-80F01B390",
      "target": "17863-810C289B0",
      "total_amount": 10627.58,
      "transaction_count": 1,
      "is_flagged": false
    },
    {
      "source": "139298-80E95D6A0",
      "target": "241121-80F01B390",
      "total_amount": 8390.2255,
      "transaction_count": 1,
      "is_flagged": false
    }
  ]
}
```

---

### 20. `GET /api/audit/logs?limit=2`
```json
[
  {
    "id": 2,
    "incident_id": "INC-25610",
    "alert_id": null,
    "action": "needs-info",
    "note": "Documented sample incident disposition requesting KYC refresh.",
    "user_id": 1,
    "user_role": "analyst",
    "analyst_id": "analyst_docs_demo",
    "timestamp": "2026-11-21T11:26:26.422262+00:00",
    "prev_hash": "df23fff0914ed798e64ac6fa9af86c4c1181e41c08b9417856c28a170958bd6b",
    "row_hash": "4e111517347b1f6f7705ace0084e565c8d0596583538ef4977f247deca14e44d"
  },
  {
    "id": 1,
    "incident_id": "INC-25610",
    "alert_id": "ALERT_ML_00265",
    "action": "escalate",
    "note": "Documented sample decision on alert for SAR review.",
    "user_id": 1,
    "user_role": "analyst",
    "analyst_id": "analyst_docs_demo",
    "timestamp": "2026-11-21T11:26:26.067557+00:00",
    "prev_hash": "0000000000000000000000000000000000000000000000000000000000000000",
    "row_hash": "df23fff0914ed798e64ac6fa9af86c4c1181e41c08b9417856c28a170958bd6b"
  }
]
```

---

### 21. `GET /api/audit/verify`
```json
{
  "is_valid": true,
  "records_evaluated": 2,
  "head_hash": "4e111517347b1f6f7705ace0084e565c8d0596583538ef4977f247deca14e44d",
  "error_message": null
}
```

---

### 22. `GET /api/model-card`
```json
{
  "model_card": {
    "name": "XGB_NoType_Seed_0",
    "path": "data/models/prism_xgb_notype_seed0.pkl",
    "description": "Operational fraud edge classifier trained and evaluated exclusively on deployment-valid 24 features (excluding entity-type indicators to eliminate look-ahead leakage). Designated as primary operational model for PRISM surveillance.",
    "reason_for_designation": "Trained and scored strictly on deployment-valid features with zero entity-type leakage. The legacy champion (prism_best_model.pkl) remains frozen as a historical reference. We record transparently that legacy-on-clean-features scored slightly higher (val AUPRC 0.3306 vs 0.3242; test 0.3534 vs 0.3473), so the choice is based on provenance, not metrics.",
    "feature_columns": [
      "log_total_amount",
      "log_avg_amount",
      "log_max_amount",
      "log_min_amount",
      "amount_cv",
      "time_span_hours",
      "night_ratio",
      "weekend_ratio",
      "txn_count",
      "sender_in_degree",
      "sender_out_degree",
      "sender_log_in_strength",
      "sender_log_out_strength",
      "receiver_in_degree",
      "receiver_out_degree",
      "receiver_log_in_strength",
      "receiver_log_out_strength",
      "same_branch",
      "in_scc_3plus",
      "channel_diversity",
      "rail_diversity",
      "high_value_rail_share",
      "upi_share",
      "near_threshold_score"
    ],
    "optimal_threshold": 0.009402848780155182,
    "sha256": "e48473fa5ca0e666a0fbe7381192b488f9da6d0305a7ff5be8ac39c8771ec9b4",
    "training_split": "70% chronological partition (Days 1\u20137, 70,000 transactions, 64,261 edges, 2,776 fraud edges)",
    "training_date": "2026-11-18",
    "validation_metrics": {
      "auprc": 0.3242,
      "roc_auc": 0.8057,
      "f2": 0.3669,
      "threshold": 0.009403
    },
    "test_metrics": {
      "model_name": "XGB_NoType_Seed_0",
      "threshold": 0.0094,
      "precision": 0.1981,
      "recall": 0.8968,
      "f1": 0.3245,
      "f2": 0.5259,
      "auprc": 0.3473,
      "roc_auc": 0.7973,
      "true_positives": 1338,
      "false_positives": 5416,
      "true_negatives": 7752,
      "false_negatives": 154,
      "total_samples": 14660,
      "fraud_prevalence": 0.1018
    }
  },
  "operational_model": {
    "name": "XGB_NoType_Seed_0",
    "threshold": 0.009403,
    "feature_count": 24,
    "validation_metrics": {
      "auprc": 0.3242,
      "roc_auc": 0.8057,
      "precision": 0.1155,
      "recall": 0.9509,
      "f1": 0.2059,
      "f2": 0.3669,
      "true_positives": 697,
      "false_positives": 5337,
      "true_negatives": 8485,
      "false_negatives": 36,
      "total_samples": 14555,
      "fraud_prevalence": 0.0491,
      "threshold": 0.009403
    },
    "test_metrics": {
      "model_name": "XGB_NoType_Seed_0",
      "threshold": 0.0094,
      "precision": 0.1981,
      "recall": 0.8968,
      "f1": 0.3245,
      "f2": 0.5259,
      "auprc": 0.3473,
      "roc_auc": 0.7973,
      "true_positives": 1338,
      "false_positives": 5416,
      "true_negatives": 7752,
      "false_negatives": 154,
      "total_samples": 14660,
      "fraud_prevalence": 0.1018,
      "false_positive_rate": 0.4113,
      "true_positive_rate": 0.8968,
      "raw_benchmark_prevalence": 0.00103,
      "illustrative_precision_at_raw_prevalence": 0.0022
    },
    "fraud_prevalence_by_split": {
      "train": {
        "fraud_prevalence": 0.0414,
        "fraud_count": 2901,
        "total_records": 70000
      },
      "val": {
        "fraud_prevalence": 0.0491,
        "fraud_count": 736,
        "total_records": 15000
      },
      "test": {
        "fraud_prevalence": 0.1027,
        "fraud_count": 1540,
        "total_records": 15000
      }
    }
  },
  "experimental_models": {
    "status": "completed",
    "timestamp": "2026-11-21T05:38:07Z",
    "operational_baseline": {
      "model": "XGBoost_NoType_Seed_0",
      "test_auprc": 0.3534,
      "source": "data/models/prism_best_model.pkl"
    },
    "models": {
      "DirectionalGraphSAGE": {
        "architecture": "DirectionalGraphSAGE (Bidirectional SAGEConv, 2 layers, 64 hidden)",
        "aggregated_metrics": {
          "validation": {
            "auprc": {
              "mean": 0.2725,
              "std": 0.0724,
              "values": [
                0.1734,
                0.3001,
                0.3441
              ]
            },
            "roc_auc": {
              "mean": 0.786,
              "std": 0.0573,
              "values": [
                0.7049,
                0.8246,
                0.8284
              ]
            },
            "precision": {
              "mean": 0.1133,
              "std": 0.0129,
              "values": [
                0.0951,
                0.1216,
                0.1231
              ]
            },
            "recall": {
              "mean": 0.6996,
              "std": 0.1228,
              "values": [
                0.5261,
                0.7926,
                0.7802
              ]
            },
            "f2": {
              "mean": 0.3433,
              "std": 0.0476,
              "values": [
                0.276,
                0.3767,
                0.3773
              ]
            }
          },
          "test": {
            "auprc": {
              "mean": 0.3905,
              "std": 0.0669,
              "values": [
                0.2983,
                0.4551,
                0.418
              ]
            },
            "roc_auc": {
              "mean": 0.8225,
              "std": 0.0366,
              "values": [
                0.7736,
                0.8617,
                0.8323
              ]
            },
            "precision": {
              "mean": 0.2206,
              "std": 0.0028,
              "values": [
                0.2244,
                0.2197,
                0.2176
              ]
            },
            "recall": {
              "mean": 0.7887,
              "std": 0.1257,
              "values": [
                0.6119,
                0.8928,
                0.8613
              ]
            },
            "f2": {
              "mean": 0.5165,
              "std": 0.0439,
              "values": [
                0.4548,
                0.5536,
                0.5411
              ]
            }
          },
          "seeds": [
            0,
            1,
            2
          ]
        },
        "runs": [
          {
            "seed": 0,
            "best_epoch": 2,
            "training_time": 11.41,
            "val_metrics": {
              "model_name": "DirectionalGraphSAGE_val_s0",
              "threshold": 0.4823,
              "precision": 0.0951,
              "recall": 0.5261,
              "f1": 0.1611,
              "f2": 0.276,
              "auprc": 0.1734,
              "roc_auc": 0.7049,
              "true_positives": 383,
              "false_positives": 3644,
              "true_negatives": 10186,
              "false_negatives": 345,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGraphSAGE_test_s0",
              "threshold": 0.4823,
              "precision": 0.2244,
              "recall": 0.6119,
              "f1": 0.3284,
              "f2": 0.4548,
              "auprc": 0.2983,
              "roc_auc": 0.7736,
              "true_positives": 913,
              "false_positives": 3156,
              "true_negatives": 10012,
              "false_negatives": 579,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgraphsage_seed0.pt"
          },
          {
            "seed": 1,
            "best_epoch": 100,
            "training_time": 69.34,
            "val_metrics": {
              "model_name": "DirectionalGraphSAGE_val_s1",
              "threshold": 0.4239,
              "precision": 0.1216,
              "recall": 0.7926,
              "f1": 0.2108,
              "f2": 0.3767,
              "auprc": 0.3001,
              "roc_auc": 0.8246,
              "true_positives": 577,
              "false_positives": 4169,
              "true_negatives": 9661,
              "false_negatives": 151,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGraphSAGE_test_s1",
              "threshold": 0.4239,
              "precision": 0.2197,
              "recall": 0.8928,
              "f1": 0.3527,
              "f2": 0.5536,
              "auprc": 0.4551,
              "roc_auc": 0.8617,
              "true_positives": 1332,
              "false_positives": 4730,
              "true_negatives": 8438,
              "false_negatives": 160,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgraphsage_seed1.pt"
          },
          {
            "seed": 2,
            "best_epoch": 100,
            "training_time": 1737.13,
            "val_metrics": {
              "model_name": "DirectionalGraphSAGE_val_s2",
              "threshold": 0.2674,
              "precision": 0.1231,
              "recall": 0.7802,
              "f1": 0.2126,
              "f2": 0.3773,
              "auprc": 0.3441,
              "roc_auc": 0.8284,
              "true_positives": 568,
              "false_positives": 4047,
              "true_negatives": 9783,
              "false_negatives": 160,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGraphSAGE_test_s2",
              "threshold": 0.2674,
              "precision": 0.2176,
              "recall": 0.8613,
              "f1": 0.3474,
              "f2": 0.5411,
              "auprc": 0.418,
              "roc_auc": 0.8323,
              "true_positives": 1285,
              "false_positives": 4620,
              "true_negatives": 8548,
              "false_negatives": 207,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgraphsage_seed2.pt"
          }
        ]
      },
      "DirectionalGAT": {
        "architecture": "DirectionalGAT (GATv2Conv, 4 heads, 2 layers, 64 hidden)",
        "aggregated_metrics": {
          "validation": {
            "auprc": {
              "mean": 0.1277,
              "std": 0.0098,
              "values": [
                0.1353,
                0.1139,
                0.1338
              ]
            },
            "roc_auc": {
              "mean": 0.7128,
              "std": 0.0041,
              "values": [
                0.7163,
                0.7151,
                0.707
              ]
            },
            "precision": {
              "mean": 0.0881,
              "std": 0.0089,
              "values": [
                0.0809,
                0.0827,
                0.1006
              ]
            },
            "recall": {
              "mean": 0.728,
              "std": 0.1024,
              "values": [
                0.7885,
                0.8118,
                0.5838
              ]
            },
            "f2": {
              "mean": 0.2927,
              "std": 0.0045,
              "values": [
                0.2867,
                0.2937,
                0.2977
              ]
            }
          },
          "test": {
            "auprc": {
              "mean": 0.191,
              "std": 0.0134,
              "values": [
                0.19,
                0.1752,
                0.2079
              ]
            },
            "roc_auc": {
              "mean": 0.7438,
              "std": 0.0178,
              "values": [
                0.7288,
                0.7338,
                0.7689
              ]
            },
            "precision": {
              "mean": 0.1743,
              "std": 0.0164,
              "values": [
                0.1615,
                0.1639,
                0.1974
              ]
            },
            "recall": {
              "mean": 0.8872,
              "std": 0.0494,
              "values": [
                0.9155,
                0.9283,
                0.8177
              ]
            },
            "f2": {
              "mean": 0.4853,
              "std": 0.0122,
              "values": [
                0.4735,
                0.4803,
                0.5022
              ]
            }
          },
          "seeds": [
            0,
            1,
            2
          ]
        },
        "runs": [
          {
            "seed": 0,
            "best_epoch": 9,
            "training_time": 31.47,
            "val_metrics": {
              "model_name": "DirectionalGAT_val_s0",
              "threshold": 0.4129,
              "precision": 0.0809,
              "recall": 0.7885,
              "f1": 0.1467,
              "f2": 0.2867,
              "auprc": 0.1353,
              "roc_auc": 0.7163,
              "true_positives": 574,
              "false_positives": 6524,
              "true_negatives": 7306,
              "false_negatives": 154,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGAT_test_s0",
              "threshold": 0.4129,
              "precision": 0.1615,
              "recall": 0.9155,
              "f1": 0.2746,
              "f2": 0.4735,
              "auprc": 0.19,
              "roc_auc": 0.7288,
              "true_positives": 1366,
              "false_positives": 7091,
              "true_negatives": 6077,
              "false_negatives": 126,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgat_seed0.pt"
          },
          {
            "seed": 1,
            "best_epoch": 6,
            "training_time": 29.13,
            "val_metrics": {
              "model_name": "DirectionalGAT_val_s1",
              "threshold": 0.4736,
              "precision": 0.0827,
              "recall": 0.8118,
              "f1": 0.1501,
              "f2": 0.2937,
              "auprc": 0.1139,
              "roc_auc": 0.7151,
              "true_positives": 591,
              "false_positives": 6557,
              "true_negatives": 7273,
              "false_negatives": 137,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGAT_test_s1",
              "threshold": 0.4736,
              "precision": 0.1639,
              "recall": 0.9283,
              "f1": 0.2786,
              "f2": 0.4803,
              "auprc": 0.1752,
              "roc_auc": 0.7338,
              "true_positives": 1385,
              "false_positives": 7064,
              "true_negatives": 6104,
              "false_negatives": 107,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgat_seed1.pt"
          },
          {
            "seed": 2,
            "best_epoch": 6,
            "training_time": 24.48,
            "val_metrics": {
              "model_name": "DirectionalGAT_val_s2",
              "threshold": 0.4715,
              "precision": 0.1006,
              "recall": 0.5838,
              "f1": 0.1716,
              "f2": 0.2977,
              "auprc": 0.1338,
              "roc_auc": 0.707,
              "true_positives": 425,
              "false_positives": 3801,
              "true_negatives": 10029,
              "false_negatives": 303,
              "total_samples": 14558,
              "fraud_prevalence": 0.05
            },
            "test_metrics": {
              "model_name": "DirectionalGAT_test_s2",
              "threshold": 0.4715,
              "precision": 0.1974,
              "recall": 0.8177,
              "f1": 0.3181,
              "f2": 0.5022,
              "auprc": 0.2079,
              "roc_auc": 0.7689,
              "true_positives": 1220,
              "false_positives": 4959,
              "true_negatives": 8209,
              "false_negatives": 272,
              "total_samples": 14660,
              "fraud_prevalence": 0.1018
            },
            "artifact_file": "gnn_ext_directionalgat_seed2.pt"
          }
        ]
      }
    },
    "best_gnn_candidate": {
      "architecture": "DirectionalGraphSAGE",
      "seed": 2,
      "val_auprc": 0.3441,
      "test_auprc": 0.418,
      "artifact_file": "gnn_ext_directionalgraphsage_seed2.pt"
    },
    "paired_bootstrap": {
      "mean_diff": 0.0648,
      "ci_95": [
        0.0436,
        0.0871
      ],
      "n_resamples": 1000,
      "ci_strictly_positive": true
    },
    "fusion_evaluation": {
      "best_blend_weight_gnn": 0.9,
      "grid_search": {
        "0.0": 0.3306,
        "0.1": 0.3353,
        "0.2": 0.3356,
        "0.3": 0.3369,
        "0.4": 0.3384,
        "0.5": 0.3406,
        "0.6": 0.3438,
        "0.7": 0.3472,
        "0.8": 0.3526,
        "0.9": 0.3575,
        "1.0": 0.3441
      },
      "xgb_val_base_auprc": 0.3306,
      "fusion_val_auprc": 0.3575,
      "val_auprc_gain": 0.0269,
      "optimal_threshold": 0.6879,
      "val_metrics": {
        "model_name": "Fusion_Val",
        "threshold": 0.6879,
        "precision": 0.1245,
        "recall": 0.7775,
        "f1": 0.2146,
        "f2": 0.3794,
        "auprc": 0.3575,
        "roc_auc": 0.8324,
        "true_positives": 566,
        "false_positives": 3981,
        "true_negatives": 9849,
        "false_negatives": 162,
        "total_samples": 14558,
        "fraud_prevalence": 0.05
      },
      "test_metrics": {
        "model_name": "Fusion_Test",
        "threshold": 0.6879,
        "precision": 0.2318,
        "recall": 0.7078,
        "f1": 0.3492,
        "f2": 0.5017,
        "auprc": 0.439,
        "roc_auc": 0.8365,
        "true_positives": 1056,
        "false_positives": 3500,
        "true_negatives": 9668,
        "false_negatives": 436,
        "total_samples": 14660,
        "fraud_prevalence": 0.1018
      },
      "bootstrap_95_ci": [
        0.0436,
        0.0871
      ],
      "recommend_adoption": true,
      "decision": "recommend fusion"
    },
    "final_decision": "recommend fusion"
  },
  "governance_limits": {
    "synthetic_benchmark": "Synthetic benchmark with artificially enriched fraud prevalence (50x uplift over IBM AML HI-Small source: original benchmark prevalence 0.103% enriched to 5.177%).",
    "base_rate_shift": "Laboratory prevalence is 5.177% overall (~50x inflation over 0.1% real-world bank streams).",
    "prevalence_dependency": "Fraud prevalence is about 4.14% in training, 4.91% in validation and 10.27% in test, so test precision looks higher than validation precision. Precision depends on prevalence and will differ on real data.",
    "uncalibrated_scores": "Scores are uncalibrated and saturate near 1.00; ordering among top scores is not meaningful.",
    "selected_threshold": "Selected threshold (tuned on validation): 0.009403",
    "cold_start_reality": "54.73% of validation and 57.66% of test nodes are unseen in training and receive zero-vector priors.",
    "shap_caveat": "SHAP feature attributions represent gradient-boosted decision tree path weights, not causal or legal evidence.",
    "regulatory_status": "Surveillance scores and cluster dossiers are decision-support outputs that strictly require human analyst verification.",
    "rule_caps": "Rule detectors are capped at 50 candidate alerts per typology.",
    "graphsage_status": "GraphSAGE is experimental and not used in operational scoring.",
    "surveillance_mode": "This is periodic batch surveillance, not pre-transaction prediction."
  }
}
```
