"""
PRISM GNN Dataset and Graph Construction Subsystem.
Constructs leakage-safe, direction-preserving PyG Data graph snapshots
for inductive GraphSAGE and GAT edge-level surveillance.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data

from ml.features.context import GraphContext, build_graph_context
from ml.features.extractor import BASELINE_FEATURE_COLUMNS, FeatureExtractor
from ml.features.priors import HistoricalNodePriors, build_historical_priors

logger = logging.getLogger(__name__)

# Exact 14-Dimensional Node Feature Schema
# Audited: Removed non-deterministic 8-bucket hash. Excluded global look-ahead KYC claims.
NODE_FEATURE_NAMES: List[str] = [
    # 1. Activity-Derived Entity Type (Derived strictly from Training, 4 dimensions)
    "is_individual",
    "is_business",
    "is_shell_company",
    "is_type_unknown",
    # 2. Branch Spatial & Density Representation (2 dimensions)
    "has_branch",
    "branch_freq_log",
    # 3. Historical Activity Priors (Computed strictly from Training, 4 dimensions)
    "hist_in_degree_log",
    "hist_out_degree_log",
    "hist_in_strength_log",
    "hist_out_strength_log",
    # 4. Current Observation Window Topology (Computed from active batch, 4 dimensions)
    "win_in_degree_log",
    "win_out_degree_log",
    "win_in_strength_log",
    "win_out_strength_log",
]
NODE_FEATURE_DIM: int = len(NODE_FEATURE_NAMES)  # Exactly 14


# HistoricalNodePriors and build_historical_priors are defined in ml.features.priors
# and imported above for torch-free modular separation.


class GraphSnapshot(Data):
    """
    Subclass of PyG Data holding a direction-preserving, leakage-isolated graph snapshot.
    """
    def __init__(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
        edge_index_rev: torch.Tensor,
        edge_attr: torch.Tensor,
        edge_pairs: torch.Tensor,
        y: torch.Tensor,
        edge_keys: List[Tuple[str, str]],
        node_ids: List[str],
        split_name: str,
        **kwargs,
    ):
        super().__init__(
            x=x,
            edge_index=edge_index,
            edge_attr=edge_attr,
            y=y,
            **kwargs,
        )
        self.edge_index_rev = edge_index_rev
        self.edge_pairs = edge_pairs
        self.edge_keys = edge_keys
        self.node_ids = node_ids
        self.split_name = split_name
        self.num_nodes = len(node_ids)
        self.num_edges = len(edge_keys)

    def __repr__(self) -> str:
        return (
            f"GraphSnapshot(split={self.split_name}, num_nodes={self.num_nodes}, "
            f"num_edges={self.num_edges}, x_dim={self.x.shape[1]}, edge_feat_dim={self.edge_attr.shape[1]})"
        )


def build_node_feature_matrix(
    active_nodes: List[str],
    window_df: pd.DataFrame,
    priors: HistoricalNodePriors,
    amount_col: str = "amount_usd",
) -> np.ndarray:
    """
    Construct the [num_nodes, 14] node feature matrix for an active node universe.
    
    Cold-start nodes (unseen in training) cleanly receive:
    - is_type_unknown = 1.0 (is_individual = 0.0, is_business = 0.0, is_shell_company = 0.0)
    - branch_freq_log = 0.0 (if branch is unseen)
    - hist_in_degree_log = 0.0, hist_out_degree_log = 0.0
    - hist_in_strength_log = 0.0, hist_out_strength_log = 0.0
    - Active observation-window topology metrics computed strictly from window_df
    """
    amt_col = amount_col if amount_col in window_df.columns else "amount"

    # Precompute window-level degrees and volumes via fast vectorized groupby
    win_in = window_df.groupby("receiver_id").agg(
        deg=("sender_id", "nunique"),
        str_val=(amt_col, "sum"),
    )
    win_out = window_df.groupby("sender_id").agg(
        deg=("receiver_id", "nunique"),
        str_val=(amt_col, "sum"),
    )

    win_in_deg = win_in["deg"].to_dict()
    win_in_str = win_in["str_val"].to_dict()
    win_out_deg = win_out["deg"].to_dict()
    win_out_str = win_out["str_val"].to_dict()

    # Window branch lookup fallback
    win_branches: Dict[str, str] = {}
    if "sender_branch" in window_df.columns:
        win_branches.update(window_df.set_index("sender_id")["sender_branch"].dropna().to_dict())
    if "receiver_branch" in window_df.columns:
        win_branches.update(window_df.set_index("receiver_id")["receiver_branch"].dropna().to_dict())

    rows: List[List[float]] = []
    for nid in active_nodes:
        # 1. Activity-Derived Entity Type (derived strictly from training data)
        # Cold-start accounts not present in training have no activity history -> is_type_unknown = 1.0
        ntype = priors.node_types.get(nid, "unknown")
        is_ind = 1.0 if ntype == "individual" else 0.0
        is_biz = 1.0 if ntype == "business" else 0.0
        is_shl = 1.0 if ntype == "shell_company" else 0.0
        is_unk = 1.0 if ntype == "unknown" else 0.0

        # 2. Simplified Branch Representation (has_branch and branch_freq_log)
        nbr = priors.node_branches.get(nid, win_branches.get(nid, ""))
        has_br = 1.0 if nbr and str(nbr) not in {"", "nan", "None"} else 0.0
        br_freq = float(priors.branch_frequencies.get(nbr, 0))
        br_freq_log = float(np.log1p(br_freq))

        # 3. Historical Activity Priors (Strictly from Training; 0.0 for cold-start unseen nodes)
        h_in_deg = float(np.log1p(priors.in_degrees.get(nid, 0)))
        h_out_deg = float(np.log1p(priors.out_degrees.get(nid, 0)))
        h_in_str = float(np.log1p(max(priors.in_strengths.get(nid, 0.0), 0.0)))
        h_out_str = float(np.log1p(max(priors.out_strengths.get(nid, 0.0), 0.0)))

        # 4. Current Observation Window Topology (computed from window_df)
        w_in_deg = float(np.log1p(win_in_deg.get(nid, 0)))
        w_out_deg = float(np.log1p(win_out_deg.get(nid, 0)))
        w_in_str = float(np.log1p(max(win_in_str.get(nid, 0.0), 0.0)))
        w_out_str = float(np.log1p(max(win_out_str.get(nid, 0.0), 0.0)))

        row = [
            is_ind, is_biz, is_shl, is_unk,
            has_br, br_freq_log,
            h_in_deg, h_out_deg, h_in_str, h_out_str,
            w_in_deg, w_out_deg, w_in_str, w_out_str,
        ]
        rows.append(row)

    return np.array(rows, dtype=np.float32)


def build_gnn_snapshot(
    window_df: pd.DataFrame,
    priors: HistoricalNodePriors,
    graph_context: GraphContext,
    feature_extractor: FeatureExtractor,
    split_name: str,
    amount_col: str = "amount_usd",
) -> GraphSnapshot:
    """
    Build a complete PyG GraphSnapshot for a chronological partition window.

    - Nodes: All unique entities transacting within window_df.
    - Edges: Unique directed (sender_id, receiver_id) pairs within window_df.
    - Edge Attributes: The 30 baseline PRISM features from FeatureExtractor.
    - Labels: Binary indicator (1 if any underlying transaction is fraud, else 0).
    - Edge Index: Directed forward flow [u -> v] and reverse flow [v -> u].
    """
    if window_df.empty:
        raise ValueError(f"Cannot build GraphSnapshot from empty partition '{split_name}'.")

    # 1. Establish deterministic active node mapping
    senders = window_df["sender_id"].unique()
    receivers = window_df["receiver_id"].unique()
    all_nodes = sorted(list(set(senders).union(set(receivers))))
    node_to_idx: Dict[str, int] = {nid: i for i, nid in enumerate(all_nodes)}

    # 2. Build Node Features [V, 14]
    x_matrix = build_node_feature_matrix(all_nodes, window_df, priors, amount_col=amount_col)
    x_tensor = torch.tensor(x_matrix, dtype=torch.float32)

    # 3. Extract Baseline 30 Edge Features
    logger.info(f"Extracting 30 baseline edge features for '{split_name}' ({len(window_df)} txns)...")
    edge_feats_df = feature_extractor.extract_features(
        transactions_df=window_df,
        context=graph_context,
        amount_col=amount_col,
    )

    # 4. Compute Edge Labels & Mapping
    label_map = (
        window_df.groupby(["sender_id", "receiver_id"])["is_fraud"]
        .any()
        .astype(int)
        .to_dict()
    )

    edge_keys: List[Tuple[str, str]] = []
    src_indices: List[int] = []
    dst_indices: List[int] = []
    labels: List[float] = []

    for edge_id_str in edge_feats_df.index:
        u, v = edge_id_str.split("->")
        edge_keys.append((u, v))
        src_indices.append(node_to_idx[u])
        dst_indices.append(node_to_idx[v])
        labels.append(float(label_map.get((u, v), 0)))

    src_t = torch.tensor(src_indices, dtype=torch.long)
    dst_t = torch.tensor(dst_indices, dtype=torch.long)

    # Forward edge_index [2, E] (Fund Flow direction u -> v)
    edge_index = torch.stack([src_t, dst_t], dim=0)

    # Reverse edge_index [2, E] (Incoming Counterparty citation v -> u)
    edge_index_rev = torch.stack([dst_t, src_t], dim=0)

    # Edge pairs [2, E] for endpoint embedding gathering
    edge_pairs = torch.stack([src_t, dst_t], dim=0)

    # Edge attributes [E, 30]
    edge_attr_np = edge_feats_df[BASELINE_FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    edge_attr = torch.tensor(edge_attr_np, dtype=torch.float32)

    # Labels [E]
    y_tensor = torch.tensor(labels, dtype=torch.float32)

    snapshot = GraphSnapshot(
        x=x_tensor,
        edge_index=edge_index,
        edge_index_rev=edge_index_rev,
        edge_attr=edge_attr,
        edge_pairs=edge_pairs,
        y=y_tensor,
        edge_keys=edge_keys,
        node_ids=all_nodes,
        split_name=split_name,
    )
    logger.info(f"Built {snapshot}")
    return snapshot


def build_all_gnn_snapshots(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    amount_col: str = "amount_usd",
) -> Tuple[GraphSnapshot, GraphSnapshot, GraphSnapshot]:
    """
    Master pipeline constructing Train, Validation, and Test GraphSnapshots
    under strict chronological information isolation.
    """
    logger.info("Computing historical priors and graph context from Train split...")
    priors = build_historical_priors(train_df, amount_col=amount_col)
    graph_context_train = build_graph_context(
        train_df,
        amount_col=amount_col,
        entity_types=priors.node_types,
    )
    feature_extractor = FeatureExtractor()

    train_snapshot = build_gnn_snapshot(
        window_df=train_df,
        priors=priors,
        graph_context=graph_context_train,
        feature_extractor=feature_extractor,
        split_name="train",
        amount_col=amount_col,
    )

    val_snapshot = build_gnn_snapshot(
        window_df=val_df,
        priors=priors,
        graph_context=graph_context_train,
        feature_extractor=feature_extractor,
        split_name="val",
        amount_col=amount_col,
    )

    test_snapshot = build_gnn_snapshot(
        window_df=test_df,
        priors=priors,
        graph_context=graph_context_train,
        feature_extractor=feature_extractor,
        split_name="test",
        amount_col=amount_col,
    )

    return train_snapshot, val_snapshot, test_snapshot
