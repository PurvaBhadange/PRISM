"""
PRISM Incident Clustering Subsystem
Groups overlapping alerts into cohesive, investigable Incidents using Union-Find.
Implements an anti-snowball hub filter to prevent independent rings from collapsing
into unreadable super-incidents via high-degree utility accounts (exchanges, gateways).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Set
import networkx as nx

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def cluster_alerts_into_incidents(
    alerts: List[Dict],
    graph: Optional[nx.DiGraph] = None,
    max_bridge_alert_freq: Optional[int] = None,
    max_bridge_degree: Optional[int] = None,
) -> List[Dict]:
    """
    Cluster overlapping alerts into distinct Incidents using connected components (Union-Find).
    Prevents bridging through high-degree hub accounts or overly frequent entities.
    """
    if not alerts:
        return []

    # Map each entity to the list of alert indices it appears in
    ent_to_alerts: Dict[str, List[int]] = defaultdict(list)
    for i, a in enumerate(alerts):
        for e in a.get("entities", []):
            ent_to_alerts[e].append(i)

    # Identify hub entities that must NOT bridge independent incidents
    n_alerts = len(alerts)
    if max_bridge_alert_freq is None:
        max_bridge_alert_freq = max(10, int(0.20 * n_alerts))

    hub_entities: Set[str] = {
        e for e, idxs in ent_to_alerts.items()
        if len(set(idxs)) > max_bridge_alert_freq
    }

    if graph is not None:
        if max_bridge_degree is None:
            max_bridge_degree = max(25, int(0.015 * graph.number_of_nodes()))
        for e in ent_to_alerts:
            if graph.has_node(e):
                deg = graph.in_degree(e) + graph.out_degree(e)
                if deg > max_bridge_degree:
                    hub_entities.add(e)

    # Union-Find over alert indices
    parent = list(range(n_alerts))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for entity, indices in ent_to_alerts.items():
        if entity in hub_entities:
            # Hub entities participate in incidents, but do not fuse them together
            continue
        for j in range(1, len(indices)):
            union(indices[0], indices[j])

    # Group alerts by root representative
    components: Dict[int, List[int]] = defaultdict(list)
    for i in range(n_alerts):
        components[find(i)].append(i)

    incidents = []
    for idx, (root, member_indices) in enumerate(sorted(components.items()), start=1):
        member_alerts = [alerts[i] for i in member_indices]

        # Union of involved entities
        all_entities: Set[str] = set()
        for a in member_alerts:
            all_entities.update(a.get("entities", []))

        # Severity ranking
        worst_severity = min(
            (a.get("severity", "MEDIUM") for a in member_alerts),
            key=lambda s: SEVERITY_ORDER.get(s, 99),
        )

        # Primary pattern: highest severity with largest flow
        sorted_members = sorted(
            member_alerts,
            key=lambda a: (SEVERITY_ORDER.get(a.get("severity", "MEDIUM"), 99), -float(a.get("total_flow", 0.0))),
        )
        primary_pattern = sorted_members[0].get("pattern_type", "Unknown")

        # Total flow: maximum flow among constituent alerts (to avoid double-counting overlapping edges)
        total_flow = max((float(a.get("total_flow", 0.0)) for a in member_alerts), default=0.0)

        # Unique typologies
        patterns = sorted({a.get("pattern_type", "") for a in member_alerts if a.get("pattern_type")})

        # Max ML score
        ml_scores = [float(a.get("ml_score", 0.0)) for a in member_alerts if "ml_score" in a]
        max_ml_score = max(ml_scores) if ml_scores else 0.0

        incident_id = f"INC-{idx:04d}"
        incidents.append({
            "incident_id": incident_id,
            "alert_ids": [a.get("alert_id") for a in member_alerts],
            "alert_count": len(member_alerts),
            "entities": sorted(list(all_entities)),
            "entity_count": len(all_entities),
            "worst_severity": worst_severity,
            "primary_pattern": primary_pattern,
            "patterns": patterns,
            "max_ml_score": round(max_ml_score, 4),
            "total_flow": round(total_flow, 2),
            "clustering_rationale": f"Grouped {len(member_alerts)} alert(s) sharing {len(all_entities)} counterparty account(s).",
        })

    return incidents
