"""
PRISM Recurrence Analysis and Escalation Subsystem
Analyzes entity re-offense patterns across discrete temporal windows.
Assigns orthogonal recurrence levels:
  Level 1 (Suspected): Entity flagged within a single discrete time window.
  Level 2 (Investigate): Entity flagged across 2 distinct time windows.
  Level 3 (Recurring Pattern): Serial re-offender flagged across >= 3 distinct time windows.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional
import networkx as nx

RECURRENCE_LABELS: Dict[int, str] = {
    1: "Suspected (Single Window)",
    2: "Investigate (Multi-Window Re-offense)",
    3: "Recurring Pattern (Serial Laundering Ring)",
}

TS_FORMAT = "%Y-%m-%d %H:%M:%S"


def _parse_timestamp(ts_val) -> Optional[datetime]:
    if not ts_val:
        return None
    try:
        return datetime.strptime(str(ts_val)[:19], TS_FORMAT)
    except (ValueError, TypeError):
        return None


def derive_alert_timestamps(alerts: List[Dict], graph: nx.DiGraph) -> Dict[str, List[datetime]]:
    """
    Derive all occurrence timestamps for each alert based on counterparties'
    edge activity in the graph.
    """
    alert_times: Dict[str, List[datetime]] = {}
    for a in alerts:
        alert_id = a.get("alert_id", "")
        entities = set(a.get("entities", []))
        ts_list: List[datetime] = []

        if "timestamp" in a:
            t = _parse_timestamp(a["timestamp"])
            if t:
                ts_list.append(t)
        if "timestamps" in a and isinstance(a["timestamps"], (list, set, tuple)):
            for raw_t in a["timestamps"]:
                t = _parse_timestamp(raw_t)
                if t:
                    ts_list.append(t)

        for u in entities:
            if u not in graph:
                continue
            for v in graph.successors(u):
                if v in entities:
                    ed = graph[u][v]
                    edge_ts = ed.get("timestamps", [])
                    if edge_ts:
                        for raw_t in edge_ts:
                            t = _parse_timestamp(raw_t)
                            if t:
                                ts_list.append(t)
                    else:
                        for k in ("last_seen", "first_seen", "first_timestamp", "timestamp"):
                            t = _parse_timestamp(ed.get(k))
                            if t:
                                ts_list.append(t)

        # For single-entity alerts (e.g. dormant or shell accounts), inspect connected incident edges
        if len(entities) == 1 and not ts_list:
            u = next(iter(entities))
            if u in graph:
                for v in graph.successors(u):
                    for raw_t in graph[u][v].get("timestamps", []):
                        t = _parse_timestamp(raw_t)
                        if t:
                            ts_list.append(t)
                for p in graph.predecessors(u):
                    for raw_t in graph[p][u].get("timestamps", []):
                        t = _parse_timestamp(raw_t)
                        if t:
                            ts_list.append(t)

        alert_times[alert_id] = sorted(list(set(ts_list)))
    return alert_times


def compute_recurrence_and_escalate(
    alerts: List[Dict],
    graph: nx.DiGraph,
    window_hours: float = 24.0,
    l2_windows: int = 2,
    l3_windows: int = 3,
) -> List[Dict]:
    """
    Compute recurrence levels for entities across discrete time windows and attach
    an 'escalation' block to each alert.
    """
    if not alerts:
        return []

    alert_times = derive_alert_timestamps(alerts, graph)
    all_valid_times = [t for ts in alert_times.values() for t in ts]

    if not all_valid_times:
        # Explicit fallback: all alerts receive L1 with missing_timestamp flag
        for a in alerts:
            a["escalation"] = {
                "level": 1,
                "label": RECURRENCE_LABELS[1],
                "window_count": 0,
                "windows": [],
                "primary_recurring_entity": None,
                "missing_timestamp": True,
                "status": "missing_global_timestamps",
            }
        return alerts

    t0 = min(all_valid_times)
    window_seconds = window_hours * 3600.0

    # Entity -> Set of discrete window indices
    entity_windows: Dict[str, set] = defaultdict(set)
    for a in alerts:
        ts_for_alert = alert_times.get(a.get("alert_id"), [])
        if not ts_for_alert:
            continue
        for t in ts_for_alert:
            window_idx = int((t - t0).total_seconds() // window_seconds)
            for e in a.get("entities", []):
                entity_windows[e].add(window_idx)

    # Compute entity-level recurrence profiles
    entity_profiles: Dict[str, Dict] = {}
    for e, windows in entity_windows.items():
        n_windows = len(windows)
        if n_windows >= l3_windows:
            lvl = 3
        elif n_windows >= l2_windows:
            lvl = 2
        else:
            lvl = 1
        entity_profiles[e] = {
            "level": lvl,
            "window_count": n_windows,
            "windows": sorted(list(windows)),
        }

    # Attach escalation block to each alert (inherits max level of its entities)
    for a in alerts:
        best_entity = None
        best_profile = None

        for e in a.get("entities", []):
            prof = entity_profiles.get(e)
            if prof:
                if (best_profile is None or prof["level"] > best_profile["level"]
                    or (prof["level"] == best_profile["level"] and prof["window_count"] > best_profile["window_count"])):
                    best_entity = e
                    best_profile = prof

        ts_for_alert = alert_times.get(a.get("alert_id"), [])
        is_missing_ts = (not ts_for_alert) and (best_profile is None)

        if best_profile is None:
            a["escalation"] = {
                "level": 1,
                "label": RECURRENCE_LABELS[1],
                "window_count": 0 if is_missing_ts else 1,
                "windows": [],
                "primary_recurring_entity": None,
                "missing_timestamp": is_missing_ts,
                "status": "unresolved_timestamp" if is_missing_ts else "single_window_baseline",
            }
        else:
            a["escalation"] = {
                "level": best_profile["level"],
                "label": RECURRENCE_LABELS[best_profile["level"]],
                "window_count": best_profile["window_count"],
                "windows": best_profile["windows"],
                "primary_recurring_entity": best_entity,
                "missing_timestamp": False,
                "status": "resolved",
            }

    return alerts
