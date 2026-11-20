# PRISM Financial Crime Intelligence API Reference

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
| `GET` | `/api/alerts/{alert_id}` | `get_alert` | Single alert details with partition & latest decision | `test_04_alert_detail_and_404`, `test_12_audit_logs_and_alert_decision` |
| `POST` | `/api/alerts/{alert_id}/decision` | `submit_alert_decision` | Record analyst decision directly on an alert | `test_14_step0_enhancements` |
| `GET` | `/api/alerts/{alert_id}/narrative` | `get_alert_narrative` | Deterministic template evidence summary for an alert | `test_14_step0_enhancements` |
| `GET` | `/api/alerts/{alert_id}/explanation` | `get_alert_explanation` | TreeSHAP feature attributions and rule links | `test_07_alert_explanation` |
| `GET` | `/api/incidents` | `list_incidents` | Paginated clustered incidents | `test_05_incidents_list_and_detail` |
| `GET` | `/api/incidents/{incident_id}` | `get_incident` | Incident details with constituent alerts & decisions | `test_05_incidents_list_and_detail` |
| `POST` | `/api/incidents/{incident_id}/decision` | `submit_incident_decision` | Record analyst decision on an incident | `test_10_analyst_decision_audit_trail` |
| `POST` | `/api/incidents/{incident_id}/summary` | `create_incident_summary` | Request deterministic incident summary dossier | `test_09_incident_summary_evidence_grounding` |
| `GET` | `/api/incidents/{incident_id}/narrative` | `get_incident_narrative` | Deterministic evidence narrative for incident | `test_13_incident_narrative_and_disclaimer_safeguards` |
| `GET` | `/api/accounts/{account_id}` | `get_account_profile` | Account volume, degrees, & alert history | `test_06_account_profile_and_graph` |
| `GET` | `/api/accounts/{account_id}/graph` | `get_account_subgraph` | Bounded $k$-hop ego-graph neighborhood | `test_06_account_profile_and_graph` |
| `GET` | `/api/audit/logs` | `get_audit_logs` | Audit trail with `alert_id` & `incident_id` filters | `test_12_audit_logs_and_alert_decision` |
| `GET` | `/api/model-card` | `get_model_card` | Validation & test metrics, prevalence, limitations | `test_08_model_card`, `test_14_step0_enhancements` |

---

## Live Endpoint Payloads (All 16 Application Routes)

### 1. `GET /health`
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

### 2. `GET /api/summary`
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

### 3. `GET /api/alerts?page=1&limit=2&partition=test`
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Suspected (Single Window)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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
        "label": "Recurring Pattern (Serial Laundering Ring)",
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
        "label": "Investigate (Multi-Window Re-offense)",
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

### 4. `GET /api/alerts/ALERT_ML_00001`
```json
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
    "label": "Recurring Pattern (Serial Laundering Ring)",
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
}
```

---

### 5. `POST /api/alerts/ALERT_ML_00001/decision`
```json
{
  "id": 1,
  "incident_id": "INC-25493",
  "alert_id": "ALERT_ML_00001",
  "action": "escalate",
  "note": "Documented sample decision on alert for SAR review.",
  "analyst_id": "analyst_docs_demo",
  "timestamp": "2026-11-20T12:19:55.456575+00:00"
}
```

---

