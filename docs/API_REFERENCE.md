# PRISM Financial Crime Intelligence API Reference

**Service Version:** `0.1.0`  
**Base URL:** `http://localhost:8000`  
**Specification:** OpenAPI 3.1.0  
**Authentication:** Open local development (analyst review context)  
**CORS Policy:** Whitelisted to `http://localhost:5173` (configurable via `PRISM_CORS_ORIGINS`)

---

## Complete Route Table (16 Routes)

| HTTP Method | Path | Route Handler | Description | Test Coverage |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | `get_health` | Service health & model status | `test_01_health_endpoint` |
| `GET` | `/api/summary` | `get_surveillance_summary` | Macro metrics, typology caps, partition counts | `test_02_summary_endpoint`, `test_14_step0_enhancements` |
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

## Selected Real Payload Examples

### 1. `GET /api/summary`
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
  "typology_details": [
    {"name": "Circular Transaction", "alerts": 50, "candidates_before_cap": 50, "cap": 50, "detail_badge": "50 emitted (cap: 50); 183 cycles examined (63 rejected by CV > 0.50); 118,629 SCCs excluded by size bound"},
    {"name": "Rapid Layering", "alerts": 18, "candidates_before_cap": 18, "cap": 50, "detail_badge": "18 emitted; inspected the first 500 of 24,336 eligible nodes (graph order)"},
    {"name": "Smurfing / Structuring", "alerts": 24, "candidates_before_cap": 24, "cap": 50, "detail_badge": "all 24 found emitted (search: full graph, uncapped)"},
    {"name": "Shell Company Funnel", "alerts": 50, "candidates_before_cap": 57, "cap": 50, "detail_badge": "50 emitted (cap: 50); 57 qualified from 274 candidates (in-deg >= 3, out-deg >= 1)"},
    {"name": "Dormant Activation", "alerts": 50, "candidates_before_cap": 796, "cap": 50, "detail_badge": "50 emitted (cap: 50); 796 qualified from 1,557 accounts with >= 7-day dormancy"}
  ],
  "partition_summary": {
    "train": 25212,
    "val": 6246,
    "test": 7578
  },
  "total_incidents": 25683,
  "total_alert_volume": 49759858760.10,
  "out_of_sample_alert_volume": 5441915003.89,
  "partition_volume_summary": {
    "train": {
      "total_volume": 50204977432.86,
      "distinct_alerted_volume": 44317943756.21,
      "alerted_share_pct": 88.27
    },
    "val": {
      "total_volume": 2576172647.33,
      "distinct_alerted_volume": 1789108349.08,
      "alerted_share_pct": 69.45
    },
    "test": {
      "total_volume": 4158215218.33,
      "distinct_alerted_volume": 3652806654.81,
      "alerted_share_pct": 87.85
    },
    "out_of_sample": {
      "total_volume": 6734387865.66,
      "distinct_alerted_volume": 5441915003.89,
      "alerted_share_pct": 80.81
    }
  },
  "model_info": {
    "model_name": "XGB_NoType_Seed_0",
    "optimal_threshold": 0.0094
  },
  "last_generated_timestamp": "2026-11-18T18:32:00Z"
}
```

### 2. `GET /api/model-card`
```json
{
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
      "fraud_prevalence": 0.0491
    },
    "test_metrics": {
      "auprc": 0.3473,
      "roc_auc": 0.7973,
      "precision": 0.1981,
      "recall": 0.8968,
      "f1": 0.3245,
      "f2": 0.5259,
      "true_positives": 1338,
      "false_positives": 5416,
      "true_negatives": 7752,
      "false_negatives": 154,
      "total_samples": 14660,
      "fraud_prevalence": 0.1018
    },
    "fraud_prevalence_by_split": {
      "train": {"fraud_prevalence": 0.0414, "fraud_count": 2901, "total_records": 70000},
      "val": {"fraud_prevalence": 0.0491, "fraud_count": 736, "total_records": 15000},
      "test": {"fraud_prevalence": 0.1027, "fraud_count": 1540, "total_records": 15000}
    }
  },
  "governance_limits": {
    "synthetic_benchmark": "Trained on IBM AML benchmark derived from HI-Small (100,000 transactions).",
    "base_rate_shift": "Laboratory prevalence is 5.177% overall (~50x inflation over 0.1% real-world bank streams).",
    "prevalence_dependency": "Fraud prevalence is about 4% in training, 5% in validation and 10% in test, so test precision looks higher than validation precision. Precision depends on prevalence and will differ on real data.",
    "rule_caps": "Rule detectors are capped at 50 candidate alerts per typology.",
    "graphsage_status": "GraphSAGE is experimental and not used in operational scoring.",
    "surveillance_mode": "This is periodic batch surveillance, not pre-transaction prediction."
  }
}
```
