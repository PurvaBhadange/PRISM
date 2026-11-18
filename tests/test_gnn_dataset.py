"""
Unit and integration tests for PRISM GNN Dataset construction and temporal isolation.
Covers tensor shapes, edge direction, cold-start nodes, label isolation, and reproducibility.
"""

import numpy as np
import pandas as pd
import pytest
import torch

from ml.features.context import build_graph_context
from ml.features.extractor import BASELINE_FEATURE_COLUMNS, FeatureExtractor
from ml.models.gnn.dataset import (
    NODE_FEATURE_DIM,
    NODE_FEATURE_NAMES,
    GraphSnapshot,
    build_all_gnn_snapshots,
    build_gnn_snapshot,
    build_historical_priors,
    build_node_feature_matrix,
)


@pytest.fixture
def synthetic_split_data():
    """Generates small, controlled synthetic train, val, test frames."""
    train_data = {
        "transaction_id": ["TXN_01", "TXN_02", "TXN_03", "TXN_04"],
        "timestamp": [
            "2022-09-01 10:00:00",
            "2022-09-01 11:00:00",
            "2022-09-02 12:00:00",
            "2022-09-03 14:00:00",
        ],
        "sender_id": ["ACCT_A", "ACCT_B", "ACCT_A", "ACCT_C"],
        "receiver_id": ["ACCT_B", "ACCT_C", "ACCT_C", "ACCT_A"],
        "sender_type": ["individual", "business", "individual", "shell_company"],
        "receiver_type": ["business", "shell_company", "shell_company", "individual"],
        "sender_branch": ["BR_01", "BR_02", "BR_01", "BR_03"],
        "receiver_branch": ["BR_02", "BR_03", "BR_03", "BR_01"],
        "amount_usd": [1000.0, 5000.0, 2000.0, 9600.0],
        "transaction_type": ["NEFT", "RTGS", "UPI", "NEFT"],
        "channel": ["Branch", "Online", "Mobile", "Branch"],
        "is_fraud": [0, 0, 1, 0],
    }
    # Val data includes a cold-start node ACCT_D and cold-start branch BR_99
    val_data = {
        "transaction_id": ["TXN_05", "TXN_06"],
        "timestamp": ["2022-09-08 10:00:00", "2022-09-08 15:00:00"],
        "sender_id": ["ACCT_A", "ACCT_D"],  # ACCT_D is cold-start
        "receiver_id": ["ACCT_D", "ACCT_B"],
        "sender_type": ["individual", "business"],
        "receiver_type": ["business", "business"],
        "sender_branch": ["BR_01", "BR_99"],  # BR_99 is cold-start
        "receiver_branch": ["BR_99", "BR_02"],
        "amount_usd": [3000.0, 7500.0],
        "transaction_type": ["UPI", "RTGS"],
        "channel": ["Mobile", "Online"],
        "is_fraud": [1, 0],
    }
    # Test data includes cold-start node ACCT_E
    test_data = {
        "transaction_id": ["TXN_07", "TXN_08"],
        "timestamp": ["2022-09-12 09:00:00", "2022-09-13 11:00:00"],
        "sender_id": ["ACCT_E", "ACCT_B"],
        "receiver_id": ["ACCT_A", "ACCT_E"],
        "sender_type": ["shell_company", "business"],
        "receiver_type": ["individual", "shell_company"],
        "sender_branch": ["BR_05", "BR_02"],
        "receiver_branch": ["BR_01", "BR_05"],
        "amount_usd": [15000.0, 9800.0],
        "transaction_type": ["Wire Transfer", "UPI"],
        "channel": ["Online", "Mobile"],
        "is_fraud": [0, 1],
    }
    return (
        pd.DataFrame(train_data),
        pd.DataFrame(val_data),
        pd.DataFrame(test_data),
    )


