"""
PRISM Alert Generation and Confidence Tiering Subsystem
Promotes ML edge classifications to first-class alerts and corroborates them with rule typologies.
Implements the 3-tier confidence structure:
  Tier 1: ML + Rule Typology agreement (Highest precision, priority queue)
  Tier 2: ML-Only Anomaly (Recall workhorse)
  Tier 3: High-Precision Clean Rule Typology (Kept for explainable narrative)
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set
import networkx as nx
import numpy as np


# High-precision typologies permitted to survive as Tier 3 when ML does not flag.
# Retains all 5 active PRISM typologies so regulatory rule alerts are never silently dropped.
KEEP_RULE_ONLY_TYPES: Set[str] = {
    "Circular Transaction",
    "Rapid Layering",
    "Smurfing / Structuring",
    "Shell Company Funnel",
    "Dormant Activation",
    "Recruiter / Coordinator",
}


def _severity_from_score(score: float) -> str:
    if score >= 0.90:
        return "CRITICAL"
    if score >= 0.80:
        return "HIGH"
    return "MEDIUM"


def generate_ml_alerts(
    graph: nx.DiGraph,
    edge_scores: Dict[str, float],
    threshold: float,
    max_alerts: Optional[int] = None,
    model_name: str = "XGBoost",
) -> List[Dict]:
    """
    Emit first-class alerts for every counterparty edge whose ML risk score clears threshold.
    """
    scored_edges = []
    for edge_key, score in edge_scores.items():
        if score >= threshold:
            scored_edges.append((edge_key, float(score)))

    # Sort descending by risk score
    scored_edges.sort(key=lambda x: -x[1])
    if max_alerts is not None:
        scored_edges = scored_edges[:max_alerts]

    alerts: List[Dict] = []
    seq = 0
    for edge_key, score in scored_edges:
        if "->" not in edge_key:
            continue
        u, v = edge_key.split("->", 1)
        if not graph.has_edge(u, v):
            continue

        ed = graph[u][v]
        total = float(ed.get("total_amount", 0.0) or 0.0)
        cnt = int(ed.get("transaction_count", 0) or 0)
        u_name = graph.nodes[u].get("name", u) if u in graph.nodes else u
        v_name = graph.nodes[v].get("name", v) if v in graph.nodes else v

        seq += 1
        alerts.append({
            "alert_id": f"ALERT_ML_{seq:05d}",
            "pattern_type": "ML-Detected Anomaly",
            "severity": _severity_from_score(score),
            "confidence": round(score * 100, 1),
            "ml_score": round(score, 4),
            "entities": [u, v],
            "entity_names": [u_name, v_name],
            "total_flow": round(total, 2),
            "algorithm": model_name,
            "source": "ml",
            "description": (
                f"ML model ({model_name}) flagged the counterparty relationship "
                f"{u_name} -> {v_name}: risk score {score:.2f} on ${total:,.2f} across "
                f"{cnt} transaction(s)."
            ),
            "recommendation": "Review SHAP feature attributions and counterparty graph paths.",
        })

    return alerts


def apply_alert_tiers(
    rule_alerts: List[Dict],
    ml_alerts: List[Dict],
) -> List[Dict]:
    """
    Fuse rule and ML alerts into a structured 3-tier confidence hierarchy:
      - Tier 1: ML and Rule agree on a shared entity.
      - Tier 2: ML-only detection.
      - Tier 3: Clean Rule typology (ML disagrees, but typology is surgical).
      - Suppressed: Noisy low-precision rule-only alerts.
    """
    rule_entity_patterns: Dict[str, Set[str]] = {}
    for a in rule_alerts:
        pattern = a.get("pattern_type", "Rule")
        for e in a.get("entities", []):
            rule_entity_patterns.setdefault(e, set()).add(pattern)

    ml_entities: Set[str] = set()
    for a in ml_alerts:
        ml_entities.update(a.get("entities", []))

    tiered_alerts: List[Dict] = []

    # 1. Process ML Alerts
    for a in ml_alerts:
        corroborated = set()
        for e in a.get("entities", []):
            corroborated |= rule_entity_patterns.get(e, set())

        if corroborated:
            a["tier"] = 1
            a["tier_label"] = "Tier 1 (Weak Entity-Level Corroboration - Shared Account)"
            a["corroborated_by"] = sorted(corroborated)
            a["corroboration_type"] = "weak_entity_level"
            a["corroboration_caveat"] = "Entity-level account sharing only; does not establish edge-level or topological agreement."
        else:
            a["tier"] = 2
            a["tier_label"] = "Tier 2 (ML Anomaly)"
            a["corroborated_by"] = []
            a["corroboration_type"] = "none"
        tiered_alerts.append(a)

    # 2. Process Rule Alerts
    for a in rule_alerts:
        shared_with_ml = any(e in ml_entities for e in a.get("entities", []))
        if shared_with_ml:
            a["tier"] = 1
            a["tier_label"] = "Tier 1 (Weak Entity-Level Corroboration - Shared Account)"
            a["corroborated_by"] = ["ML-Detected Anomaly"]
            a["corroboration_type"] = "weak_entity_level"
            a["corroboration_caveat"] = "Entity-level account sharing only; does not establish edge-level or topological agreement."
            tiered_alerts.append(a)
        elif a.get("pattern_type") in KEEP_RULE_ONLY_TYPES:
            a["tier"] = 3
            a["tier_label"] = "Tier 3 (Rule Typology Only - Uncorroborated by ML)"
            a["corroborated_by"] = []
            a["corroboration_type"] = "none"
            a["corroboration_caveat"] = "Rule-based structural detection without statistical ML corroboration."
            tiered_alerts.append(a)
        # Low-precision rule-only alerts are suppressed

    return tiered_alerts


def tier_summary(alerts: List[Dict]) -> Dict[str, int]:
    """Compute count summary across tiers."""
    summary = {"tier1": 0, "tier2": 0, "tier3": 0, "total": len(alerts)}
    for a in alerts:
        t = a.get("tier")
        if t in (1, 2, 3):
            summary[f"tier{t}"] += 1
    return summary
