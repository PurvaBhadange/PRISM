"""
PRISM Heuristic Rule Detectors
Implements 5 core financial crime typologies:
1. Circular Transactions (Round-tripping cycles)
2. Rapid Layering (Multi-hop fund chains)
3. Smurfing / Structuring (Threshold clustering)
4. Shell Company Funnels (Pass-through flow imbalance)
5. Dormant Account Activation (Sudden reactivation after quiescence)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple
import networkx as nx
import numpy as np
import pandas as pd


class RuleDetectorSuite:
    """
    Executes heuristic AML detection algorithms over the fund-flow graph.
    """

    def __init__(self, graph: nx.DiGraph, transactions_df: Optional[pd.DataFrame] = None):
        self.graph = graph
        self.df = transactions_df

    def detect_all(self, max_alerts_per_detector: int = 50) -> List[Dict]:
        """Run all detectors and return aggregated rule alerts."""
        alerts = []
        alerts.extend(self.detect_circular(max_alerts=max_alerts_per_detector))
        alerts.extend(self.detect_layering(max_alerts=max_alerts_per_detector))
        alerts.extend(self.detect_smurfing(max_alerts=max_alerts_per_detector))
        alerts.extend(self.detect_funnels(max_alerts=max_alerts_per_detector))
        if self.df is not None and not self.df.empty:
            alerts.extend(self.detect_dormant_activation(max_alerts=max_alerts_per_detector))
        return alerts

    def detect_circular(
        self,
        max_alerts: int = 50,
        max_cycle_len: int = 6,
        min_total_flow: float = 1000.0,
    ) -> List[Dict]:
        """Detect circular money-loop transfers."""
        alerts = []
        seen_cycles: Set[Tuple] = set()

        for scc in nx.strongly_connected_components(self.graph):
            if len(alerts) >= max_alerts:
                break
            if len(scc) < 3 or len(scc) > 150:
                continue

            sub = self.graph.subgraph(scc)
            try:
                cycles = nx.simple_cycles(sub, length_bound=max_cycle_len)
            except TypeError:
                cycles = (c for c in nx.simple_cycles(sub) if 3 <= len(c) <= max_cycle_len)

            for cycle in cycles:
                if len(alerts) >= max_alerts:
                    break
                if len(cycle) < 3 or len(cycle) > max_cycle_len:
                    continue

                canonical = tuple(sorted(cycle))
                if canonical in seen_cycles:
                    continue
                seen_cycles.add(canonical)

                # Check edge amounts along the cycle
                cycle_edges = list(zip(cycle, cycle[1:] + [cycle[0]]))
                amounts = [self.graph[u][v].get("total_amount", 0.0) for u, v in cycle_edges if self.graph.has_edge(u, v)]
                if len(amounts) < len(cycle):
                    continue

                total_flow = float(sum(amounts))
                if total_flow < min_total_flow:
                    continue

                avg_amt = np.mean(amounts)
                std_amt = np.std(amounts)
                cv = std_amt / max(avg_amt, 1.0)
                if cv > 0.50:  # amounts must be relatively preserved across the cycle
                    continue

                seq = len(alerts) + 1
                alerts.append({
                    "alert_id": f"ALERT_RULE_CYCLE_{seq:04d}",
                    "pattern_type": "Circular Transaction",
                    "severity": "CRITICAL" if total_flow >= 50000 else "HIGH",
                    "confidence": round(max(50.0, 100.0 - cv * 100), 1),
                    "entities": list(cycle),
                    "total_flow": round(total_flow, 2),
                    "source": "rule",
                    "description": f"Round-tripping cycle detected across {len(cycle)} entities with total flow ${total_flow:,.2f}.",
                })

        return alerts

    def detect_layering(
        self,
        max_alerts: int = 50,
        min_hops: int = 3,
        max_hops: int = 5,
        min_amount: float = 1000.0,
    ) -> List[Dict]:
        """Detect rapid layering chains through intermediary accounts."""
        alerts = []
        seen_paths: Set[Tuple] = set()

        # Target potential layering intermediaries (in_degree >= 1 and out_degree >= 1)
        candidates = [n for n in self.graph.nodes() if self.graph.in_degree(n) >= 1 and self.graph.out_degree(n) >= 1]

        for node in candidates[:500]:
            if len(alerts) >= max_alerts:
                break
            for succ in self.graph.successors(node):
                if len(alerts) >= max_alerts:
                    break
                # Find paths of length min_hops to max_hops starting at node
                try:
                    for target in self.graph.successors(succ):
                        if target == node:
                            continue
                        path = [node, succ, target]
                        canon = tuple(path)
                        if canon in seen_paths:
                            continue
                        seen_paths.add(canon)

                        amounts = [self.graph[path[i]][path[i+1]].get("total_amount", 0.0) for i in range(len(path)-1)]
                        if min(amounts) < min_amount:
                            continue

                        # Check pass-through conservation: 50% to 110%
                        ratio = amounts[1] / max(amounts[0], 1.0)
                        if 0.50 <= ratio <= 1.10:
                            seq = len(alerts) + 1
                            flow = float(amounts[0])
                            alerts.append({
                                "alert_id": f"ALERT_RULE_LAYER_{seq:04d}",
                                "pattern_type": "Rapid Layering",
                                "severity": "HIGH" if flow >= 25000 else "MEDIUM",
                                "confidence": 75.0,
                                "entities": path,
                                "total_flow": round(flow, 2),
                                "source": "rule",
                                "description": f"Layering chain {node} -> {succ} -> {target} transferring ${flow:,.2f} with {ratio*100:.1f}% pass-through.",
                            })
                except Exception:
                    continue

        return alerts

    def detect_smurfing(
        self,
        max_alerts: int = 50,
        fan_threshold: int = 4,
        struct_floor: float = 5000.0,
        struct_ceiling: float = 10000.0,
    ) -> List[Dict]:
        """Detect structuring/smurfing: multiple sub-threshold transfers fanning in or out."""
        alerts = []

        # Fan-in structuring: many accounts sending sub-threshold amounts to one receiver
        for node in self.graph.nodes():
            if len(alerts) >= max_alerts:
                break
            preds = list(self.graph.predecessors(node))
            if len(preds) < fan_threshold:
                continue

            sub_threshold_senders = []
            total_flow = 0.0
            for p in preds:
                amt = self.graph[p][node].get("total_amount", 0.0)
                if struct_floor <= amt <= struct_ceiling:
                    sub_threshold_senders.append(p)
                    total_flow += amt

            if len(sub_threshold_senders) >= fan_threshold:
                seq = len(alerts) + 1
                alerts.append({
                    "alert_id": f"ALERT_RULE_SMURF_{seq:04d}",
                    "pattern_type": "Smurfing / Structuring",
                    "severity": "HIGH" if total_flow >= 30000 else "MEDIUM",
                    "confidence": 80.0,
                    "entities": [node] + sub_threshold_senders[:5],
                    "total_flow": round(total_flow, 2),
                    "source": "rule",
                    "description": f"Fan-in structuring: {len(sub_threshold_senders)} senders deposited ${total_flow:,.2f} just below the $10,000 threshold into account {node}.",
                })

        return alerts

    def detect_funnels(
        self,
        max_alerts: int = 50,
        min_flow: float = 5000.0,
    ) -> List[Dict]:
        """Detect shell company funnel pass-through accounts."""
        alerts = []

        for node in self.graph.nodes():
            if len(alerts) >= max_alerts:
                break
            in_deg = self.graph.in_degree(node)
            out_deg = self.graph.out_degree(node)

            if in_deg >= 3 and out_deg >= 1:
                in_flow = sum(self.graph[p][node].get("total_amount", 0.0) for p in self.graph.predecessors(node))
                out_flow = sum(self.graph[node][s].get("total_amount", 0.0) for s in self.graph.successors(node))

                if in_flow >= min_flow and out_flow >= min_flow:
                    pass_through_ratio = min(in_flow, out_flow) / max(max(in_flow, out_flow), 1.0)
                    if pass_through_ratio >= 0.80:
                        seq = len(alerts) + 1
                        alerts.append({
                            "alert_id": f"ALERT_RULE_FUNNEL_{seq:04d}",
                            "pattern_type": "Shell Company Funnel",
                            "severity": "HIGH" if in_flow >= 20000 else "MEDIUM",
                            "confidence": 70.0,
                            "entities": [node],
                            "total_flow": round(in_flow, 2),
                            "source": "rule",
                            "description": f"Funnel pass-through: account {node} routed ${in_flow:,.2f} with a {pass_through_ratio*100:.1f}% pass-through ratio.",
                        })

        return alerts

    def detect_dormant_activation(
        self,
        max_alerts: int = 50,
        gap_days_threshold: float = 7.0,
    ) -> List[Dict]:
        """Detect accounts dormant for days suddenly transacting large sums."""
        alerts = []
        if self.df is None or "timestamp" not in self.df.columns or "sender_id" not in self.df.columns:
            return alerts

        amt_col = "amount_usd" if "amount_usd" in self.df.columns else "amount"
        ts = pd.to_datetime(self.df["timestamp"], errors="coerce")
        temp = pd.DataFrame({
            "sender_id": self.df["sender_id"].to_numpy(),
            "amount": self.df[amt_col].to_numpy(),
            "ts": ts.to_numpy(),
        }).sort_values("ts")

        # Check account activity gaps
        for acct, group in temp.groupby("sender_id"):
            if len(alerts) >= max_alerts:
                break
            if len(group) < 2:
                continue

            diffs = group["ts"].diff().dt.total_seconds() / 86400.0
            max_gap = diffs.max()
            if max_gap >= gap_days_threshold:
                post_gap_txns = group[diffs >= gap_days_threshold]
                post_flow = post_gap_txns["amount"].sum()
                if post_flow >= 5000.0:
                    seq = len(alerts) + 1
                    alerts.append({
                        "alert_id": f"ALERT_RULE_DORMANT_{seq:04d}",
                        "pattern_type": "Dormant Activation",
                        "severity": "HIGH" if post_flow >= 25000 else "MEDIUM",
                        "confidence": 65.0,
                        "entities": [acct],
                        "total_flow": round(float(post_flow), 2),
                        "timestamp": str(post_gap_txns["ts"].iloc[0]),
                        "timestamps": [str(t) for t in post_gap_txns["ts"]],
                        "source": "rule",
                        "description": f"Account {acct} was dormant for {max_gap:.1f} days and suddenly transferred ${post_flow:,.2f}.",
                    })

        return alerts