### 6. `GET /api/alerts/ALERT_ML_00001/narrative`
```json
{
  "incident_id": "INC-ALERT_ML_00001",
  "summary_markdown": "### Investigation Summary for Incident `INC-ALERT_ML_00001`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `1.0000`\n**Constituent Alerts (1):** `ALERT_ML_00001`\n**Associated Accounts (2):** `150240-812D22980`, `119-811C597B0`\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$63,278.65 USD** was transacted across 25 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-01 00:04:00`, with latest activity observed at `2022-09-04 18:56:00`.\n- **Corroborated Typologies:** `Circular Transaction`, `Shell Company Funnel`.\n- **Verified Transaction References (10 of 25):** `IBM00056463`, `IBM00035987`, `IBM00044839`, `IBM00012504`, `IBM00014911`, `IBM00063185`, `IBM00073641`, `IBM00050155`, `IBM00024567`, `IBM00032682`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00001"
  ],
  "referenced_account_ids": [
    "150240-812D22980",
    "119-811C597B0"
  ],
  "referenced_transaction_ids": [
    "IBM00056463",
    "IBM00035987",
    "IBM00044839",
    "IBM00012504",
    "IBM00014911",
    "IBM00063185",
    "IBM00073641",
    "IBM00050155",
    "IBM00024567",
    "IBM00032682",
    "IBM00056811",
    "IBM00045332",
    "IBM00009596",
    "IBM00048059",
    "IBM00001766",
    "IBM00089783",
    "IBM00083094",
    "IBM00006490",
    "IBM00016021",
    "IBM00037764",
    "IBM00024000",
    "IBM00081058",
    "IBM00048051",
    "IBM00031290",
    "IBM00039225"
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

### 7. `GET /api/alerts/ALERT_ML_00001/explanation`
```json
{
  "alert_id": "ALERT_ML_00001",
  "entities": [
    "150240-812D22980",
    "119-811C597B0"
  ],
  "ml_score": 1.0,
  "confidence": 100.0,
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
    "Circular Transaction",
    "Shell Company Funnel"
  ],
  "risk_narrative": "The operational XGBoost model flagged directed counterparty edge 150240-812D22980 -> 119-811C597B0 with a model score (uncalibrated) of 1.0000. Key risk drivers include elevated transaction velocity and payment channel concentration. The counterparty relationship was corroborated by rule detector(s): Circular Transaction, Shell Company Funnel.",
  "caveat": "SHAP attributions indicate predictive correlation on historical benchmark data, not causal confirmation of suspicious activity. Requires analyst review."
}
```

---

### 8. `GET /api/incidents?page=1&limit=2`
```json
{
  "total": 25683,
  "page": 1,
  "page_size": 50,
  "total_pages": 514,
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
      "incident_id": "INC-0003",
      "alert_ids": [
        "ALERT_ML_00035",
        "ALERT_ML_00040",
        "ALERT_ML_00056",
        "ALERT_ML_00062",
        "ALERT_ML_00064",
        "ALERT_ML_00092",
        "ALERT_ML_00127",
        "ALERT_ML_00153",
        "ALERT_ML_00172",
        "ALERT_ML_00270"
      ],
      "alert_count": 10,
      "entities": [
        "1024-8009FD760",
        "12735-80150CB00",
        "1362-8003A56A0",
        "1362-800463160",
        "1411-800BFED10",
        "1547-8018245C0",
        "1674-801309540",
        "21174-800776AF0",
        "3149-8013DB9A0",
        "5464-802125640"
      ],
      "entity_count": 10,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9998,
      "total_flow": 159854.28,
      "clustering_rationale": "Grouped 10 alert(s) sharing 10 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0006",
      "alert_ids": [
        "ALERT_ML_00107",
        "ALERT_ML_00214",
        "ALERT_ML_00225",
        "ALERT_ML_00245",
        "ALERT_ML_00386",
        "ALERT_RULE_CYCLE_0001",
        "ALERT_RULE_LAYER_0009"
      ],
      "alert_count": 7,
      "entities": [
        "112064-8049EE130",
        "17321-809F265F0",
        "222268-8087B9410",
        "227143-80C9CEC30",
        "5836-804853540"
      ],
      "entity_count": 5,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "Circular Transaction",
        "ML-Detected Anomaly",
        "Rapid Layering"
      ],
      "max_ml_score": 0.9993,
      "total_flow": 42633.77,
      "clustering_rationale": "Grouped 7 alert(s) sharing 5 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0011",
      "alert_ids": [
        "ALERT_ML_00339",
        "ALERT_ML_00340",
        "ALERT_ML_00344",
        "ALERT_ML_00409",
        "ALERT_ML_00569",
        "ALERT_ML_00609",
        "ALERT_ML_00656",
        "ALERT_ML_00703",
        "ALERT_ML_00863",
        "ALERT_ML_00874",
        "ALERT_ML_01068",
        "ALERT_ML_01227",
        "ALERT_ML_01241",
        "ALERT_ML_01242",
        "ALERT_ML_01358",
        "ALERT_ML_01449",
        "ALERT_ML_01506",
        "ALERT_ML_01706",
        "ALERT_ML_04899",
        "ALERT_RULE_SMURF_0024"
      ],
      "alert_count": 20,
      "entities": [
        "111425-8073E9CC0",
        "113744-810183CE0",
        "13037-802CA6580",
        "13264-80C208360",
        "1362-800410C30",
        "1522-801348970",
        "17732-805A58280",
        "19329-805A91C10",
        "214-809510B10",
        "22205-807195E30",
        "23842-8017D32A0",
        "26302-809CDB340"
      ],
      "entity_count": 12,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly",
        "Smurfing / Structuring"
      ],
      "max_ml_score": 0.9978,
      "total_flow": 161752.6,
      "clustering_rationale": "Grouped 20 alert(s) sharing 12 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0013",
      "alert_ids": [
        "ALERT_ML_01607",
        "ALERT_ML_01668",
        "ALERT_ML_01756",
        "ALERT_ML_01759",
        "ALERT_ML_01765",
        "ALERT_ML_01791",
        "ALERT_ML_01792",
        "ALERT_ML_01841",
        "ALERT_ML_01864",
        "ALERT_ML_01881",
        "ALERT_ML_01924",
        "ALERT_ML_01967"
      ],
      "alert_count": 12,
      "entities": [
        "1-800320950",
        "1132-80BEC50F0",
        "14099-803322B20",
        "14290-807CD6A10",
        "14757-805E7CD20",
        "15-803B24460",
        "15040-806D34860",
        "238845-80EACA880",
        "240243-80EB88FD0",
        "30380-80BC53290",
        "34692-80CB24CD0",
        "39678-80EEAAE70",
        "5140-8052C3ED0"
      ],
      "entity_count": 13,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9509,
      "total_flow": 100008.89,
      "clustering_rationale": "Grouped 12 alert(s) sharing 13 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0018",
      "alert_ids": [
        "ALERT_ML_02073"
      ],
      "alert_count": 1,
      "entities": [
        "31208-80C250BD0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "HIGH",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.8357,
      "total_flow": 535.96,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0021",
      "alert_ids": [
        "ALERT_ML_01451",
        "ALERT_ML_01798",
        "ALERT_ML_01868",
        "ALERT_ML_01949",
        "ALERT_ML_01977",
        "ALERT_ML_01998",
        "ALERT_ML_02125"
      ],
      "alert_count": 7,
      "entities": [
        "11296-80632ED10",
        "118202-806E22460",
        "16354-80D08E230",
        "17425-8071F9B50",
        "21-803E21640",
        "22155-808D89450",
        "2454-80B8BB1D0",
        "29814-80AEF4AC0"
      ],
      "entity_count": 8,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9692,
      "total_flow": 66522.36,
      "clustering_rationale": "Grouped 7 alert(s) sharing 8 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0025",
      "alert_ids": [
        "ALERT_ML_00208",
        "ALERT_ML_00248",
        "ALERT_ML_00385",
        "ALERT_ML_00493",
        "ALERT_ML_01034",
        "ALERT_ML_01217",
        "ALERT_ML_01338",
        "ALERT_ML_01388",
        "ALERT_ML_01453",
        "ALERT_ML_01473",
        "ALERT_ML_01648",
        "ALERT_ML_01650",
        "ALERT_ML_01669",
        "ALERT_ML_02171",
        "ALERT_ML_08575"
      ],
      "alert_count": 15,
      "entities": [
        "124331-8100B34B0",
        "143242-8108DB590",
        "17554-806B16210",
        "2053-80C27C850",
        "20822-80B136B30",
        "214100-80A8E3230",
        "21550-802B9B160",
        "22345-801DB4300",
        "29064-80A99BDA0",
        "6075-802974110"
      ],
      "entity_count": 10,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9986,
      "total_flow": 135574.13,
      "clustering_rationale": "Grouped 15 alert(s) sharing 10 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0027",
      "alert_ids": [
        "ALERT_ML_02190"
      ],
      "alert_count": 1,
      "entities": [
        "13037-801267440",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7735,
      "total_flow": 33.43,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0028",
      "alert_ids": [
        "ALERT_ML_02191"
      ],
      "alert_count": 1,
      "entities": [
        "4503-802134DE0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7718,
      "total_flow": 273.0,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0029",
      "alert_ids": [
        "ALERT_ML_02195"
      ],
      "alert_count": 1,
      "entities": [
        "23537-807240790",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7716,
      "total_flow": 6565.79,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0030",
      "alert_ids": [
        "ALERT_ML_01003",
        "ALERT_ML_01160",
        "ALERT_ML_01181",
        "ALERT_ML_01196",
        "ALERT_ML_01239",
        "ALERT_ML_01299",
        "ALERT_ML_01581",
        "ALERT_ML_01808",
        "ALERT_ML_01956",
        "ALERT_ML_02133",
        "ALERT_ML_02205"
      ],
      "alert_count": 11,
      "entities": [
        "117453-80887AC50",
        "117698-80BF3BF90",
        "1412-80E012220",
        "1522-80063CFF0",
        "15768-808242040",
        "18067-80E45CEA0",
        "20-805EBB270",
        "210319-803CC8F60",
        "232304-80D9A31F0",
        "240492-80FEF3A50",
        "25866-80E27AA10",
        "4503-80C0D5B50"
      ],
      "entity_count": 12,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.9873,
      "total_flow": 72132.16,
      "clustering_rationale": "Grouped 11 alert(s) sharing 12 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0032",
      "alert_ids": [
        "ALERT_ML_02219"
      ],
      "alert_count": 1,
      "entities": [
        "2843-8005CEB10",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7541,
      "total_flow": 9061.79,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0033",
      "alert_ids": [
        "ALERT_ML_02239"
      ],
      "alert_count": 1,
      "entities": [
        "21258-8008902F0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7442,
      "total_flow": 6519.67,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0040",
      "alert_ids": [
        "ALERT_ML_02282"
      ],
      "alert_count": 1,
      "entities": [
        "11899-806AE5E50",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7165,
      "total_flow": 11111.53,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0044",
      "alert_ids": [
        "ALERT_ML_02290"
      ],
      "alert_count": 1,
      "entities": [
        "13037-8070D6340",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.713,
      "total_flow": 10427.73,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0045",
      "alert_ids": [
        "ALERT_ML_01634",
        "ALERT_ML_01673",
        "ALERT_ML_01836",
        "ALERT_ML_02192",
        "ALERT_ML_02211",
        "ALERT_ML_02295",
        "ALERT_RULE_LAYER_0002",
        "ALERT_RULE_LAYER_0003",
        "ALERT_RULE_LAYER_0004"
      ],
      "alert_count": 9,
      "entities": [
        "117143-806ED9F10",
        "12979-80D9A9270",
        "140257-80F0169B0",
        "24941-809DC9020",
        "27-80C771F80"
      ],
      "entity_count": 5,
      "worst_severity": "CRITICAL",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly",
        "Rapid Layering"
      ],
      "max_ml_score": 0.9484,
      "total_flow": 92310.39,
      "clustering_rationale": "Grouped 9 alert(s) sharing 5 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0046",
      "alert_ids": [
        "ALERT_ML_02300"
      ],
      "alert_count": 1,
      "entities": [
        "4242-801A37630",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.708,
      "total_flow": 10752.78,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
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
      "incident_id": "INC-0049",
      "alert_ids": [
        "ALERT_ML_02234",
        "ALERT_ML_02309"
      ],
      "alert_count": 2,
      "entities": [
        "128737-80AD1F390",
        "238190-80E4FDA80",
        "3420-80292C690"
      ],
      "entity_count": 3,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.7464,
      "total_flow": 24340.98,
      "clustering_rationale": "Grouped 2 alert(s) sharing 3 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    },
    {
      "incident_id": "INC-0050",
      "alert_ids": [
        "ALERT_ML_02310"
      ],
      "alert_count": 1,
      "entities": [
        "11471-800FA28B0",
        "70-100428660"
      ],
      "entity_count": 2,
      "worst_severity": "MEDIUM",
      "primary_pattern": "ML-Detected Anomaly",
      "patterns": [
        "ML-Detected Anomaly"
      ],
      "max_ml_score": 0.6994,
      "total_flow": 5352.94,
      "clustering_rationale": "Grouped 1 alert(s) sharing 2 counterparty account(s).",
      "decisions": [],
      "partitions": [
        "train"
      ],
      "out_of_sample_alert_count": 0
    }
  ]
}
```

---

### 9. `GET /api/incidents/INC-0001`
```json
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
}
```

---

### 10. `POST /api/incidents/INC-0001/decision`
```json
{
  "id": 2,
  "incident_id": "INC-0001",
  "alert_id": null,
  "action": "needs-info",
  "note": "Documented sample incident disposition requesting KYC refresh.",
  "analyst_id": "analyst_docs_demo",
  "timestamp": "2026-11-20T12:19:55.528058+00:00"
}
```

---

### 11. `POST /api/incidents/INC-0001/summary`
```json
{
  "incident_id": "INC-0001",
  "summary_markdown": "### Investigation Summary for Incident `INC-0001`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9995`\n**Constituent Alerts (4):** `ALERT_ML_00072`, `ALERT_ML_00123`, `ALERT_ML_00131`, `ALERT_ML_00159`\n**Associated Accounts (4):** `123288-80C3B54A0`, `239453-80E57ABE0`, `25637-808FC9C70`, `2843-80FBDD530`\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$60,784.36 USD** was transacted across 6 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-07 03:44:00`, with latest activity observed at `2022-09-10 22:20:00`.\n- **Corroborated Typologies:** None (ML statistical anomaly only).\n- **Verified Transaction References (6 of 6):** `IBM00078706`, `IBM00015906`, `IBM00016961`, `IBM00043121`, `IBM00044527`, `IBM00036212`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00072",
    "ALERT_ML_00123",
    "ALERT_ML_00131",
    "ALERT_ML_00159"
  ],
  "referenced_account_ids": [
    "123288-80C3B54A0",
    "239453-80E57ABE0",
    "25637-808FC9C70",
    "2843-80FBDD530"
  ],
  "referenced_transaction_ids": [
    "IBM00078706",
    "IBM00015906",
    "IBM00016961",
    "IBM00043121",
    "IBM00044527",
    "IBM00036212"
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

### 12. `GET /api/incidents/INC-0001/narrative`
```json
{
  "incident_id": "INC-0001",
  "summary_markdown": "### Investigation Summary for Incident `INC-0001`\n\n**Incident Severity:** `CRITICAL` | **Primary Pattern:** `ML-Detected Anomaly` | **Max ML Risk Score:** `0.9995`\n**Constituent Alerts (4):** `ALERT_ML_00072`, `ALERT_ML_00123`, `ALERT_ML_00131`, `ALERT_ML_00159`\n**Associated Accounts (4):** `123288-80C3B54A0`, `239453-80E57ABE0`, `25637-808FC9C70`, `2843-80FBDD530`\n\n#### 1. Investigative Evidence & Activity Scope\n- **Total Flow Volume:** Approximately **$60,784.36 USD** was transacted across 6 transaction(s).\n- **Observation Window:** Earliest recorded activity began at `2022-09-07 03:44:00`, with latest activity observed at `2022-09-10 22:20:00`.\n- **Corroborated Typologies:** None (ML statistical anomaly only).\n- **Verified Transaction References (6 of 6):** `IBM00078706`, `IBM00015906`, `IBM00016961`, `IBM00043121`, `IBM00044527`, `IBM00036212`\n\n#### 2. Key Statistical Drivers (TreeSHAP & Graph Topology)\n- **High Outgoing Velocity:** Elevated out-strength relative to historical peer baselines.\n- **Counterparty Concentration:** Transactions focused along specific high-risk directed counterparty edges.\n- **Payment Channel Dynamics:** Transactions routed via automated payment rails with atypical temporal frequencies.\n\n#### 3. Methodological Caveats & Governance Safeguards\n- This summary was generated deterministically from laboratory benchmark transactions and edge risk classifications.\n- **Evidentiary Standard**: Risk scoring indicates topological anomaly and typology matching; it does not constitute legal verification of suspicious activity.\n- **Prevalence Note**: Evaluated on an enriched benchmark with a ~5.18% base rate (50x base-rate inflation over raw payment streams).\n\n> **MANDATORY NOTICE:** This case dossier **requires analyst review** prior to any regulatory filing, SAR submission, or account restriction.",
  "referenced_alert_ids": [
    "ALERT_ML_00072",
    "ALERT_ML_00123",
    "ALERT_ML_00131",
    "ALERT_ML_00159"
  ],
  "referenced_account_ids": [
    "123288-80C3B54A0",
    "239453-80E57ABE0",
    "25637-808FC9C70",
    "2843-80FBDD530"
  ],
  "referenced_transaction_ids": [
    "IBM00078706",
    "IBM00015906",
    "IBM00016961",
    "IBM00043121",
    "IBM00044527",
    "IBM00036212"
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

### 13. `GET /api/accounts/150240-812D22980`
```json
{
  "account_id": "150240-812D22980",
  "in_degree": 5,
  "out_degree": 4,
  "total_received_usd": 38803235.5484,
  "total_sent_usd": 277757.9794,
  "net_flow_usd": 38525477.569,
  "transaction_count": 39,
  "active_days": 1,
  "counterparties": [
    "119-811C597B0",
    "150240-812D22980",
    "222-811B83280",
    "48211-811EC3910",
    "48309-811C599A0"
  ],
  "associated_alert_ids": [
    "ALERT_ML_00001",
    "ALERT_ML_00005",
    "ALERT_ML_00010",
    "ALERT_ML_00025",
    "ALERT_ML_00048",
    "ALERT_ML_00053",
    "ALERT_ML_00437",
    "ALERT_ML_00437",
    "ALERT_ML_27601",
    "ALERT_RULE_CYCLE_0003"
  ],
  "associated_incident_ids": [
    "INC-25493"
  ],
  "is_flagged": true
}
```

---

### 14. `GET /api/accounts/150240-812D22980/graph?hops=1&max_nodes=10`
```json
{
  "account_id": "150240-812D22980",
  "hops": 1,
  "node_count": 5,
  "edge_count": 16,
  "nodes": [
    {
      "id": "48211-811EC3910",
      "in_degree": 0,
      "out_degree": 2,
      "total_volume": 66.6729,
      "is_target": false,
      "is_flagged": true
    },
    {
      "id": "150240-812D22980",
      "in_degree": 5,
      "out_degree": 4,
      "total_volume": 39080993.5278,
      "is_target": true,
      "is_flagged": true
    },
    {
      "id": "119-811C597B0",
      "in_degree": 4,
      "out_degree": 4,
      "total_volume": 20312574.5506,
      "is_target": false,
      "is_flagged": true
    },
    {
      "id": "222-811B83280",
      "in_degree": 4,
      "out_degree": 5,
      "total_volume": 349763.7275,
      "is_target": false,
      "is_flagged": true
    },
    {
      "id": "48309-811C599A0",
      "in_degree": 5,
      "out_degree": 4,
      "total_volume": 51618822.6052,
      "is_target": false,
      "is_flagged": true
    }
  ],
  "links": [
    {
      "source": "48211-811EC3910",
      "target": "150240-812D22980",
      "total_amount": 41.4774,
      "transaction_count": 1,
      "is_flagged": false
    },
    {
      "source": "150240-812D22980",
      "target": "119-811C597B0",
      "total_amount": 63278.652200000004,
      "transaction_count": 7,
      "is_flagged": false
    },
    {
      "source": "150240-812D22980",
      "target": "150240-812D22980",
      "total_amount": 19079.2437,
      "transaction_count": 1,
      "is_flagged": false
    },
    {
      "source": "150240-812D22980",
      "target": "222-811B83280",
      "total_amount": 78503.556,
      "transaction_count": 7,
      "is_flagged": false
    },
    {
      "source": "150240-812D22980",
      "target": "48309-811C599A0",
      "total_amount": 116896.5275,
      "transaction_count": 10,
      "is_flagged": false
    },
    {
      "source": "119-811C597B0",
      "target": "119-811C597B0",
      "total_amount": 3762518.7099,
      "transaction_count": 1,
      "is_flagged": false
    },
    {
      "source": "119-811C597B0",
      "target": "150240-812D22980",
      "total_amount": 30525.5774,
      "transaction_count": 3,
      "is_flagged": false
    },
    {
      "source": "119-811C597B0",
      "target": "222-811B83280",
      "total_amount": 44945.9668,
      "transaction_count": 7,
      "is_flagged": false
    },
    {
      "source": "119-811C597B0",
      "target": "48309-811C599A0",
      "total_amount": 6853390.9816000005,
      "transaction_count": 10,
      "is_flagged": false
    },
    {
      "source": "222-811B83280",
      "target": "119-811C597B0",
      "total_amount": 59987.695,
      "transaction_count": 5,
      "is_flagged": false
    },
    {
      "source": "222-811B83280",
      "target": "150240-812D22980",
      "total_amount": 45472.1015,
      "transaction_count": 5,
      "is_flagged": false
    },
    {
      "source": "222-811B83280",
      "target": "48309-811C599A0",
      "total_amount": 76557.95479999999,
      "transaction_count": 7,
      "is_flagged": false
    },
    {
      "source": "48309-811C599A0",
      "target": "119-811C597B0",
      "total_amount": 5735408.2578,
      "transaction_count": 10,
      "is_flagged": false
    },
    {
      "source": "48309-811C599A0",
      "target": "150240-812D22980",
      "total_amount": 38708117.148399994,
      "transaction_count": 4,
      "is_flagged": false
    },
    {
      "source": "48309-811C599A0",
      "target": "222-811B83280",
      "total_amount": 23950.805,
      "transaction_count": 3,
      "is_flagged": false
    },
    {
      "source": "48309-811C599A0",
      "target": "48309-811C599A0",
      "total_amount": 52114.2305,
      "transaction_count": 4,
      "is_flagged": false
    }
  ]
}
```

---

### 15. `GET /api/audit/logs?limit=2`
```json
[
  {
    "id": 2,
    "incident_id": "INC-0001",
    "alert_id": null,
    "action": "needs-info",
    "note": "Documented sample incident disposition requesting KYC refresh.",
    "analyst_id": "analyst_docs_demo",
    "timestamp": "2026-11-20T12:19:55.528058+00:00"
  },
  {
    "id": 1,
    "incident_id": "INC-25493",
    "alert_id": "ALERT_ML_00001",
    "action": "escalate",
    "note": "Documented sample decision on alert for SAR review.",
    "analyst_id": "analyst_docs_demo",
    "timestamp": "2026-11-20T12:19:55.456575+00:00"
  }
]
```

---

### 16. `GET /api/model-card`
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