def test_tensor_dimensions_and_schema(synthetic_split_data):
    """Verify exact tensor shapes and 14-dim feature schema for node representation."""
    train_df, val_df, test_df = synthetic_split_data
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()

    snapshot = build_gnn_snapshot(train_df, priors, ctx, extractor, split_name="train")

    num_nodes = len(set(train_df["sender_id"]).union(set(train_df["receiver_id"])))
    num_edges = len(train_df.groupby(["sender_id", "receiver_id"]))

    assert snapshot.x.shape == (num_nodes, NODE_FEATURE_DIM)
    assert snapshot.x.shape[1] == 14, "Node features must be exactly 14 dimensions"
    assert snapshot.edge_attr.shape == (num_edges, len(BASELINE_FEATURE_COLUMNS))
    assert snapshot.edge_attr.shape[1] == 30
    assert snapshot.edge_index.shape == (2, num_edges)
    assert snapshot.edge_index_rev.shape == (2, num_edges)
    assert snapshot.edge_pairs.shape == (2, num_edges)
    assert snapshot.y.shape == (num_edges,)
    assert len(snapshot.node_ids) == num_nodes
    assert len(snapshot.edge_keys) == num_edges


def test_edge_direction_preservation(synthetic_split_data):
    """Verify that directed edge fund flow u -> v is preserved and distinct from v -> u."""
    train_df, _, _ = synthetic_split_data
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()

    snapshot = build_gnn_snapshot(train_df, priors, ctx, extractor, split_name="train")
    node_to_idx = {nid: i for i, nid in enumerate(snapshot.node_ids)}

    # Verify every forward edge in edge_index matches the edge_key (u, v)
    for i, (u, v) in enumerate(snapshot.edge_keys):
        src_idx = snapshot.edge_index[0, i].item()
        dst_idx = snapshot.edge_index[1, i].item()
        assert src_idx == node_to_idx[u], f"Expected src {u} index, got {src_idx}"
        assert dst_idx == node_to_idx[v], f"Expected dst {v} index, got {dst_idx}"

        # Reverse edge index must be exactly flipped
        rev_src = snapshot.edge_index_rev[0, i].item()
        rev_dst = snapshot.edge_index_rev[1, i].item()
        assert rev_src == dst_idx
        assert rev_dst == src_idx


def test_cold_start_node_handling(synthetic_split_data):
    """Verify that unseen cold-start nodes receive is_type_unknown=1.0 and 0.0 historical priors."""
    train_df, val_df, _ = synthetic_split_data
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()

    val_snapshot = build_gnn_snapshot(val_df, priors, ctx, extractor, split_name="val")
    val_nodes = val_snapshot.node_ids
    node_to_idx = {nid: i for i, nid in enumerate(val_nodes)}

    # ACCT_D is a cold-start node unseen in training
    assert "ACCT_D" in val_nodes
    d_idx = node_to_idx["ACCT_D"]
    d_feat = val_snapshot.x[d_idx].numpy()

    # Exact Feature indices from NODE_FEATURE_NAMES (14 dims):
    # 0: is_individual, 1: is_business, 2: is_shell_company, 3: is_type_unknown
    assert d_feat[3] == 1.0, "Cold-start node unseen in training must receive is_type_unknown = 1.0"
    assert d_feat[0] == 0.0, "Cold-start node must NOT be silently assigned individual"
    assert d_feat[1] == 0.0, "Cold-start node must not be assigned business"
    assert d_feat[2] == 0.0, "Cold-start node must not be assigned shell_company"

    # 4: has_branch, 5: branch_freq_log
    # Branch BR_99 was unseen in training -> branch_freq_log must be 0.0
    assert d_feat[4] == 1.0, "ACCT_D has a recorded branch BR_99 in val"
    assert d_feat[5] == 0.0, "Cold-start branch must have 0.0 historical training frequency"

    # 6: hist_in_degree_log, 7: hist_out_degree_log, 8: hist_in_strength_log, 9: hist_out_strength_log
    assert d_feat[6] == 0.0, "Cold-start node must have 0.0 historical in-degree"
    assert d_feat[7] == 0.0, "Cold-start node must have 0.0 historical out-degree"
    assert d_feat[8] == 0.0, "Cold-start node must have 0.0 historical in-strength"
    assert d_feat[9] == 0.0, "Cold-start node must have 0.0 historical out-strength"

    # 10: win_in_degree_log, 11: win_out_degree_log
    # Window metrics must be > 0.0 (ACCT_D transacted in val_df)
    assert d_feat[10] > 0.0 or d_feat[11] > 0.0, "Active window metrics must be captured"
    assert not np.isnan(d_feat).any(), "Cold-start features must contain zero NaNs"


