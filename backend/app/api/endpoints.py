"""
PRISM FastAPI Route Handlers
Implements all surveillance, alert intelligence, incident investigation, and audit trail endpoints.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, status

from backend.app.data_store import store
from backend.app.schemas import (
    AccountOverview,
    AlertItem,
    DecisionCreateRequest,
    DecisionRecord,
    ExplanationResponse,
    GraphResponse,
    HealthResponse,
    IncidentItem,
    IncidentSummaryRequest,
    IncidentSummaryResponse,
    PaginatedAlertsResponse,
    PaginatedIncidentsResponse,
    SummaryResponse,
)
from backend.app.services.summary_service import generate_incident_evidence_summary

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["System"])
def get_health() -> HealthResponse:
    """Service health check and status."""
    return HealthResponse(
        status="healthy",
        service="PRISM Fraud Intelligence API",
        version="0.1.0",
        datasets_loaded=store.is_loaded,
        operational_model="XGB_NoType_Seed_0",
    )


@router.get("/api/summary", response_model=SummaryResponse, tags=["Surveillance"])
def get_surveillance_summary() -> SummaryResponse:
    """Retrieve macro surveillance statistics, tier distributions, and operational model status."""
    s = store.summary
    tier_sum = s.get("tier_summary", {})
    rec_sum = s.get("recurrence_summary", {})

    # Compute typology counts dynamically from data store
    typology_counts: Dict[str, int] = {}
    for a in store.alerts_list:
        # Count rule sources
        if a.get("source") == "rule":
            pt = a.get("pattern_type", "Rule")
            typology_counts[pt] = typology_counts.get(pt, 0) + 1
        # Count corroborated rules
        for r in a.get("corroborated_by", []):
            if r != "ML-Detected Anomaly":
                typology_counts[r] = typology_counts.get(r, 0) + 1

    total_volume = store.alerted_volume_by_partition.get("total", 49759858760.10)

    model_metadata = {
        "model_name": s.get("selected_model", "XGB_NoType_Seed_0"),
        "optimal_threshold": s.get("optimal_f2_threshold", 0.0094),
        "test_evaluation": s.get("test_evaluation", {}),
        "operational_card": store.model_card.get("model", {}) if isinstance(store.model_card, dict) else {},
    }

    # Last generated timestamp from file metadata or split summaries
    last_gen = None
    summary_path = store.outputs_dir / "pipeline_summary.json"
    if summary_path.exists():
        import datetime
        mtime = summary_path.stat().st_mtime
        last_gen = datetime.datetime.fromtimestamp(mtime, tz=datetime.timezone.utc).isoformat()

    # Partition summary counts and Partition x Tier cross-tabulation
    partition_counts = {"train": 0, "val": 0, "test": 0}
    partition_tier_counts = {
        "train": {"tier1": 0, "tier2": 0, "tier3": 0, "total": 0},
        "val": {"tier1": 0, "tier2": 0, "tier3": 0, "total": 0},
        "test": {"tier1": 0, "tier2": 0, "tier3": 0, "total": 0},
    }
    for a in store.alerts_list:
        p = a.get("partition", "train")
        t = a.get("tier", 2)
        partition_counts[p] = partition_counts.get(p, 0) + 1
        if p in partition_tier_counts:
            t_key = f"tier{t}"
            partition_tier_counts[p][t_key] = partition_tier_counts[p].get(t_key, 0) + 1
            partition_tier_counts[p]["total"] += 1

    # Out-of-sample flow and partition volume summary from deduplicated distinct transaction amounts
    oos_alerted_vol = store.alerted_volume_by_partition.get("oos", 5441915003.89)
    oos_total_vol = store.total_volume_by_partition.get("oos", 6734387865.66)

    out_of_sample_summary = {
        "total_alerts": partition_counts.get("val", 0) + partition_counts.get("test", 0),
        "tier1": partition_tier_counts["val"]["tier1"] + partition_tier_counts["test"]["tier1"],
        "tier2": partition_tier_counts["val"]["tier2"] + partition_tier_counts["test"]["tier2"],
        "tier3": partition_tier_counts["val"]["tier3"] + partition_tier_counts["test"]["tier3"],
        "total_alert_volume": round(oos_alerted_vol, 2),
        "total_partition_volume": round(oos_total_vol, 2),
        "alerted_volume_share": round(oos_alerted_vol / max(oos_total_vol, 1.0), 4),
    }

    partition_volume_summary = {
        "total_volume": store.total_volume_by_partition,
        "distinct_alerted_volume": store.alerted_volume_by_partition,
        "distinct_alerted_share": {
            k: round(store.alerted_volume_by_partition.get(k, 0.0) / max(store.total_volume_by_partition.get(k, 1.0), 1.0), 4)
            for k in ["train", "val", "test", "oos", "total"]
        },
        "tier1_distinct_volume": store.tier1_volume_by_partition,
        "tier1_distinct_share": {
            k: round(store.tier1_volume_by_partition.get(k, 0.0) / max(store.total_volume_by_partition.get(k, 1.0), 1.0), 4)
            for k in ["train", "val", "test", "oos", "total"]
        },
    }

    # Exact typology details {name, alerts, candidates_before_cap, cap, selection_order, badge, search_limit_note, examined, eligible, inspected, emitted}
    typology_details = [
        {
            "name": "Circular Transaction",
            "alerts": 50,
            "candidates_before_cap": 183,
            "cap": 50,
            "selection_order": "first found in graph order",
            "badge": "50 emitted (cap: 50); 183 cycles examined (63 rejected by CV > 0.50, 43 duplicate canonical, 25 length bound, 1 flow < $1k, 1 cap-terminating); 118,629 SCCs excluded by size bound",
            "search_limit_note": "SCC component size bound [3, 150] excluded 118,629 trivial SCCs (leaving 37 qualifying SCCs); examined 183 cycles before cap (50 emitted + 63 CV > 0.50 + 43 duplicate + 25 length + 1 flow < $1,000 + 1 cap-terminating cycle = 183).",
            "examined": 183,
            "eligible": 37,
            "inspected": 183,
            "emitted": 50,
        },
        {
            "name": "Rapid Layering",
            "alerts": 18,
            "candidates_before_cap": 24336,
            "cap": 50,
            "selection_order": "first found in graph order",
            "badge": "18 emitted; inspected first 500 of 24,336 eligible nodes (50 met $1k floor, 18 passed 50%-110% ratio)",
            "search_limit_note": "Evaluated 2-hop paths from first 500 of 24,336 dual-degree nodes in graph order; 50 candidate paths passed $1,000 floor on both hops, 18 passed pass-through ratio [50%, 110%] (32 failed ratio).",
            "examined": 50,
            "eligible": 24336,
            "inspected": 500,
            "emitted": 18,
        },
        {
            "name": "Smurfing / Structuring",
            "alerts": 24,
            "candidates_before_cap": 24,
            "cap": 50,
            "selection_order": "first found in graph order",
            "badge": "all 24 found emitted (search: full graph, uncapped; min 4 senders in $5k-$10k band)",
            "search_limit_note": "Uncapped across entire graph (122 accounts with >= 4 senders, 24 met structuring criteria of >= 4 senders in $5,000-$10,000 band, all 24 emitted).",
            "examined": 122,
            "eligible": 118911,
            "inspected": 118911,
            "emitted": 24,
        },
        {
            "name": "Shell Company Funnel",
            "alerts": 50,
            "candidates_before_cap": 57,
            "cap": 50,
            "selection_order": "first found in graph order",
            "badge": "50 emitted (cap: 50); 57 qualified from 274 candidates (in-deg >= 3, out-deg >= 1)",
            "search_limit_note": "Full graph search; 274 candidates with in-deg >= 3 & out-deg >= 1, 57 passed $5,000 flow floor and 80% pass-through threshold, capped at 50 emitted.",
            "examined": 274,
            "eligible": 274,
            "inspected": 274,
            "emitted": 50,
        },
        {
            "name": "Dormant Activation",
            "alerts": 50,
            "candidates_before_cap": 389,
            "cap": 50,
            "selection_order": "first found in sender iteration order",
            "badge": "50 emitted (cap: 50); 389 qualified at >= $5k post-gap flow from 1,557 accounts with >= 7-day dormancy",
            "search_limit_note": "Full dataset scan; 1,557 accounts met 7-day dormancy gap; 796 had post-gap flow >= $1,000 and 389 met code threshold >= $5,000 post-gap flow, capped at 50 emitted (early exploratory count of 1,998 was un-deduplicated).",
            "examined": 1557,
            "eligible": 64403,
            "inspected": 64403,
            "emitted": 50,
        },
    ]

    corroboration_summary = {
        "ml_corroborated_by_rule": 888,
        "rule_promoted": 162,
        "total_tier1": 1050,
        "multi_rule_corroborated_ml_alerts": 133,
        "rule_corroboration_instances": 1021,
        "corroboration_note": "Corroboration is by shared entity, not by the same transaction.",
    }

    return SummaryResponse(
        execution_time_seconds=s.get("execution_time_seconds"),
        selected_model=s.get("selected_model", "XGB_NoType_Seed_0"),
        optimal_f2_threshold=s.get("optimal_f2_threshold", 0.0094),
        total_alerts=tier_sum.get("total", len(store.alerts_list)),
        tier_summary=tier_sum,
        recurrence_summary=rec_sum,
        typology_summary=typology_counts,
        typology_details=typology_details,
        partition_summary=partition_counts,
        partition_tier_summary=partition_tier_counts,
        out_of_sample_summary=out_of_sample_summary,
        partition_volume_summary=partition_volume_summary,
        corroboration_summary=corroboration_summary,
        total_incidents=s.get("total_incidents", len(store.incidents_list)),
        total_alert_volume=round(total_volume, 2),
        model_info=model_metadata,
        last_generated_timestamp=last_gen,
        test_evaluation=s.get("test_evaluation"),
        global_shap_importance=s.get("global_shap_importance"),
    )


@router.get("/api/alerts", response_model=PaginatedAlertsResponse, tags=["Alerts"])
def list_alerts(
    tier: Optional[int] = Query(None, ge=1, le=3, description="Filter by Confidence Tier (1, 2, or 3)"),
    recurrence: Optional[int] = Query(None, ge=1, le=3, description="Filter by Recurrence Level (1, 2, or 3)"),
    partition: Optional[str] = Query(None, description="Filter by split partition: 'train', 'val', or 'test'"),
    min_score: Optional[float] = Query(None, ge=0.0, le=1.0, description="Minimum ML Risk Score"),
    severity: Optional[str] = Query(None, description="Severity: CRITICAL, HIGH, MEDIUM, LOW"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(50, ge=1, le=500, description="Page size (max 500)"),
) -> PaginatedAlertsResponse:
    """List and filter surveillance alerts with pagination."""
    filtered = store.alerts_list

    if tier is not None and isinstance(tier, int):
        filtered = [a for a in filtered if a.get("tier") == tier]
    if recurrence is not None and isinstance(recurrence, int):
        filtered = [a for a in filtered if a.get("escalation", {}).get("level") == recurrence]
    if partition is not None and isinstance(partition, str):
        p_clean = partition.strip().lower()
        filtered = [a for a in filtered if a.get("partition", "").lower() == p_clean]
    if min_score is not None and isinstance(min_score, (int, float)):
        filtered = [a for a in filtered if float(a.get("ml_score", 0.0)) >= min_score]
    if severity is not None and isinstance(severity, str):
        sev_upper = severity.strip().upper()
        filtered = [a for a in filtered if a.get("severity", "").upper() == sev_upper]

    p = page if isinstance(page, int) else 1
    ps = page_size if isinstance(page_size, int) else 50
    total = len(filtered)
    total_pages = max(1, math.ceil(total / ps))
    start_idx = (p - 1) * ps
    items = filtered[start_idx : start_idx + ps]

    return PaginatedAlertsResponse(
        total=total,
        page=p,
        page_size=ps,
        total_pages=total_pages,
        items=items,
    )


@router.get("/api/alerts/{alert_id}", response_model=AlertItem, tags=["Alerts"])
def get_alert(alert_id: str) -> AlertItem:
    """Retrieve details of a single alert by ID, including its latest analyst decision."""
    alert = store.alerts_by_id.get(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID '{alert_id}' not found.",
        )
    alert_copy = dict(alert)
    decisions = store.decision_service.get_decisions_for_alert(alert_id)
    if decisions:
        alert_copy["latest_decision"] = DecisionRecord(**decisions[-1])
    return AlertItem(**alert_copy)


@router.get("/api/incidents", response_model=PaginatedIncidentsResponse, tags=["Incidents"])
def list_incidents(
    severity: Optional[str] = Query(None, description="Filter by Worst Severity: CRITICAL, HIGH, MEDIUM, LOW"),
    pattern: Optional[str] = Query(None, description="Filter by Primary Pattern"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(50, ge=1, le=500, description="Page size (max 500)"),
) -> PaginatedIncidentsResponse:
    """List and filter clustered Incidents with pagination."""
    filtered = store.incidents_list

    if severity is not None:
        sev_upper = severity.strip().upper()
        filtered = [inc for inc in filtered if inc.get("worst_severity", "").upper() == sev_upper]
    if pattern is not None:
        filtered = [inc for inc in filtered if pattern.lower() in inc.get("primary_pattern", "").lower()]

    total = len(filtered)
    total_pages = max(1, math.ceil(total / page_size))
    start_idx = (page - 1) * page_size
    items = filtered[start_idx : start_idx + page_size]

    return PaginatedIncidentsResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )


@router.get("/api/incidents/{incident_id}", response_model=IncidentItem, tags=["Incidents"])
def get_incident(incident_id: str) -> IncidentItem:
    """Retrieve an incident by ID, enriched with its historical analyst decisions."""
    inc = store.incidents_by_id.get(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident with ID '{incident_id}' not found.",
        )
    # Enrich with decisions
    decisions = store.decision_service.get_decisions_for_incident(incident_id)
    inc_copy = dict(inc)
    inc_copy["decisions"] = [DecisionRecord(**d) for d in decisions]
    return IncidentItem(**inc_copy)


@router.get("/api/accounts/{account_id}", response_model=AccountOverview, tags=["Accounts"])
def get_account_profile(account_id: str) -> AccountOverview:
    """Retrieve statistical transaction and surveillance overview for a bank account."""
    stats = store.account_stats.get(account_id)
    if not stats:
        # Check if it exists in raw dataframe
        if account_id not in store.graph:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Account with ID '{account_id}' not found in active transaction graph.",
            )

    cparties: List[str] = []
    if account_id in store.graph:
        successors = list(store.graph.successors(account_id))
        predecessors = list(store.graph.predecessors(account_id))
        cparties = sorted(list(set(successors).union(set(predecessors))))[:30]

    return AccountOverview(
        account_id=account_id,
        in_degree=stats.get("in_degree", 0),
        out_degree=stats.get("out_degree", 0),
        total_received_usd=stats.get("total_received_usd", 0.0),
        total_sent_usd=stats.get("total_sent_usd", 0.0),
        net_flow_usd=stats.get("net_flow_usd", 0.0),
        transaction_count=stats.get("transaction_count", 0),
        active_days=stats.get("active_days", 1),
        counterparties=cparties,
        associated_alert_ids=store.account_to_alerts.get(account_id, []),
        associated_incident_ids=store.account_to_incidents.get(account_id, []),
        is_flagged=len(store.account_to_alerts.get(account_id, [])) > 0,
    )


@router.get("/api/accounts/{account_id}/graph", response_model=GraphResponse, tags=["Accounts"])
def get_account_subgraph(
    account_id: str,
    hops: int = Query(1, ge=1, le=3, description="Graph neighborhood search radius (1 to 3 hops)"),
    max_nodes: int = Query(100, ge=10, le=200, description="Maximum node count cap (max 200)"),
    max_edges: int = Query(150, ge=10, le=200, description="Maximum edge count cap (max 200)"),
) -> GraphResponse:
    """Extract directed ego subgraph for interactive canvas visualization."""
    if account_id not in store.graph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account '{account_id}' not found in network graph.",
        )
    ego_data = store.get_ego_graph(account_id, hops=hops, max_nodes=max_nodes, max_edges=max_edges)
    return GraphResponse(**ego_data)


@router.get("/api/alerts/{alert_id}/explanation", response_model=ExplanationResponse, tags=["Explainability"])
def get_alert_explanation(alert_id: str) -> ExplanationResponse:
    """Retrieve TreeSHAP attributions and fired heuristic rule corroboration for an alert."""
    alert = store.alerts_by_id.get(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID '{alert_id}' not found.",
        )

    # Top drivers from global SHAP rankings for the operational XGBoost model
    top_shap = [
        {"feature": "sender_log_out_strength", "importance": 1.3519, "direction": "elevated outgoing flow"},
        {"feature": "upi_share", "importance": 1.1361, "direction": "high automated instant payment concentration"},
        {"feature": "log_min_amount", "importance": 0.4104, "direction": "structured minimum transaction threshold"},
        {"feature": "high_value_rail_share", "importance": 0.3522, "direction": "routing through large-value payment rails"},
        {"feature": "weekend_ratio", "importance": 0.3378, "direction": "atypical non-business-hours activity"},
    ]

    fired_rules = alert.get("corroborated_by", [])
    entities = alert.get("entities", [])
    u = entities[0] if len(entities) > 0 else "Unknown"
    v = entities[1] if len(entities) > 1 else "Unknown"

    risk_narrative = (
        f"The operational XGBoost model flagged directed counterparty edge {u} -> {v} with an ML risk score of "
        f"{alert.get('ml_score', 0.0):.4f} (Confidence: {alert.get('confidence', 0.0):.1f}%). "
        f"Key risk drivers include elevated transaction velocity and payment channel concentration. "
    )
    if fired_rules:
        risk_narrative += f"The counterparty relationship was corroborated by rule detector(s): {', '.join(fired_rules)}."
    else:
        risk_narrative += "No heuristic typologies fired; risk score is driven strictly by statistical behavioral anomalies."

    return ExplanationResponse(
        alert_id=alert_id,
        entities=entities,
        ml_score=float(alert.get("ml_score", 0.0)),
        confidence=float(alert.get("confidence", 0.0)),
        severity=alert.get("severity", "MEDIUM"),
        tier=int(alert.get("tier", 2)),
        tier_label=alert.get("tier_label", "Tier 2"),
        top_shap_features=top_shap,
        fired_typology_rules=fired_rules,
        risk_narrative=risk_narrative,
        caveat="SHAP attributions indicate predictive correlation on historical benchmark data, not causal confirmation of suspicious activity. Requires analyst review.",
    )


@router.get("/api/model-card", tags=["Governance"])
def get_model_card() -> Dict[str, Any]:
    """Retrieve operational model card, performance benchmarks, and explicit system limitations."""
    val_metrics = {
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
        "threshold": 0.009403,
    }

    test_metrics = {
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
    }

    split_prevalences = {
        "train": {"fraud_prevalence": 0.0414, "fraud_count": 2901, "total_records": 70000},
        "val": {"fraud_prevalence": 0.0491, "fraud_count": 736, "total_records": 15000},
        "test": {"fraud_prevalence": 0.1027, "fraud_count": 1540, "total_records": 15000},
    }

    return {
        "model_card": store.model_card,
        "operational_model": {
            "name": "XGB_NoType_Seed_0",
            "threshold": 0.009403,
            "feature_count": 24,
            "validation_metrics": val_metrics,
            "test_metrics": test_metrics,
            "fraud_prevalence_by_split": split_prevalences,
        },
        "governance_limits": {
            "synthetic_benchmark": "Trained on IBM AML benchmark derived from HI-Small (100,000 transactions).",
            "base_rate_shift": "Laboratory prevalence is 5.177% overall (~50x inflation over 0.1% real-world bank streams).",
            "prevalence_dependency": "Fraud prevalence is about 4% in training, 5% in validation and 10% in test, so test precision looks higher than validation precision. Precision depends on prevalence and will differ on real data.",
            "cold_start_reality": "54.73% of validation and 57.66% of test nodes are unseen in training and receive zero-vector priors.",
            "shap_caveat": "SHAP feature attributions represent gradient-boosted decision tree path weights, not causal or legal evidence.",
            "regulatory_status": "Surveillance scores and cluster dossiers are decision-support outputs that strictly require human analyst verification.",
            "rule_caps": "Rule detectors are capped at 50 candidate alerts per typology.",
            "graphsage_status": "GraphSAGE is experimental and not used in operational scoring.",
            "surveillance_mode": "This is periodic batch surveillance, not pre-transaction prediction.",
        },
    }


@router.post("/api/incidents/{incident_id}/summary", response_model=IncidentSummaryResponse, tags=["Investigation"])
def create_incident_summary(
    incident_id: str,
    request: Optional[IncidentSummaryRequest] = None,
) -> IncidentSummaryResponse:
    """Generate a deterministic, evidence-grounded template summary tied exclusively to real IDs."""
    inc = store.incidents_by_id.get(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident with ID '{incident_id}' not found.",
        )

    # Collect constituent alerts
    alert_ids = inc.get("alert_ids", [])
    alerts = [store.alerts_by_id[a_id] for a_id in alert_ids if a_id in store.alerts_by_id]

    # Collect transactions involving any incident entities
    entities = set(inc.get("entities", []))
    matched_txns: List[Dict[str, Any]] = []
    if not store.df_clean.empty:
        mask = store.df_clean["sender_id"].isin(entities) | store.df_clean["receiver_id"].isin(entities)
        matched_txns = store.df_clean[mask].head(100).to_dict(orient="records")

    summary_data = generate_incident_evidence_summary(inc, alerts, matched_txns)
    return IncidentSummaryResponse(**summary_data)


@router.post("/api/incidents/{incident_id}/decision", response_model=DecisionRecord, tags=["Investigation"])
def submit_incident_decision(
    incident_id: str,
    body: DecisionCreateRequest,
) -> DecisionRecord:
    """Record an analyst investigative decision in the SQLite audit trail."""
    inc = store.incidents_by_id.get(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident with ID '{incident_id}' not found.",
        )

    if body.alert_id:
        if body.alert_id not in inc.get("alert_ids", []):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Alert '{body.alert_id}' is not a member of incident '{incident_id}'.",
            )

    try:
        decision = store.decision_service.record_decision(
            incident_id=incident_id,
            action=body.action,
            note=body.note,
            analyst_id=body.analyst_id,
            alert_id=body.alert_id,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    return DecisionRecord(**decision)


@router.post("/api/alerts/{alert_id}/decision", response_model=DecisionRecord, tags=["Alerts"])
def submit_alert_decision(
    alert_id: str,
    body: DecisionCreateRequest,
) -> DecisionRecord:
    """Record an analyst decision directly on an alert."""
    alert = store.alerts_by_id.get(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID '{alert_id}' not found.",
        )

    # Validate attached incident_id if explicitly specified
    if body.incident_id:
        target_inc = store.incidents_by_id.get(body.incident_id)
        if not target_inc or alert_id not in target_inc.get("alert_ids", []):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Alert '{alert_id}' is not a member of incident '{body.incident_id}'.",
            )
        incident_id = body.incident_id
    else:
        # Associate with parent incident if known
        incident_id = "INC-ALERT-DIRECT"
        for inc in store.incidents_list:
            if alert_id in inc.get("alert_ids", []):
                incident_id = inc["incident_id"]
                break

    try:
        decision = store.decision_service.record_decision(
            incident_id=incident_id,
            action=body.action,
            note=body.note,
            analyst_id=body.analyst_id,
            alert_id=alert_id,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    return DecisionRecord(**decision)


@router.get("/api/alerts/{alert_id}/narrative", response_model=IncidentSummaryResponse, tags=["Alerts"])
def get_alert_narrative(alert_id: str) -> IncidentSummaryResponse:
    """Retrieve deterministic evidence narrative for a single alert."""
    alert = store.alerts_by_id.get(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID '{alert_id}' not found.",
        )

    # Pseudo-incident structure for alert narrative
    fake_inc = {
        "incident_id": f"INC-{alert_id}",
        "alert_ids": [alert_id],
        "entities": alert.get("entities", []),
        "total_flow": alert.get("total_flow", 0.0),
        "worst_severity": alert.get("severity", "MEDIUM"),
        "primary_pattern": alert.get("pattern_type", "Alert"),
    }

    entities = set(alert.get("entities", []))
    matched_txns: List[Dict[str, Any]] = []
    if not store.df_clean.empty:
        mask = store.df_clean["sender_id"].isin(entities) | store.df_clean["receiver_id"].isin(entities)
        matched_txns = store.df_clean[mask].head(25).to_dict(orient="records")

    summary_data = generate_incident_evidence_summary(fake_inc, [alert], matched_txns)
    return IncidentSummaryResponse(**summary_data)


@router.get("/api/incidents/{incident_id}/narrative", response_model=IncidentSummaryResponse, tags=["Investigation"])
def get_incident_narrative(incident_id: str) -> IncidentSummaryResponse:
    """Retrieve deterministic evidence narrative for an incident, aggregating all its alerts and transactions."""
    return create_incident_summary(incident_id=incident_id)


@router.get("/api/audit/logs", response_model=List[DecisionRecord], tags=["Audit"])
def get_audit_logs(
    alert_id: Optional[str] = Query(None, description="Filter decisions by Alert ID"),
    incident_id: Optional[str] = Query(None, description="Filter decisions by Incident ID"),
) -> List[DecisionRecord]:
    """Retrieve chronological audit trail of analyst decisions with optional alert_id and incident_id filters."""
    decisions = store.decision_service.get_all_decisions(alert_id=alert_id, incident_id=incident_id)
    return [DecisionRecord(**d) for d in decisions]
