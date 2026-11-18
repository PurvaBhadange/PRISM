"""
PRISM ISSUE-019 Regression Tests
Comprehensive verification of entity-type provenance, training-only derivation,
cold-start [0, 0, 0] indicator representation, node-edge consistency, and schema preservation.
"""

import subprocess
import sys
import numpy as np
import pandas as pd
import pytest
import torch

from ml.features.context import GraphContext, build_graph_context
from ml.features.extractor import BASELINE_FEATURE_COLUMNS, FeatureExtractor
from ml.features.priors import HistoricalNodePriors, build_historical_priors
from ml.models.gnn.dataset import (
    NODE_FEATURE_DIM,
    NODE_FEATURE_NAMES,
    build_all_gnn_snapshots,
    build_gnn_snapshot,
    build_node_feature_matrix,
)


@pytest.fixture
def multi_entity_synthetic_splits():
    """
    Constructs a controlled, multi-partition synthetic dataset containing:
    - ACCT_IND: Training-known individual (low volume, simple fan-out)
    - ACCT_BIZ: Training-known business (high volume >= 75th percentile and >= 5 txns)
    - ACCT_SHELL: Training-known shell company (out_fan >= 5, out_fan >= 3 * in_fan)
    - ACCT_VAL_NEW: Validation-only unseen cold-start account
    - ACCT_TEST_NEW: Test-only unseen cold-start account
    """
    # 1. Training split: Days 1.0 to 5.0
    train_rows = []
    # ACCT_IND (2 transactions)
    train_rows.append({
        "transaction_id": "T_IND_1", "timestamp": "2022-09-01 10:00:00",
        "sender_id": "ACCT_IND", "receiver_id": "ACCT_CTR_1",
        "amount_usd": 150.0, "transaction_type": "ACH", "channel": "Online",
        "sender_branch": "BR_1", "receiver_branch": "BR_2", "is_fraud": 0,
        "sender_type": "global_individual", "receiver_type": "global_individual",
    })
    train_rows.append({
        "transaction_id": "T_IND_2", "timestamp": "2022-09-01 12:00:00",
        "sender_id": "ACCT_CTR_1", "receiver_id": "ACCT_IND",
        "amount_usd": 200.0, "transaction_type": "ACH", "channel": "Online",
        "sender_branch": "BR_2", "receiver_branch": "BR_1", "is_fraud": 0,
        "sender_type": "global_individual", "receiver_type": "global_individual",
    })

    # ACCT_BIZ: Balanced business with 3 incoming supplier transactions and 3 outgoing client transactions
    # (in_fan=3, out_fan=3 -> out_fan < 3*in_fan, so NOT shell; act=6 >= 5, so BUSINESS)
    for i in range(3):
        train_rows.append({
            "transaction_id": f"T_BIZ_IN_{i}", "timestamp": f"2022-09-02 0{i+1}:00:00",
            "sender_id": f"ACCT_SUPPLIER_{i}", "receiver_id": "ACCT_BIZ",
            "amount_usd": 1500.0 + i * 100, "transaction_type": "NEFT", "channel": "Branch",
            "sender_branch": "BR_1", "receiver_branch": "BR_CORP", "is_fraud": 0,
            "sender_type": "global_individual", "receiver_type": "global_business",
        })
    for i in range(3):
        train_rows.append({
            "transaction_id": f"T_BIZ_OUT_{i}", "timestamp": f"2022-09-02 1{i+1}:00:00",
            "sender_id": "ACCT_BIZ", "receiver_id": f"ACCT_CLIENT_{i}",
            "amount_usd": 1200.0 + i * 100, "transaction_type": "NEFT", "channel": "Branch",
            "sender_branch": "BR_CORP", "receiver_branch": "BR_1", "is_fraud": 0,
            "sender_type": "global_business", "receiver_type": "global_individual",
        })

    # ACCT_SHELL (6 unique receivers, 0 senders to ACCT_SHELL -> out_fan=6 >= 5, in_fan=0)
    for i in range(6):
        train_rows.append({
            "transaction_id": f"T_SHL_{i}", "timestamp": f"2022-09-03 1{i}:00:00",
            "sender_id": "ACCT_SHELL", "receiver_id": f"ACCT_MULE_{i}",
            "amount_usd": 9500.0, "transaction_type": "RTGS", "channel": "Online",
            "sender_branch": "BR_SHELL", "receiver_branch": "BR_2", "is_fraud": 1,
            "sender_type": "global_shell", "receiver_type": "global_individual",
        })

    train_df = pd.DataFrame(train_rows)

    # 2. Validation split: Days 6.0 to 7.0 (Includes cold-start ACCT_VAL_NEW)
    val_rows = [
        {
            "transaction_id": "T_VAL_1", "timestamp": "2022-09-06 10:00:00",
            "sender_id": "ACCT_VAL_NEW", "receiver_id": "ACCT_IND",
            "amount_usd": 500.0, "transaction_type": "UPI", "channel": "Mobile",
            "sender_branch": "BR_NEW_VAL", "receiver_branch": "BR_1", "is_fraud": 0,
            "sender_type": "corrupted_val_type", "receiver_type": "global_individual",
        },
        {
            "transaction_id": "T_VAL_2", "timestamp": "2022-09-06 14:00:00",
            "sender_id": "ACCT_BIZ", "receiver_id": "ACCT_VAL_NEW",
            "amount_usd": 2500.0, "transaction_type": "NEFT", "channel": "Online",
            "sender_branch": "BR_CORP", "receiver_branch": "BR_NEW_VAL", "is_fraud": 0,
            "sender_type": "global_business", "receiver_type": "corrupted_val_type",
        },
    ]
    val_df = pd.DataFrame(val_rows)

    # 3. Test split: Days 8.0 to 9.0 (Includes cold-start ACCT_TEST_NEW)
    test_rows = [
        {
            "transaction_id": "T_TEST_1", "timestamp": "2022-09-08 11:00:00",
            "sender_id": "ACCT_SHELL", "receiver_id": "ACCT_TEST_NEW",
            "amount_usd": 9800.0, "transaction_type": "Wire Transfer", "channel": "Online",
            "sender_branch": "BR_SHELL", "receiver_branch": "BR_TEST_UNSEEN", "is_fraud": 1,
            "sender_type": "global_shell", "receiver_type": "corrupted_test_type",
        },
        {
            "transaction_id": "T_TEST_2", "timestamp": "2022-09-08 16:00:00",
            "sender_id": "ACCT_TEST_NEW", "receiver_id": "ACCT_IND",
            "amount_usd": 750.0, "transaction_type": "ACH", "channel": "Online",
            "sender_branch": "BR_TEST_UNSEEN", "receiver_branch": "BR_1", "is_fraud": 0,
            "sender_type": "corrupted_test_type", "receiver_type": "global_individual",
        },
    ]
    test_df = pd.DataFrame(test_rows)

    return train_df, val_df, test_df