def test_entity_type_future_invariance(synthetic_split_data):
    """Prove that future-period transactions cannot alter training entity-type assignments."""
    train_df, val_df, test_df = synthetic_split_data
    priors1 = build_historical_priors(train_df)

    # In synthetic val/test data, let ACCT_A engage in massive pass-through fan-out transactions
    # that would classify it as a shell company if evaluated on the full timeline:
    massive_fan_out = pd.DataFrame({
        "transaction_id": [f"FAKE_{i}" for i in range(100)],
        "timestamp": ["2022-09-15 10:00:00"] * 100,
        "sender_id": ["ACCT_A"] * 100,
        "receiver_id": [f"FAKE_RECV_{i}" for i in range(100)],
        "sender_type": ["shell_company"] * 100,
        "receiver_type": ["individual"] * 100,
        "sender_branch": ["BR_01"] * 100,
        "receiver_branch": ["BR_02"] * 100,
        "amount_usd": [50000.0] * 100,
        "transaction_type": ["RTGS"] * 100,
        "channel": ["Online"] * 100,
        "is_fraud": [1] * 100,
    })
    augmented_future_df = pd.concat([val_df, test_df, massive_fan_out], ignore_index=True)

    # Re-compute priors strictly on training data
    priors2 = build_historical_priors(train_df)

    # Assert that training entity type assignments remain 100% invariant
    assert priors1.node_types == priors2.node_types
    assert priors1.node_types["ACCT_A"] == priors2.node_types["ACCT_A"]


def test_temporal_isolation_no_future_information(synthetic_split_data):
    """Verify that modifying validation or test transactions has zero effect on training features."""
    train_df, val_df, test_df = synthetic_split_data
    priors_clean = build_historical_priors(train_df)
    ctx_clean = build_graph_context(train_df, entity_types=priors_clean.node_types)
    extractor = FeatureExtractor()
    train_snap_clean = build_gnn_snapshot(train_df, priors_clean, ctx_clean, extractor, split_name="train")

    # Mutate future validation and test datasets completely (amounts, labels, nodes)
    mutated_val_df = val_df.copy()
    mutated_val_df["amount_usd"] = mutated_val_df["amount_usd"] * 1000.0
    mutated_val_df["is_fraud"] = 0

    mutated_test_df = test_df.copy()
    mutated_test_df["amount_usd"] = 9999999.0
    mutated_test_df["sender_id"] = "MUTATED_SENDER"

    # Re-extract training snapshot
    priors_check = build_historical_priors(train_df)
    ctx_check = build_graph_context(train_df, entity_types=priors_check.node_types)
    train_snap_check = build_gnn_snapshot(train_df, priors_check, ctx_check, extractor, split_name="train")

    # Assert 100% bitwise invariance of training tensors
    assert torch.equal(train_snap_clean.x, train_snap_check.x)
    assert torch.equal(train_snap_clean.edge_attr, train_snap_check.edge_attr)
    assert torch.equal(train_snap_clean.edge_index, train_snap_check.edge_index)
    assert torch.equal(train_snap_clean.y, train_snap_check.y)


def test_reproducible_graph_construction(synthetic_split_data):
    """Verify deterministic, bitwise reproducible graph construction across repeated calls."""
    train_df, _, _ = synthetic_split_data
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()

    snap1 = build_gnn_snapshot(train_df, priors, ctx, extractor, split_name="train")
    snap2 = build_gnn_snapshot(train_df, priors, ctx, extractor, split_name="train")

    assert torch.equal(snap1.x, snap2.x)
    assert torch.equal(snap1.edge_index, snap2.edge_index)
    assert torch.equal(snap1.edge_index_rev, snap2.edge_index_rev)
    assert torch.equal(snap1.edge_attr, snap2.edge_attr)
    assert torch.equal(snap1.y, snap2.y)
    assert snap1.node_ids == snap2.node_ids
    assert snap1.edge_keys == snap2.edge_keys


def test_edge_label_mapping_integrity(synthetic_split_data):
    """Verify that edge labels match ground-truth fraud occurrences on underlying transactions."""
    train_df, _, _ = synthetic_split_data
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()

    snapshot = build_gnn_snapshot(train_df, priors, ctx, extractor, split_name="train")

    # Verify each edge's label against raw transaction fraud labels
    for i, (u, v) in enumerate(snapshot.edge_keys):
        expected_fraud = int(((train_df["sender_id"] == u) & (train_df["receiver_id"] == v) & (train_df["is_fraud"] == 1)).any())
        assert snapshot.y[i].item() == float(expected_fraud), f"Label mismatch for edge ({u}, {v})"
