"""
PRISM Fraud Intelligence Pipelines Unit Tests
Verifies rule detectors, alert tiering, incident clustering with hub protection, and recurrence escalation.
"""

import pytest
import pandas as pd
import numpy as np
import networkx as nx
from datetime import datetime
from ml.pipelines.rule_detectors import RuleDetectorSuite
from ml.pipelines.alert_generator import generate_ml_alerts, apply_alert_tiers, tier_summary
from ml.pipelines.clustering import cluster_alerts_into_incidents
from ml.pipelines.recurrence import compute_recurrence_and_escalate, derive_alert_timestamps
from ml.features.context import build_graph_context


def test_rule_detectors():
    # A->B->C->A circular cycle!
    G = nx.DiGraph()
    G.add_edge("A", "B", total_amount=15000.0, transaction_count=3)
    G.add_edge("B", "C", total_amount=15000.0, transaction_count=3)
    G.add_edge("C", "A", total_amount=15000.0, transaction_count=3)

    suite = RuleDetectorSuite(graph=G)
    alerts = suite.detect_circular(min_total_flow=1000.0)
    assert len(alerts) >= 1
    assert alerts[0]["pattern_type"] == "Circular Transaction"
    assert set(alerts[0]["entities"]) == {"A", "B", "C"}


def test_alert_generation_and_tiering():
    # Counterparty graph
    G = nx.DiGraph()
    G.add_edge("A", "B", total_amount=1000.0, transaction_count=5)
    G.add_edge("P", "Q", total_amount=2000.0, transaction_count=3)
    G.add_edge("C", "D", total_amount=500.0, transaction_count=1)

    edge_scores = {
        "A->B": 0.95,
        "P->Q": 0.85,
        "C->D": 0.30,  # Below threshold
    }

    # 1. Generate ML Alerts
    ml_alerts = generate_ml_alerts(G, edge_scores, threshold=0.70)
    assert len(ml_alerts) == 2
    assert ml_alerts[0]["severity"] == "CRITICAL"
    assert ml_alerts[0]["confidence"] == 95.0

    # 2. Corroborate with rule alerts
    rule_alerts = [
        {
            "alert_id": "RULE_01",
            "pattern_type": "Circular Transaction",
            "entities": ["A", "B"],
            "severity": "CRITICAL",
        },
        {
            "alert_id": "RULE_02",
            "pattern_type": "Circular Transaction",
            "entities": ["X", "Y"],  # Uncorrelated rule
            "severity": "HIGH",
        },
    ]

    tiered = apply_alert_tiers(rule_alerts, ml_alerts)
    # ML alert for A->B matches RULE_01 on entity A, B -> Tier 1
    t1 = [a for a in tiered if a.get("alert_id") == "ALERT_ML_00001"][0]
    assert t1["tier"] == 1
    assert "Circular Transaction" in t1["corroborated_by"]

    # ML alert for P->Q has no rule match -> Tier 2
    t2 = [a for a in tiered if a.get("alert_id") == "ALERT_ML_00002"][0]
    assert t2["tier"] == 2

    # Rule alert for X, Y is a high precision typology -> Tier 3
    t3 = [a for a in tiered if a.get("alert_id") == "RULE_02"][0]
    assert t3["tier"] == 3

    summary = tier_summary(tiered)
    assert summary["tier1"] >= 1
    assert summary["tier2"] >= 1
    assert summary["tier3"] >= 1

    # Verify weak corroboration labeling
    assert t1["corroboration_type"] == "weak_entity_level"
    assert "caveat" in t1.get("corroboration_caveat", "").lower() or "does not establish" in t1.get("corroboration_caveat", "").lower()


def test_incident_clustering_with_hub_protection():
    # Alerts sharing an entity
    alerts = [
        {"alert_id": "ALT_1", "entities": ["A", "B"], "severity": "HIGH", "confidence": 85.0, "total_flow": 1000.0},
        {"alert_id": "ALT_2", "entities": ["B", "C"], "severity": "CRITICAL", "confidence": 95.0, "total_flow": 2000.0},
        {"alert_id": "ALT_3", "entities": ["X", "Y"], "severity": "MEDIUM", "confidence": 60.0, "total_flow": 500.0},
    ]

    incidents = cluster_alerts_into_incidents(alerts)
    # ALT_1 and ALT_2 share entity B, so they form 1 incident; ALT_3 forms another
    assert len(incidents) == 2
    merged = [inc for inc in incidents if inc["alert_count"] == 2][0]
    assert set(merged["entities"]) == {"A", "B", "C"}
    assert merged["worst_severity"] == "CRITICAL"


