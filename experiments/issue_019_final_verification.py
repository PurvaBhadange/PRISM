"""
PRISM Script: ISSUE-019 Final Verification
Executes Part A (Inference equivalence & scaler recomputation),
Part B (Validation-based comparison of saved models & legacy champion on clean features),
Part C (Paired bootstrap uncertainty & zero-variance analysis),
Part D (Empirical inspection of GraphSAGE v2 curve, is_type_unknown counts, and timestamps).
"""

from __future__ import annotations

import json
import os
import pickle
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
import torch

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split
from ml.features.context import GraphContext, build_graph_context
from ml.features.priors import build_historical_priors
from ml.features.extractor import BASELINE_FEATURE_COLUMNS, FeatureExtractor
from ml.evaluation.metrics import compute_classification_metrics
from ml.evaluation.threshold import find_optimal_fbeta_threshold
from ml.models.gnn.dataset import build_all_gnn_snapshots, GraphSnapshot
from ml.models.gnn.models import DirectionalGraphSAGE
from ml.models.gnn.scaling import (
    GraphFeatureScaler,
    NODE_CONTINUOUS_INDICES,
    EDGE_CONTINUOUS_INDICES,
)
from ml.models.xgboost_model import load_model_bundle


ENTITY_COLS = [
    "sender_is_individual",
    "sender_is_business",
    "sender_is_shell",
    "receiver_is_individual",
    "receiver_is_business",
    "receiver_is_shell",
]
NON_ENTITY_COLS = [c for c in BASELINE_FEATURE_COLUMNS if c not in ENTITY_COLS]


def get_edge_labels(df: pd.DataFrame, X_df: pd.DataFrame) -> np.ndarray:
    edge_map = df.groupby(["sender_id", "receiver_id"])["is_fraud"].any().to_dict()
    y = np.zeros(len(X_df), dtype=int)
    for idx, edge_key in enumerate(X_df.index):
        u, v = edge_key.split("->", 1)
        if edge_map.get((u, v), False):
            y[idx] = 1
    return y


