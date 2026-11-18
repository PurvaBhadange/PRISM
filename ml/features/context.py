"""
PRISM Graph Context Builder
Computes in-memory graph topologies, node degrees, strengths, and SCCs.
Ensures topological statistics can be fit on training data without look-ahead contamination.
"""

from __future__ import annotations

from typing import Dict, Optional, Set, Tuple
import networkx as nx
import pandas as pd


class GraphContext:
    """
    Encapsulates topological features extracted from a directed transaction graph.
    Designed to prevent look-ahead leakage by being fit strictly on historical training splits.
    """

    def __init__(self, graph: nx.DiGraph):
        self.graph = graph
        self.in_strength: Dict[str, float] = {}
        self.out_strength: Dict[str, float] = {}
        self.in_degree: Dict[str, int] = {}
        self.out_degree: Dict[str, int] = {}
        self.scc_members: Set[str] = set()
        self.node_attributes: Dict[str, Dict] = {}
        self._compute_metrics()

    def _compute_metrics(self) -> None:
        """Precompute node strengths, degrees, and strongly connected components."""
        for u in self.graph.nodes():
            self.node_attributes[u] = dict(self.graph.nodes[u])
            self.in_degree[u] = self.graph.in_degree(u)
            self.out_degree[u] = self.graph.out_degree(u)

            # In/Out strengths based on total_amount
            self.in_strength[u] = sum(
                self.graph[p][u].get("total_amount", 0.0) for p in self.graph.predecessors(u)
            )
            self.out_strength[u] = sum(
                self.graph[u][s].get("total_amount", 0.0) for s in self.graph.successors(u)
            )

        # Strongly connected components of size >= 3
        for comp in nx.strongly_connected_components(self.graph):
            if len(comp) >= 3:
                self.scc_members.update(comp)

    def get_in_degree(self, node: str) -> int:
        return self.in_degree.get(node, 0)

    def get_out_degree(self, node: str) -> int:
        return self.out_degree.get(node, 0)

    def get_in_strength(self, node: str) -> float:
        return self.in_strength.get(node, 0.0)

    def get_out_strength(self, node: str) -> float:
        return self.out_strength.get(node, 0.0)

    def is_in_scc3(self, u: str, v: str) -> int:
        return int(u in self.scc_members and v in self.scc_members)

    def get_node_type(self, node: str) -> str:
        return self.node_attributes.get(node, {}).get("type", "unknown")

    def get_node_branch(self, node: str) -> str:
        return self.node_attributes.get(node, {}).get("branch", "")


def build_graph_context(
    df: pd.DataFrame,
    amount_col: str = "amount_usd",
    sender_col: str = "sender_id",
    receiver_col: str = "receiver_id",
    entity_types: Optional[Dict[str, str]] = None,
) -> GraphContext:
    """
    Build directed graph and precalculate context metrics from a transactions DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Transaction records to construct the graph topology from.
    amount_col : str
        Column name for transaction amount.
    sender_col : str
        Column name for sender entity ID.
    receiver_col : str
        Column name for receiver entity ID.
    entity_types : Optional[Dict[str, str]]
        Mandatory training-only mapping of node_id -> entity_type ('individual', 'business', 'shell_company').
        Raw parquet entity-type columns are never read, ensuring zero look-ahead leakage.
        Entities absent from the mapping are assigned 'unknown'.
        An empty dict {} can be passed if all nodes are unannotated ('unknown').
    """
    if entity_types is None:
        raise ValueError(
            "build_graph_context() requires an explicit entity_types mapping to prevent "
            "forward look-ahead leakage from raw dataset columns. Provide training-derived "
            "priors via build_historical_priors(train_df).node_types, or an empty dict {} "
            "if all nodes are intentionally unannotated ('unknown')."
        )

    graph = nx.DiGraph()

    if df.empty:
        return GraphContext(graph)

    amt_col = amount_col if amount_col in df.columns else "amount"

    # 1. Add nodes with metadata
    senders = df[sender_col].drop_duplicates()
    receivers = df[receiver_col].drop_duplicates()
    all_node_ids = set(senders).union(set(receivers))

    sender_branch_map = df.set_index(sender_col)["sender_branch"].to_dict() if "sender_branch" in df.columns else {}
    receiver_branch_map = df.set_index(receiver_col)["receiver_branch"].to_dict() if "receiver_branch" in df.columns else {}

    for nid in all_node_ids:
        ntype = entity_types.get(nid, "unknown")
        nbr = sender_branch_map.get(nid, receiver_branch_map.get(nid, ""))
        graph.add_node(nid, type=ntype, branch=nbr)

    # 2. Add edges with aggregated statistics
    agg_dict = {
        "total_amount": (amt_col, "sum"),
        "txn_count": (amt_col, "count"),
    }
    if "timestamp" in df.columns:
        agg_dict["first_seen"] = ("timestamp", "min")
        agg_dict["last_seen"] = ("timestamp", "max")

    agg_df = (
        df.groupby([sender_col, receiver_col])
        .agg(**agg_dict)
        .reset_index()
    )

    ts_map = df.groupby([sender_col, receiver_col])["timestamp"].unique().to_dict() if "timestamp" in df.columns else {}

    for _, row in agg_df.iterrows():
        u = row[sender_col]
        v = row[receiver_col]
        edge_data = {
            "total_amount": float(row["total_amount"]),
            "transaction_count": int(row["txn_count"]),
        }
        if "first_seen" in agg_df.columns:
            edge_data["first_seen"] = str(row["first_seen"])
        if "last_seen" in agg_df.columns:
            edge_data["last_seen"] = str(row["last_seen"])
        if ts_map:
            edge_data["timestamps"] = [str(x) for x in ts_map.get((u, v), [])]

        graph.add_edge(
            u,
            v,
            **edge_data,
        )

    return GraphContext(graph)