def test_recurrence_analysis():
    # Build graph with timed edges
    G = nx.DiGraph()
    G.add_edge("A", "B", last_seen="2022-09-01 10:00:00")
    G.add_edge("A", "C", last_seen="2022-09-03 10:00:00")
    G.add_edge("A", "D", last_seen="2022-09-06 10:00:00")

    alerts = [
        {"alert_id": "A1", "entities": ["A", "B"], "severity": "MEDIUM"},
        {"alert_id": "A2", "entities": ["A", "C"], "severity": "MEDIUM"},
        {"alert_id": "A3", "entities": ["A", "D"], "severity": "HIGH"},
    ]

    escalated = compute_recurrence_and_escalate(alerts, graph=G, window_hours=24.0)
    # All 3 alerts involve entity A, who appeared across 3 distinct 24h windows -> Level 3!
    assert all("escalation" in a for a in escalated)
    assert escalated[0]["escalation"]["level"] == 3
    assert escalated[0]["escalation"]["primary_recurring_entity"] == "A"


def test_graph_context_timestamp_propagation():
    """Verify that build_graph_context extracts first_seen and last_seen onto edges."""
    df = pd.DataFrame([
        {"sender_id": "U1", "receiver_id": "U2", "amount_usd": 100.0, "timestamp": "2022-09-01 10:00:00"},
        {"sender_id": "U1", "receiver_id": "U2", "amount_usd": 200.0, "timestamp": "2022-09-03 15:30:00"},
        {"sender_id": "U2", "receiver_id": "U3", "amount_usd": 150.0, "timestamp": "2022-09-02 08:00:00"},
    ])
    ctx = build_graph_context(df, entity_types={})
    G = ctx.graph

    assert G.has_edge("U1", "U2")
    assert G["U1"]["U2"]["first_seen"] == "2022-09-01 10:00:00"
    assert G["U1"]["U2"]["last_seen"] == "2022-09-03 15:30:00"
    assert G["U1"]["U2"]["transaction_count"] == 2
    assert G["U1"]["U2"]["total_amount"] == 300.0

    assert G.has_edge("U2", "U3")
    assert G["U2"]["U3"]["first_seen"] == "2022-09-02 08:00:00"
    assert G["U2"]["U3"]["last_seen"] == "2022-09-02 08:00:00"


def test_real_graph_building_and_recurrence_integration():
    """Verify end-to-end integration: DataFrame -> build_graph_context -> recurrence escalation."""
    df = pd.DataFrame([
        # U1 active across 3 days: Sept 1, Sept 3, Sept 5
        {"sender_id": "U1", "receiver_id": "U2", "amount_usd": 1000.0, "timestamp": "2022-09-01 10:00:00"},
        {"sender_id": "U1", "receiver_id": "U3", "amount_usd": 2000.0, "timestamp": "2022-09-03 12:00:00"},
        {"sender_id": "U1", "receiver_id": "U4", "amount_usd": 3000.0, "timestamp": "2022-09-05 14:00:00"},
        # U5 active across 2 days: Sept 1, Sept 2
        {"sender_id": "U5", "receiver_id": "U6", "amount_usd": 500.0, "timestamp": "2022-09-01 11:00:00"},
        {"sender_id": "U5", "receiver_id": "U7", "amount_usd": 600.0, "timestamp": "2022-09-02 11:00:00"},
        # U8 active in 1 day only: Sept 1
        {"sender_id": "U8", "receiver_id": "U9", "amount_usd": 400.0, "timestamp": "2022-09-01 09:00:00"},
    ])

    ctx = build_graph_context(df, entity_types={})
    G = ctx.graph

    alerts = [
        {"alert_id": "ALT_U1_1", "entities": ["U1", "U2"]},
        {"alert_id": "ALT_U1_2", "entities": ["U1", "U3"]},
        {"alert_id": "ALT_U1_3", "entities": ["U1", "U4"]},
        {"alert_id": "ALT_U5_1", "entities": ["U5", "U6"]},
        {"alert_id": "ALT_U5_2", "entities": ["U5", "U7"]},
        {"alert_id": "ALT_U8_1", "entities": ["U8", "U9"]},
    ]

    escalated = compute_recurrence_and_escalate(alerts, graph=G, window_hours=24.0)
    res_map = {a["alert_id"]: a["escalation"] for a in escalated}

    # U1 has 3 distinct 24h windows -> Level 3
    assert res_map["ALT_U1_1"]["level"] == 3
    assert res_map["ALT_U1_1"]["window_count"] == 3
    assert res_map["ALT_U1_1"]["missing_timestamp"] is False
    assert res_map["ALT_U1_1"]["status"] == "resolved"

    # U5 has 2 distinct 24h windows -> Level 2
    assert res_map["ALT_U5_1"]["level"] == 2
    assert res_map["ALT_U5_1"]["window_count"] == 2
    assert res_map["ALT_U5_1"]["missing_timestamp"] is False
    assert res_map["ALT_U5_1"]["status"] == "resolved"

    # U8 has 1 window -> Level 1
    assert res_map["ALT_U8_1"]["level"] == 1
    assert res_map["ALT_U8_1"]["window_count"] == 1
    assert res_map["ALT_U8_1"]["missing_timestamp"] is False
    assert res_map["ALT_U8_1"]["status"] == "resolved"