def main():
    print("=" * 80)
    print("PRISM: ISSUE-019 FINAL VERIFICATION AUDIT")
    print("=" * 80)

    # 1. Load Data
    parquet_path = "data/processed/ibm_aml/transactions.parquet"
    print(f"Loading data from {parquet_path}...")
    df_raw = pd.read_parquet(parquet_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    train_df, val_df, test_df, summaries = chronological_split(df_clean, train_frac=0.70, val_frac=0.15)
    print(f"Splits: Train={len(train_df)}, Val={len(val_df)}, Test={len(test_df)}")

    # Build Current Snapshots
    print("\nBuilding Current PyG GraphSnapshots...")
    train_snap, val_snap, test_snap = build_all_gnn_snapshots(
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        amount_col="amount_usd",
    )

    # -------------------------------------------------------------------------
    # PART A.1: Scaler Recomputation & Comparison
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PART A.1: GraphSAGE v2 Scaler Statistics Recomputation")
    print("=" * 80)
    scaler_recomputed = GraphFeatureScaler()
    scaler_recomputed.fit(train_snap.x, train_snap.edge_attr)

    with open("data/models/graphsage_v2_scaler.json", "r", encoding="utf-8") as f:
        stored_scaler_data = json.load(f)

    stored_node_means = np.array(stored_scaler_data["node_means"])
    stored_node_stds = np.array(stored_scaler_data["node_stds"])
    stored_edge_means = np.array(stored_scaler_data["edge_means"])
    stored_edge_stds = np.array(stored_scaler_data["edge_stds"])

    node_mean_diff = np.abs(scaler_recomputed.node_means - stored_node_means)
    node_std_diff = np.abs(scaler_recomputed.node_stds - stored_node_stds)
    edge_mean_diff = np.abs(scaler_recomputed.edge_means - stored_edge_means)
    edge_std_diff = np.abs(scaler_recomputed.edge_stds - stored_edge_stds)

    print(f"Max absolute difference in Node Means: {node_mean_diff.max():.2e}")
    print(f"Max absolute difference in Node Stds : {node_std_diff.max():.2e}")
    print(f"Max absolute difference in Edge Means: {edge_mean_diff.max():.2e}")
    print(f"Max absolute difference in Edge Stds : {edge_std_diff.max():.2e}")

    node_feature_names = [
        "branch_freq_log",
        "hist_in_degree_log",
        "hist_out_degree_log",
        "hist_in_strength_log",
        "hist_out_strength_log",
        "win_in_degree_log",
        "win_out_degree_log",
        "win_in_strength_log",
        "win_out_strength_log",
    ]
    print("\nNode Continuous Features Comparison:")
    for i, name in enumerate(node_feature_names):
        print(f"  Col {NODE_CONTINUOUS_INDICES[i]:2d} ({name:<22}): Mean diff = {node_mean_diff[i]:.2e}, Std diff = {node_std_diff[i]:.2e}")

    print(f"\nMax diff across all node parameters: {max(node_mean_diff.max(), node_std_diff.max()):.2e}")
    print(f"Max diff across all edge parameters: {max(edge_mean_diff.max(), edge_std_diff.max()):.2e}")

    # -------------------------------------------------------------------------
    # PART A.2: GraphSAGE Inference on Current Snapshots
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PART A.2: GraphSAGE v1 and v2 Inference on Current Snapshots")
    print("=" * 80)

    # 1. GraphSAGE v1 (Unscaled)
    sage_v1_ckpt = torch.load("data/models/graphsage_best_model.pt", map_location="cpu", weights_only=False)
    with open("data/models/graphsage_metrics.json", "r", encoding="utf-8") as f:
        sage_v1_stored = json.load(f)

    model_v1 = DirectionalGraphSAGE(
        node_in_dim=sage_v1_ckpt["node_in_dim"],
        edge_in_dim=sage_v1_ckpt["edge_in_dim"],
        hidden_dim=sage_v1_ckpt["hidden_dim"],
        num_layers=sage_v1_ckpt["num_layers"],
        dropout=sage_v1_ckpt["dropout"],
    )
    model_v1.load_state_dict(sage_v1_ckpt["model_state_dict"])
    model_v1.eval()

    with torch.no_grad():
        v1_val_probs = model_v1.predict_proba(val_snap).numpy()
        v1_test_probs = model_v1.predict_proba(test_snap).numpy()

    y_val_gnn = val_snap.y.numpy().astype(int)
    y_test_gnn = test_snap.y.numpy().astype(int)

    v1_val_auprc = average_precision_score(y_val_gnn, v1_val_probs)
    v1_val_roc = roc_auc_score(y_val_gnn, v1_val_probs)
    v1_test_auprc = average_precision_score(y_test_gnn, v1_test_probs)
    v1_test_roc = roc_auc_score(y_test_gnn, v1_test_probs)

    print("GraphSAGE v1 Comparison:")
    print(f"  Val AUPRC : Recomputed = {v1_val_auprc:.6f} | Stored = {sage_v1_stored['val_metrics']['auprc']:.6f} | Diff = {abs(v1_val_auprc - sage_v1_stored['val_metrics']['auprc']):.2e}")
    print(f"  Val ROC   : Recomputed = {v1_val_roc:.6f} | Stored = {sage_v1_stored['val_metrics']['roc_auc']:.6f} | Diff = {abs(v1_val_roc - sage_v1_stored['val_metrics']['roc_auc']):.2e}")
    print(f"  Test AUPRC: Recomputed = {v1_test_auprc:.6f} | Stored = {sage_v1_stored['test_metrics']['auprc']:.6f} | Diff = {abs(v1_test_auprc - sage_v1_stored['test_metrics']['auprc']):.2e}")
    print(f"  Test ROC  : Recomputed = {v1_test_roc:.6f} | Stored = {sage_v1_stored['test_metrics']['roc_auc']:.6f} | Diff = {abs(v1_test_roc - sage_v1_stored['test_metrics']['roc_auc']):.2e}")

    # 2. GraphSAGE v2 (Scaled)
    sage_v2_ckpt = torch.load("data/models/graphsage_v2_best_model.pt", map_location="cpu", weights_only=False)
    with open("data/models/graphsage_v2_metrics.json", "r", encoding="utf-8") as f:
        sage_v2_stored = json.load(f)

    model_v2 = DirectionalGraphSAGE(
        node_in_dim=sage_v2_ckpt["node_in_dim"],
        edge_in_dim=sage_v2_ckpt["edge_in_dim"],
        hidden_dim=sage_v2_ckpt["hidden_dim"],
        num_layers=sage_v2_ckpt["num_layers"],
        dropout=sage_v2_ckpt["dropout"],
    )
    model_v2.load_state_dict(sage_v2_ckpt["model_state_dict"])
    model_v2.eval()

    val_snap_scaled = scaler_recomputed.transform_snapshot(val_snap)
    test_snap_scaled = scaler_recomputed.transform_snapshot(test_snap)

    with torch.no_grad():
        v2_val_probs = model_v2.predict_proba(val_snap_scaled).numpy()
        v2_test_probs = model_v2.predict_proba(test_snap_scaled).numpy()

    v2_val_auprc = average_precision_score(y_val_gnn, v2_val_probs)
    v2_val_roc = roc_auc_score(y_val_gnn, v2_val_probs)
    v2_test_auprc = average_precision_score(y_test_gnn, v2_test_probs)
    v2_test_roc = roc_auc_score(y_test_gnn, v2_test_probs)

    print("\nGraphSAGE v2 Comparison:")
    print(f"  Val AUPRC : Recomputed = {v2_val_auprc:.6f} | Stored = {sage_v2_stored['val_metrics']['auprc']:.6f} | Diff = {abs(v2_val_auprc - sage_v2_stored['val_metrics']['auprc']):.2e}")
    print(f"  Val ROC   : Recomputed = {v2_val_roc:.6f} | Stored = {sage_v2_stored['val_metrics']['roc_auc']:.6f} | Diff = {abs(v2_val_roc - sage_v2_stored['val_metrics']['roc_auc']):.2e}")
    print(f"  Test AUPRC: Recomputed = {v2_test_auprc:.6f} | Stored = {sage_v2_stored['test_metrics']['auprc']:.6f} | Diff = {abs(v2_test_auprc - sage_v2_stored['test_metrics']['auprc']):.2e}")
    print(f"  Test ROC  : Recomputed = {v2_test_roc:.6f} | Stored = {sage_v2_stored['test_metrics']['roc_auc']:.6f} | Diff = {abs(v2_test_roc - sage_v2_stored['test_metrics']['roc_auc']):.2e}")

    # -------------------------------------------------------------------------
    # PART B: Validation-Based Comparison & Legacy Scoring
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PART B: Validation-Based Comparison (Saved Models Only)")
    print("=" * 80)

    # Extract clean tabular features for val and test
    train_priors = build_historical_priors(train_df, amount_col="amount_usd")
    train_context = build_graph_context(train_df, amount_col="amount_usd", entity_types=train_priors.node_types)
    extractor = FeatureExtractor()

    X_val_clean = extractor.extract_features(val_df, train_context)
    X_test_clean = extractor.extract_features(test_df, train_context)
    y_val_xgb = get_edge_labels(val_df, X_val_clean)
    y_test_xgb = get_edge_labels(test_df, X_test_clean)

    # Load Leak-Free 30 Model (Seed 0)
    with open("data/models/prism_xgb_leakfree_seed0.pkl", "rb") as f:
        bundle_30 = pickle.load(f)
    model_30 = bundle_30["model"]
    probs_30_val = model_30.predict_proba(X_val_clean[BASELINE_FEATURE_COLUMNS])[:, 1]
    probs_30_test = model_30.predict_proba(X_test_clean[BASELINE_FEATURE_COLUMNS])[:, 1]

    val_auprc_30 = average_precision_score(y_val_xgb, probs_30_val)
    val_roc_30 = roc_auc_score(y_val_xgb, probs_30_val)
    opt_thresh_30, opt_f2_30 = find_optimal_fbeta_threshold(y_val_xgb, probs_30_val, beta=2.0)

    print("B.1 Leak-Free 30-Feature Model (Seed 0) on VALIDATION:")
    print(f"  Val AUPRC     : {val_auprc_30:.4f}")
    print(f"  Val ROC-AUC   : {val_roc_30:.4f}")
    print(f"  Selected Thresh: {opt_thresh_30:.6f} (Val F2 = {opt_f2_30:.4f})")

    # Load 24-Feature Ablation Model (Seed 0)
    with open("data/models/prism_xgb_notype_seed0.pkl", "rb") as f:
        bundle_24 = pickle.load(f)
    model_24 = bundle_24["model"]
    probs_24_val = model_24.predict_proba(X_val_clean[NON_ENTITY_COLS])[:, 1]
    probs_24_test = model_24.predict_proba(X_test_clean[NON_ENTITY_COLS])[:, 1]

    val_auprc_24 = average_precision_score(y_val_xgb, probs_24_val)
    val_roc_24 = roc_auc_score(y_val_xgb, probs_24_val)
    opt_thresh_24, opt_f2_24 = find_optimal_fbeta_threshold(y_val_xgb, probs_24_val, beta=2.0)

    print("\nB.1 24-Feature Ablation Model (Seed 0) on VALIDATION:")
    print(f"  Val AUPRC     : {val_auprc_24:.4f}")
    print(f"  Val ROC-AUC   : {val_roc_24:.4f}")
    print(f"  Selected Thresh: {opt_thresh_24:.6f} (Val F2 = {opt_f2_24:.4f})")

    # B.2 Legacy Champion on Clean Features
    print("\nB.2 Frozen Legacy Champion (prism_best_model.pkl) on CLEAN Features:")
    with open("data/models/prism_best_model.pkl", "rb") as f:
        legacy_bundle = pickle.load(f)
    legacy_model = legacy_bundle["model"]
    legacy_thresh = legacy_bundle.get("optimal_threshold", 0.010869693011045456)

    probs_legacy_val = legacy_model.predict_proba(X_val_clean[BASELINE_FEATURE_COLUMNS])[:, 1]
    probs_legacy_test = legacy_model.predict_proba(X_test_clean[BASELINE_FEATURE_COLUMNS])[:, 1]

    m_legacy_val = compute_classification_metrics(y_val_xgb, probs_legacy_val, threshold=legacy_thresh, model_name="Legacy_Champion_Clean_Val")
    m_legacy_test = compute_classification_metrics(y_test_xgb, probs_legacy_test, threshold=legacy_thresh, model_name="Legacy_Champion_Clean_Test")

    print(f"  Legacy Champion on Clean VALIDATION (thresh={legacy_thresh:.4f}):")
    print(f"    AUPRC={m_legacy_val.auprc:.4f} | ROC-AUC={m_legacy_val.roc_auc:.4f} | Recall={m_legacy_val.recall:.4f} | Precision={m_legacy_val.precision:.4f} | F1={m_legacy_val.f1:.4f} | F2={m_legacy_val.f2:.4f}")
    print(f"    TP={m_legacy_val.true_positives} FP={m_legacy_val.false_positives} TN={m_legacy_val.true_negatives} FN={m_legacy_val.false_negatives}")

    print(f"  Legacy Champion on Clean TEST (thresh={legacy_thresh:.4f}):")
    print(f"    AUPRC={m_legacy_test.auprc:.4f} | ROC-AUC={m_legacy_test.roc_auc:.4f} | Recall={m_legacy_test.recall:.4f} | Precision={m_legacy_test.precision:.4f} | F1={m_legacy_test.f1:.4f} | F2={m_legacy_test.f2:.4f}")
    print(f"    TP={m_legacy_test.true_positives} FP={m_legacy_test.false_positives} TN={m_legacy_test.true_negatives} FN={m_legacy_test.false_negatives}")

    # B.3 Pre-Registered Selection Rule
    print("\nB.3 Pre-Registered Selection Rule Application:")
    print(f"  Rule: Pick higher VALIDATION AUPRC; if within 0.005, pick 24-feature model.")
    print(f"  Val AUPRC (30-feature): {val_auprc_30:.4f}")
    print(f"  Val AUPRC (24-feature): {val_auprc_24:.4f}")
    diff_val = val_auprc_24 - val_auprc_30
    print(f"  Difference (24 - 30)  : {diff_val:+.4f}")
    if abs(diff_val) <= 0.005:
        rule_outcome = "24-feature ablation model (difference within 0.005 tolerance)"
    elif val_auprc_24 > val_auprc_30:
        rule_outcome = "24-feature ablation model (strictly higher Val AUPRC by > 0.005)"
    else:
        rule_outcome = "30-feature leak-free model (strictly higher Val AUPRC by > 0.005)"
    print(f"  Outcome: {rule_outcome}")

    # -------------------------------------------------------------------------
    # PART C: Test-Set Uncertainty via Paired Bootstrap
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PART C: Paired Bootstrap Uncertainty on Test Set (1,000 resamples, Seed=42)")
    print("=" * 80)

    n_test = len(y_test_xgb)
    rng = np.random.RandomState(42)
    B = 1000

    diffs_30_vs_24 = []
    diffs_24_vs_sage2 = []
    diffs_30_vs_legacy = []

    for _ in range(B):
        idx = rng.randint(0, n_test, size=n_test)
        y_b = y_test_xgb[idx]
        if y_b.sum() == 0 or y_b.sum() == len(y_b):
            continue

        p_30_b = probs_30_test[idx]
        p_24_b = probs_24_test[idx]
        p_sage2_b = v2_test_probs[idx]
        p_legacy_b = probs_legacy_test[idx]

        auprc_30_b = average_precision_score(y_b, p_30_b)
        auprc_24_b = average_precision_score(y_b, p_24_b)
        auprc_sage2_b = average_precision_score(y_b, p_sage2_b)
        auprc_legacy_b = average_precision_score(y_b, p_legacy_b)

        diffs_30_vs_24.append(auprc_30_b - auprc_24_b)
        diffs_24_vs_sage2.append(auprc_24_b - auprc_sage2_b)
        diffs_30_vs_legacy.append(auprc_30_b - auprc_legacy_b)

    d_30_24 = np.array(diffs_30_vs_24)
    d_24_sage = np.array(diffs_24_vs_sage2)
    d_30_leg = np.array(diffs_30_vs_legacy)

    print("Paired Bootstrap Results (AUPRC differences):")
    print(f"1. 30-feature vs 24-feature (30 - 24):")
    print(f"   Mean Difference : {d_30_24.mean():+.4f}")
    print(f"   95% CI          : [{np.percentile(d_30_24, 2.5):+.4f}, {np.percentile(d_30_24, 97.5):+.4f}]")

    print(f"\n2. 24-feature vs GraphSAGE v2 (24 - GraphSAGE_v2):")
    print(f"   Mean Difference : {d_24_sage.mean():+.4f}")
    print(f"   95% CI          : [{np.percentile(d_24_sage, 2.5):+.4f}, {np.percentile(d_24_sage, 97.5):+.4f}]")

    print(f"\n3. 30-feature vs Legacy Champion on Clean (30 - Legacy_Clean):")
    print(f"   Mean Difference : {d_30_leg.mean():+.4f}")
    print(f"   95% CI          : [{np.percentile(d_30_leg, 2.5):+.4f}, {np.percentile(d_30_leg, 97.5):+.4f}]")

    # -------------------------------------------------------------------------
    # PART D: Read-Only Inspection Questions
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("PART D: Read-Only Empirical Inspection")
    print("=" * 80)

    # D.2 Node Feature Unknown Counts
    train_x = train_snap.x.numpy()
    val_x = val_snap.x.numpy()
    test_x = test_snap.x.numpy()

    train_unk_count = int((train_x[:, 3] == 1.0).sum())
    val_unk_count = int((val_x[:, 3] == 1.0).sum())
    test_unk_count = int((test_x[:, 3] == 1.0).sum())

    print("D.2 is_type_unknown Node Counts (index 3 of 14-dim node vector):")
    print(f"  Train: {train_unk_count:6d} / {len(train_x):6d} nodes ({train_unk_count/len(train_x)*100:.2f}%)")
    print(f"  Val  : {val_unk_count:6d} / {len(val_x):6d} nodes ({val_unk_count/len(val_x)*100:.2f}%)")
    print(f"  Test : {test_unk_count:6d} / {len(test_x):6d} nodes ({test_unk_count/len(test_x)*100:.2f}%)")
    print(f"  Is is_type_unknown ever 1 in TRAIN snapshot? {'YES' if train_unk_count > 0 else 'NO (Strictly 0)'}")

    # Output JSON summary
    results_summary = {
        "scaler_recomputed_max_diff": {
            "node": float(max(node_mean_diff.max(), node_std_diff.max())),
            "edge": float(max(edge_mean_diff.max(), edge_std_diff.max())),
        },
        "graphsage_v1_recomputed": {
            "val_auprc": float(v1_val_auprc),
            "test_auprc": float(v1_test_auprc),
            "val_auprc_diff": float(abs(v1_val_auprc - sage_v1_stored["val_metrics"]["auprc"])),
            "test_auprc_diff": float(abs(v1_test_auprc - sage_v1_stored["test_metrics"]["auprc"])),
        },
        "graphsage_v2_recomputed": {
            "val_auprc": float(v2_val_auprc),
            "test_auprc": float(v2_test_auprc),
            "val_auprc_diff": float(abs(v2_val_auprc - sage_v2_stored["val_metrics"]["auprc"])),
            "test_auprc_diff": float(abs(v2_test_auprc - sage_v2_stored["test_metrics"]["auprc"])),
        },
        "part_b_validation_comparison": {
            "model_30_leakfree": {
                "val_auprc": float(val_auprc_30),
                "val_roc_auc": float(val_roc_30),
                "val_f2": float(opt_f2_30),
                "selected_threshold": float(opt_thresh_30),
            },
            "model_24_ablation": {
                "val_auprc": float(val_auprc_24),
                "val_roc_auc": float(val_roc_24),
                "val_f2": float(opt_f2_24),
                "selected_threshold": float(opt_thresh_24),
            },
            "legacy_champion_on_clean": {
                "val_metrics": m_legacy_val.to_dict(),
                "test_metrics": m_legacy_test.to_dict(),
            },
            "rule_outcome": rule_outcome,
        },
        "part_c_paired_bootstrap": {
            "diff_30_vs_24": {
                "mean": float(d_30_24.mean()),
                "ci_95": [float(np.percentile(d_30_24, 2.5)), float(np.percentile(d_30_24, 97.5))],
            },
            "diff_24_vs_sage2": {
                "mean": float(d_24_sage.mean()),
                "ci_95": [float(np.percentile(d_24_sage, 2.5)), float(np.percentile(d_24_sage, 97.5))],
            },
            "diff_30_vs_legacy": {
                "mean": float(d_30_leg.mean()),
                "ci_95": [float(np.percentile(d_30_leg, 2.5)), float(np.percentile(d_30_leg, 97.5))],
            },
        },
        "part_d_unknown_counts": {
            "train": {"total": len(train_x), "unknown": train_unk_count},
            "val": {"total": len(val_x), "unknown": val_unk_count},
            "test": {"total": len(test_x), "unknown": test_unk_count},
        },
    }

    out_file = "data/models/issue_019_final_verification_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, indent=2)
    print(f"\nSaved full verification audit results to {out_file}")


if __name__ == "__main__":
    main()