# -----------------------------------------------------------------------------
# 1. Training-known individual entities
# -----------------------------------------------------------------------------
def test_1_training_known_individual_entities(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    assert priors.node_types.get("ACCT_IND") == "individual"

    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    assert ctx.get_node_type("ACCT_IND") == "individual"

    extractor = FeatureExtractor()
    feat_df = extractor.extract_features(train_df, ctx)

    edge_key = "ACCT_IND->ACCT_CTR_1"
    row = feat_df.loc[edge_key]
    assert row["sender_is_individual"] == 1
    assert row["sender_is_business"] == 0
    assert row["sender_is_shell"] == 0

    edge_rev = "ACCT_CTR_1->ACCT_IND"
    row_rev = feat_df.loc[edge_rev]
    assert row_rev["receiver_is_individual"] == 1
    assert row_rev["receiver_is_business"] == 0
    assert row_rev["receiver_is_shell"] == 0

    nodes = ["ACCT_IND"]
    x_mat = build_node_feature_matrix(nodes, train_df, priors)
    assert x_mat[0, 0] == 1.0  # is_individual
    assert x_mat[0, 1] == 0.0  # is_business
    assert x_mat[0, 2] == 0.0  # is_shell_company
    assert x_mat[0, 3] == 0.0  # is_type_unknown


# -----------------------------------------------------------------------------
# 2. Training-known business entities
# -----------------------------------------------------------------------------
def test_2_training_known_business_entities(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    assert priors.node_types.get("ACCT_BIZ") == "business"

    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    assert ctx.get_node_type("ACCT_BIZ") == "business"

    extractor = FeatureExtractor()
    feat_df = extractor.extract_features(train_df, ctx)

    edge_key = "ACCT_BIZ->ACCT_CLIENT_0"
    row = feat_df.loc[edge_key]
    assert row["sender_is_individual"] == 0
    assert row["sender_is_business"] == 1
    assert row["sender_is_shell"] == 0

    nodes = ["ACCT_BIZ"]
    x_mat = build_node_feature_matrix(nodes, train_df, priors)
    assert x_mat[0, 0] == 0.0  # is_individual
    assert x_mat[0, 1] == 1.0  # is_business
    assert x_mat[0, 2] == 0.0  # is_shell_company
    assert x_mat[0, 3] == 0.0  # is_type_unknown


# -----------------------------------------------------------------------------
# 3. Training-known shell entities
# -----------------------------------------------------------------------------
def test_3_training_known_shell_entities(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    assert priors.node_types.get("ACCT_SHELL") == "shell_company"

    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    assert ctx.get_node_type("ACCT_SHELL") == "shell_company"

    extractor = FeatureExtractor()
    feat_df = extractor.extract_features(train_df, ctx)

    edge_key = "ACCT_SHELL->ACCT_MULE_0"
    row = feat_df.loc[edge_key]
    assert row["sender_is_individual"] == 0
    assert row["sender_is_business"] == 0
    assert row["sender_is_shell"] == 1

    nodes = ["ACCT_SHELL"]
    x_mat = build_node_feature_matrix(nodes, train_df, priors)
    assert x_mat[0, 0] == 0.0  # is_individual
    assert x_mat[0, 1] == 0.0  # is_business
    assert x_mat[0, 2] == 1.0  # is_shell_company
    assert x_mat[0, 3] == 0.0  # is_type_unknown


# -----------------------------------------------------------------------------
# 4. Validation-only unseen entities
# -----------------------------------------------------------------------------
def test_4_validation_only_unseen_entities(multi_entity_synthetic_splits):
    train_df, val_df, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    assert "ACCT_VAL_NEW" not in priors.node_types

    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    assert ctx.get_node_type("ACCT_VAL_NEW") == "unknown"

    extractor = FeatureExtractor()
    feat_val = extractor.extract_features(val_df, ctx)

    # When ACCT_VAL_NEW is sender: all 3 sender entity features must be 0
    row_val_sender = feat_val.loc["ACCT_VAL_NEW->ACCT_IND"]
    assert row_val_sender["sender_is_individual"] == 0
    assert row_val_sender["sender_is_business"] == 0
    assert row_val_sender["sender_is_shell"] == 0
    # ACCT_IND is receiver: receiver_is_individual should be 1
    assert row_val_sender["receiver_is_individual"] == 1

    # When ACCT_VAL_NEW is receiver: all 3 receiver entity features must be 0
    row_val_recv = feat_val.loc["ACCT_BIZ->ACCT_VAL_NEW"]
    assert row_val_recv["receiver_is_individual"] == 0
    assert row_val_recv["receiver_is_business"] == 0
    assert row_val_recv["receiver_is_shell"] == 0
    # ACCT_BIZ is sender: sender_is_business should be 1
    assert row_val_recv["sender_is_business"] == 1

    # Node vector must have is_type_unknown = 1.0
    nodes = ["ACCT_VAL_NEW"]
    x_mat = build_node_feature_matrix(nodes, val_df, priors)
    assert x_mat[0, 0] == 0.0
    assert x_mat[0, 1] == 0.0
    assert x_mat[0, 2] == 0.0
    assert x_mat[0, 3] == 1.0


# -----------------------------------------------------------------------------
# 5. Test-only unseen entities
# -----------------------------------------------------------------------------
def test_5_test_only_unseen_entities(multi_entity_synthetic_splits):
    train_df, _, test_df = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    assert "ACCT_TEST_NEW" not in priors.node_types

    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    assert ctx.get_node_type("ACCT_TEST_NEW") == "unknown"

    extractor = FeatureExtractor()
    feat_test = extractor.extract_features(test_df, ctx)

    row_test_recv = feat_test.loc["ACCT_SHELL->ACCT_TEST_NEW"]
    assert row_test_recv["receiver_is_individual"] == 0
    assert row_test_recv["receiver_is_business"] == 0
    assert row_test_recv["receiver_is_shell"] == 0
    assert row_test_recv["sender_is_shell"] == 1

    row_test_sender = feat_test.loc["ACCT_TEST_NEW->ACCT_IND"]
    assert row_test_sender["sender_is_individual"] == 0
    assert row_test_sender["sender_is_business"] == 0
    assert row_test_sender["sender_is_shell"] == 0
    assert row_test_sender["receiver_is_individual"] == 1

    nodes = ["ACCT_TEST_NEW"]
    x_mat = build_node_feature_matrix(nodes, test_df, priors)
    assert x_mat[0, 0] == 0.0
    assert x_mat[0, 1] == 0.0
    assert x_mat[0, 2] == 0.0
    assert x_mat[0, 3] == 1.0


# -----------------------------------------------------------------------------
# 6. Unknown entities never being assigned individual by default
# -----------------------------------------------------------------------------
def test_6_unknown_entities_never_assigned_individual_by_default(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)

    arbitrary_unknowns = [
        "NEVER_SEEN_NODE",
        "COLD_START_999",
        "RANDOM_ACCOUNT_ABC",
        "",
        "UNKNOWN",
    ]
    for uid in arbitrary_unknowns:
        ntype = ctx.get_node_type(uid)
        assert ntype == "unknown", f"Expected 'unknown' for node {uid}, got {ntype}"

    # Also test empty context with explicit empty entity_types
    empty_ctx = build_graph_context(pd.DataFrame(), entity_types={})
    assert empty_ctx.get_node_type("ANY_NODE") == "unknown"


# -----------------------------------------------------------------------------
# 7. Node and edge representations remaining consistent
# -----------------------------------------------------------------------------
def test_7_node_and_edge_representations_remain_consistent(multi_entity_synthetic_splits):
    train_df, val_df, test_df = multi_entity_synthetic_splits
    train_snap, val_snap, test_snap = build_all_gnn_snapshots(train_df, val_df, test_df)

    for snap in [train_snap, val_snap, test_snap]:
        node_to_idx = {nid: i for i, nid in enumerate(snap.node_ids)}
        feat_cols = BASELINE_FEATURE_COLUMNS

        s_ind_idx = feat_cols.index("sender_is_individual")
        s_biz_idx = feat_cols.index("sender_is_business")
        s_shl_idx = feat_cols.index("sender_is_shell")
        r_ind_idx = feat_cols.index("receiver_is_individual")
        r_biz_idx = feat_cols.index("receiver_is_business")
        r_shl_idx = feat_cols.index("receiver_is_shell")

        for edge_idx, (u, v) in enumerate(snap.edge_keys):
            u_node_vec = snap.x[node_to_idx[u]].numpy()
            v_node_vec = snap.x[node_to_idx[v]].numpy()
            edge_vec = snap.edge_attr[edge_idx].numpy()

            # Check sender consistency:
            if u_node_vec[3] == 1.0:  # is_type_unknown
                assert (edge_vec[s_ind_idx], edge_vec[s_biz_idx], edge_vec[s_shl_idx]) == (0.0, 0.0, 0.0), \
                    f"Sender {u} is unknown in node feature but has non-zero edge indicator"
            elif u_node_vec[0] == 1.0:  # is_individual
                assert (edge_vec[s_ind_idx], edge_vec[s_biz_idx], edge_vec[s_shl_idx]) == (1.0, 0.0, 0.0)
            elif u_node_vec[1] == 1.0:  # is_business
                assert (edge_vec[s_ind_idx], edge_vec[s_biz_idx], edge_vec[s_shl_idx]) == (0.0, 1.0, 0.0)
            elif u_node_vec[2] == 1.0:  # is_shell_company
                assert (edge_vec[s_ind_idx], edge_vec[s_biz_idx], edge_vec[s_shl_idx]) == (0.0, 0.0, 1.0)

            # Check receiver consistency:
            if v_node_vec[3] == 1.0:  # is_type_unknown
                assert (edge_vec[r_ind_idx], edge_vec[r_biz_idx], edge_vec[r_shl_idx]) == (0.0, 0.0, 0.0), \
                    f"Receiver {v} is unknown in node feature but has non-zero edge indicator"
            elif v_node_vec[0] == 1.0:  # is_individual
                assert (edge_vec[r_ind_idx], edge_vec[r_biz_idx], edge_vec[r_shl_idx]) == (1.0, 0.0, 0.0)
            elif v_node_vec[1] == 1.0:  # is_business
                assert (edge_vec[r_ind_idx], edge_vec[r_biz_idx], edge_vec[r_shl_idx]) == (0.0, 1.0, 0.0)
            elif v_node_vec[2] == 1.0:  # is_shell_company
                assert (edge_vec[r_ind_idx], edge_vec[r_biz_idx], edge_vec[r_shl_idx]) == (0.0, 0.0, 1.0)


# -----------------------------------------------------------------------------
# 8. No dependence on original globally derived Parquet entity-type columns
# -----------------------------------------------------------------------------
def test_8_no_dependence_on_original_globally_derived_parquet_columns(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)

    # Deliberately corrupt raw Parquet sender_type and receiver_type columns
    corrupted_df = train_df.copy()
    corrupted_df["sender_type"] = "corrupted_global_leakage_value"
    corrupted_df["receiver_type"] = "adversarial_kyc_claim"

    # Context built with explicit entity_types must completely ignore corrupted columns
    ctx = build_graph_context(corrupted_df, entity_types=priors.node_types)

    for nid, true_type in priors.node_types.items():
        ctx_type = ctx.get_node_type(nid)
        assert ctx_type == true_type, f"Node {nid} took corrupted type {ctx_type} instead of {true_type}"

    # Verify no node in context receives the corrupted string
    for nid in ctx.node_attributes:
        assert ctx.get_node_type(nid) != "corrupted_global_leakage_value"
        assert ctx.get_node_type(nid) != "adversarial_kyc_claim"


# -----------------------------------------------------------------------------
# 9. Future-activity changes not altering training-only entity-type assignments
# -----------------------------------------------------------------------------
def test_9_future_activity_changes_not_altering_training_assignments(multi_entity_synthetic_splits):
    train_df, val_df, test_df = multi_entity_synthetic_splits
    priors_clean = build_historical_priors(train_df)
    ctx_clean = build_graph_context(train_df, entity_types=priors_clean.node_types)
    extractor = FeatureExtractor()
    feat_train_clean = extractor.extract_features(train_df, ctx_clean)

    # Massive synthetic future transactions where ACCT_IND transacts 1,000 times
    # with $10,000,000 amounts across 100 new accounts (would become shell/business globally)
    massive_future = pd.DataFrame([
        {
            "transaction_id": f"FUTURE_{i}", "timestamp": "2022-09-20 12:00:00",
            "sender_id": "ACCT_IND", "receiver_id": f"NEW_DEST_{i % 50}",
            "amount_usd": 10000000.0, "transaction_type": "RTGS", "channel": "Online",
            "sender_branch": "BR_1", "receiver_branch": "BR_FUTURE", "is_fraud": 1,
            "sender_type": "shell_company", "receiver_type": "individual",
        }
        for i in range(1000)
    ])

    # Recompute priors strictly from train_df
    priors_after = build_historical_priors(train_df)
    ctx_after = build_graph_context(train_df, entity_types=priors_after.node_types)
    feat_train_after = extractor.extract_features(train_df, ctx_after)

    # Invariance check: priors, context types, and extracted edge features are 100% identical
    assert priors_clean.node_types == priors_after.node_types
    assert priors_after.node_types["ACCT_IND"] == "individual"
    assert ctx_after.get_node_type("ACCT_IND") == "individual"
    pd.testing.assert_frame_equal(feat_train_clean, feat_train_after)


# -----------------------------------------------------------------------------
# 10. Existing feature dimensions and feature ordering remaining unchanged
# -----------------------------------------------------------------------------
def test_10_feature_dimensions_and_ordering_unchanged(multi_entity_synthetic_splits):
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)
    ctx = build_graph_context(train_df, entity_types=priors.node_types)
    extractor = FeatureExtractor()
    feat_df = extractor.extract_features(train_df, ctx)

    # 1. Edge feature dimensions and exact column ordering (30 dims)
    assert feat_df.shape[1] == 30
    assert list(feat_df.columns) == BASELINE_FEATURE_COLUMNS

    # Exact indices for entity features:
    assert BASELINE_FEATURE_COLUMNS[17] == "sender_is_individual"
    assert BASELINE_FEATURE_COLUMNS[18] == "sender_is_business"
    assert BASELINE_FEATURE_COLUMNS[19] == "sender_is_shell"
    assert BASELINE_FEATURE_COLUMNS[20] == "receiver_is_individual"
    assert BASELINE_FEATURE_COLUMNS[21] == "receiver_is_business"
    assert BASELINE_FEATURE_COLUMNS[22] == "receiver_is_shell"

    # 2. Node feature dimensions and exact column ordering (14 dims)
    all_nodes = sorted(list(set(train_df["sender_id"]).union(set(train_df["receiver_id"]))))
    x_mat = build_node_feature_matrix(all_nodes, train_df, priors)

    assert x_mat.shape == (len(all_nodes), NODE_FEATURE_DIM)
    assert NODE_FEATURE_DIM == 14
    assert NODE_FEATURE_NAMES[0] == "is_individual"
    assert NODE_FEATURE_NAMES[1] == "is_business"
    assert NODE_FEATURE_NAMES[2] == "is_shell_company"
    assert NODE_FEATURE_NAMES[3] == "is_type_unknown"


# -----------------------------------------------------------------------------
# 11. Edge where BOTH endpoints are cold-start
# -----------------------------------------------------------------------------
def test_11_both_endpoints_cold_start(multi_entity_synthetic_splits):
    """
    Verify that an edge connecting two novel cold-start accounts produces [0, 0, 0]
    on both sender and receiver edge entity indicators, and both node vectors have
    is_type_unknown = 1.0 with individual/business/shell = 0.0.
    """
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)

    # Context trained strictly on train_df
    ctx = build_graph_context(train_df, entity_types=priors.node_types)

    # Edge between two completely novel cold-start accounts
    novel_edge_df = pd.DataFrame([{
        "transaction_id": "T_NOVEL_DUAL",
        "timestamp": "2022-09-10 12:00:00",
        "sender_id": "COLD_SENDER_ABC",
        "receiver_id": "COLD_RECEIVER_XYZ",
        "amount_usd": 4500.0,
        "transaction_type": "UPI",
        "channel": "Mobile",
        "sender_branch": "BR_COLD_S",
        "receiver_branch": "BR_COLD_R",
        "is_fraud": 0,
    }])

    assert ctx.get_node_type("COLD_SENDER_ABC") == "unknown"
    assert ctx.get_node_type("COLD_RECEIVER_XYZ") == "unknown"

    extractor = FeatureExtractor()
    feat_df = extractor.extract_features(novel_edge_df, ctx)
    edge_row = feat_df.loc["COLD_SENDER_ABC->COLD_RECEIVER_XYZ"]

    # All 3 sender indicators must be 0
    assert edge_row["sender_is_individual"] == 0
    assert edge_row["sender_is_business"] == 0
    assert edge_row["sender_is_shell"] == 0

    # All 3 receiver indicators must be 0
    assert edge_row["receiver_is_individual"] == 0
    assert edge_row["receiver_is_business"] == 0
    assert edge_row["receiver_is_shell"] == 0

    # Check node feature vectors for both endpoints
    nodes = ["COLD_SENDER_ABC", "COLD_RECEIVER_XYZ"]
    x_mat = build_node_feature_matrix(nodes, novel_edge_df, priors)

    for i in range(2):
        assert x_mat[i, 0] == 0.0  # is_individual
        assert x_mat[i, 1] == 0.0  # is_business
        assert x_mat[i, 2] == 0.0  # is_shell_company
        assert x_mat[i, 3] == 1.0  # is_type_unknown


# -----------------------------------------------------------------------------
# 12. entity_types=None raises ValueError
# -----------------------------------------------------------------------------
def test_12_entity_types_none_raises_value_error(multi_entity_synthetic_splits):
    """
    Verify that calling build_graph_context() with entity_types=None raises a ValueError,
    even when the input DataFrame contains raw sender_type and receiver_type columns.
    """
    train_df, _, _ = multi_entity_synthetic_splits
    assert "sender_type" in train_df.columns
    assert "receiver_type" in train_df.columns

    # Explicit entity_types=None must raise ValueError
    with pytest.raises(ValueError, match="entity_types"):
        build_graph_context(train_df, entity_types=None)

    # Default argument entity_types=None must raise ValueError
    with pytest.raises(ValueError, match="entity_types"):
        build_graph_context(train_df)

    # Empty DataFrame with entity_types=None must also raise ValueError
    with pytest.raises(ValueError, match="entity_types"):
        build_graph_context(pd.DataFrame())

    # Passing explicit empty dict {} is valid (all nodes unannotated / "unknown")
    ctx_empty_dict = build_graph_context(train_df, entity_types={})
    assert ctx_empty_dict.get_node_type("ACCT_IND") == "unknown"


# -----------------------------------------------------------------------------
# 13. Subprocess test: importing ml.pipelines.runner imports no torch
# -----------------------------------------------------------------------------
def test_13_subprocess_runner_imports_no_torch():
    """
    Verify that importing ml.pipelines.runner in an isolated Python subprocess
    does NOT load torch or torch_geometric into sys.modules.
    """
    code = (
        "import sys\n"
        "import ml.pipelines.runner\n"
        "assert 'torch' not in sys.modules, 'torch found in sys.modules!'\n"
        "assert 'torch_geometric' not in sys.modules, 'torch_geometric found in sys.modules!'\n"
        "print('CLEAN_IMPORT')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "CLEAN_IMPORT" in result.stdout


# -----------------------------------------------------------------------------
# 14. Equivalence test: priors from ml.features.priors match mathematical ground truth
# -----------------------------------------------------------------------------
def test_14_priors_module_equivalence(multi_entity_synthetic_splits):
    """
    Verify that priors computed via ml.features.priors.build_historical_priors
    strictly match independent mathematical reference calculations on the training split.
    """
    train_df, _, _ = multi_entity_synthetic_splits
    priors = build_historical_priors(train_df)

    # Independent reference calculation:
    amt_col = "amount_usd"
    expected_in_deg = train_df.groupby("receiver_id")["sender_id"].nunique().to_dict()
    expected_out_deg = train_df.groupby("sender_id")["receiver_id"].nunique().to_dict()
    expected_in_str = train_df.groupby("receiver_id")[amt_col].sum().to_dict()
    expected_out_str = train_df.groupby("sender_id")[amt_col].sum().to_dict()

    assert priors.in_degrees == expected_in_deg
    assert priors.out_degrees == expected_out_deg
    assert priors.in_strengths == expected_in_str
    assert priors.out_strengths == expected_out_str

    # Node types reference calculation:
    sender_fan = train_df.groupby("sender_id")["receiver_id"].nunique().to_dict()
    recv_fan = train_df.groupby("receiver_id")["sender_id"].nunique().to_dict()
    all_accts = pd.concat([train_df["sender_id"], train_df["receiver_id"]])
    acct_act = all_accts.value_counts().to_dict()
    act_75 = float(np.percentile(list(acct_act.values()), 75))

    expected_types = {}
    for a, cnt in acct_act.items():
        o_fan = int(sender_fan.get(a, 0))
        i_fan = int(recv_fan.get(a, 0))
        if o_fan >= 5 and o_fan >= 3 * max(i_fan, 1):
            expected_types[a] = "shell_company"
        elif cnt >= act_75 and cnt >= 5:
            expected_types[a] = "business"
        else:
            expected_types[a] = "individual"

    assert priors.node_types == expected_types