def test_recurrence_missing_timestamps_explicit_handling():
    """Verify that alerts with missing timestamps are explicitly marked with metadata."""
    G_empty = nx.DiGraph()
    G_empty.add_edge("X1", "X2", total_amount=100.0)  # No timestamps on edge

    alerts = [
        {"alert_id": "ALT_NO_TS", "entities": ["X1", "X2"]},
    ]

    escalated = compute_recurrence_and_escalate(alerts, graph=G_empty)
    esc = escalated[0]["escalation"]

    assert esc["level"] == 1
    assert esc["missing_timestamp"] is True
    assert esc["status"] in ("missing_global_timestamps", "unresolved_timestamp")
    assert esc["window_count"] == 0


def test_recurrence_intermediate_activity_vs_gap():
    """
    CRITICAL PROOF TEST:
    Verifies that first_seen and last_seen alone cannot distinguish between:
    - Entity active on Day 1 and Day 5 with NO intermediate transactions (2 windows -> L2).
    - Entity active on Day 1, Day 3, and Day 5 WITH intermediate transactions (3 windows -> L3).
    Both have identical first_seen and last_seen, but PRISM's timestamp list propagation
    correctly resolves the discrete window counts.
    """
    df = pd.DataFrame([
        # ENTITY_GAP: only active on Day 1 and Day 5 (no activity on Day 3)
        {"sender_id": "GAP_A", "receiver_id": "GAP_B", "amount_usd": 100.0, "timestamp": "2022-09-01 10:00:00"},
        {"sender_id": "GAP_A", "receiver_id": "GAP_B", "amount_usd": 100.0, "timestamp": "2022-09-05 10:00:00"},

        # ENTITY_INTERMEDIATE: active on Day 1, Day 3, and Day 5
        {"sender_id": "INT_A", "receiver_id": "INT_B", "amount_usd": 100.0, "timestamp": "2022-09-01 10:00:00"},
        {"sender_id": "INT_A", "receiver_id": "INT_B", "amount_usd": 100.0, "timestamp": "2022-09-03 10:00:00"},
        {"sender_id": "INT_A", "receiver_id": "INT_B", "amount_usd": 100.0, "timestamp": "2022-09-05 10:00:00"},
    ])

    ctx = build_graph_context(df, entity_types={})
    G = ctx.graph

    # Verify identical first_seen and last_seen
    assert G["GAP_A"]["GAP_B"]["first_seen"] == G["INT_A"]["INT_B"]["first_seen"] == "2022-09-01 10:00:00"
    assert G["GAP_A"]["GAP_B"]["last_seen"] == G["INT_A"]["INT_B"]["last_seen"] == "2022-09-05 10:00:00"

    alerts = [
        {"alert_id": "ALT_GAP", "entities": ["GAP_A", "GAP_B"]},
        {"alert_id": "ALT_INT", "entities": ["INT_A", "INT_B"]},
    ]

    escalated = compute_recurrence_and_escalate(alerts, graph=G, window_hours=24.0)
    res_map = {a["alert_id"]: a["escalation"] for a in escalated}

    # GAP has exactly 2 distinct windows (Day 1, Day 5) -> Level 2
    assert res_map["ALT_GAP"]["level"] == 2
    assert res_map["ALT_GAP"]["window_count"] == 2
    assert res_map["ALT_GAP"]["windows"] == [0, 4]

    # INT has exactly 3 distinct windows (Day 1, Day 3, Day 5) -> Level 3
    assert res_map["ALT_INT"]["level"] == 3
    assert res_map["ALT_INT"]["window_count"] == 3
    assert res_map["ALT_INT"]["windows"] == [0, 2, 4]


def test_recurrence_multiple_transactions_same_window():
    """Verify that multiple transactions occurring within the same 24h window remain Level 1."""
    df = pd.DataFrame([
        {"sender_id": "SAME_A", "receiver_id": "SAME_B", "amount_usd": 50.0, "timestamp": "2022-09-01 09:00:00"},
        {"sender_id": "SAME_A", "receiver_id": "SAME_B", "amount_usd": 75.0, "timestamp": "2022-09-01 11:30:00"},
        {"sender_id": "SAME_A", "receiver_id": "SAME_B", "amount_usd": 120.0, "timestamp": "2022-09-01 14:15:00"},
        {"sender_id": "SAME_A", "receiver_id": "SAME_B", "amount_usd": 90.0, "timestamp": "2022-09-01 16:45:00"},
        {"sender_id": "SAME_A", "receiver_id": "SAME_B", "amount_usd": 200.0, "timestamp": "2022-09-01 20:00:00"},
    ])

    ctx = build_graph_context(df, entity_types={})
    G = ctx.graph

    alerts = [
        {"alert_id": "ALT_SAME", "entities": ["SAME_A", "SAME_B"]},
    ]

    escalated = compute_recurrence_and_escalate(alerts, graph=G, window_hours=24.0)
    res = escalated[0]["escalation"]

    assert res["level"] == 1
    assert res["window_count"] == 1
    assert res["windows"] == [0]
    assert res["missing_timestamp"] is False
    assert res["status"] == "resolved"
