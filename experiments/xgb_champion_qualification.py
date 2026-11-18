"""
PRISM Experiment: Champion Qualification & Leak-Free XGBoost Benchmarks
Implements Part B (Seeds 0, 1, 2 for Leak-Free 30-feature and 24-feature No-Type Ablation)
and Part C (Consistency check and edge discrepancy counts).
"""

from __future__ import annotations

import json
import os
import pickle
import time
from typing import Dict, List, Tuple
import networkx as nx
import numpy as np
import pandas as pd
import shap
from xgboost import XGBClassifier

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split
from ml.features.context import GraphContext, build_graph_context
from ml.features.priors import build_historical_priors
from ml.features.extractor import BASELINE_FEATURE_COLUMNS, FeatureExtractor
from ml.evaluation.metrics import compute_classification_metrics
from ml.evaluation.threshold import find_optimal_fbeta_threshold


ENTITY_COLS = [
    "sender_is_individual",
    "sender_is_business",
    "sender_is_shell",
    "receiver_is_individual",
    "receiver_is_business",
    "receiver_is_shell",
]
NON_ENTITY_COLS = [c for c in BASELINE_FEATURE_COLUMNS if c not in ENTITY_COLS]


def extract_features_legacy(
    df_raw: pd.DataFrame,
    split_df: pd.DataFrame,
    context_type: str = "train",
) -> pd.DataFrame:
    """
    Simulates the legacy Phase 2/3 extraction:
    build_graph_context without explicit entity_types, falling back to raw Parquet columns,
    and defaulting unseen nodes to 'individual'.
    """
    # Create legacy graph context
    graph = GraphContext.__new__(GraphContext)
    # Replicate legacy context building:
    import networkx as nx
    g = nx.DiGraph()
    amt_col = "amount_usd"

    senders = df_raw["sender_id"].drop_duplicates()
    receivers = df_raw["receiver_id"].drop_duplicates()
    all_nodes = set(senders).union(set(receivers))

    s_map = df_raw.set_index("sender_id")["sender_type"].to_dict() if "sender_type" in df_raw.columns else {}
    r_map = df_raw.set_index("receiver_id")["receiver_type"].to_dict() if "receiver_type" in df_raw.columns else {}
    s_br = df_raw.set_index("sender_id")["sender_branch"].to_dict() if "sender_branch" in df_raw.columns else {}
    r_br = df_raw.set_index("receiver_id")["receiver_branch"].to_dict() if "receiver_branch" in df_raw.columns else {}

    for nid in all_nodes:
        raw_t = s_map.get(nid, r_map.get(nid, "Individual"))
        nbr = s_br.get(nid, r_br.get(nid, ""))
        g.add_node(nid, type=raw_t.lower() if isinstance(raw_t, str) else "individual", branch=nbr)

    # Legacy edge stats:
    agg_df = df_raw.groupby(["sender_id", "receiver_id"])[amt_col].agg(["sum", "count"]).reset_index()
    for _, row in agg_df.iterrows():
        g.add_edge(row["sender_id"], row["receiver_id"], total_amount=float(row["sum"]), transaction_count=int(row["count"]))

    # Legacy GraphContext where unseen defaults to "individual"
    legacy_ctx = GraphContext(g)
    # Monkey-patch get_node_type to replicate legacy fallback:
    legacy_ctx.get_node_type = lambda node: legacy_ctx.node_attributes.get(node, {}).get("type", "individual")

    extractor = FeatureExtractor()
    return extractor.extract_features(split_df, legacy_ctx)


def run_experiment():
    print("=" * 80)
    print("PRISM: ISSUE-019 Champion Qualification & Leak-Free XGBoost Experiment")
    print("=" * 80)

    # 1. Load data
    parquet_path = "data/processed/ibm_aml/transactions.parquet"
    print(f"Loading transactions from {parquet_path}...")
    df_raw = pd.read_parquet(parquet_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    # 2. Chronological Split (70/15/15)
    train_df, val_df, test_df, summaries = chronological_split(df_clean, train_frac=0.70, val_frac=0.15)
    print(f"Split sizes: Train={len(train_df)}, Val={len(val_df)}, Test={len(test_df)}")

    # 3. Current Pipeline Feature Extraction (Leak-Free, Train-Derived Priors)
    print("\n--- Extracting Features via CURRENT Leak-Free Pipeline ---")
    train_priors = build_historical_priors(train_df, amount_col="amount_usd")
    train_context = build_graph_context(train_df, amount_col="amount_usd", entity_types=train_priors.node_types)
    extractor = FeatureExtractor()

    print("Extracting train edge features (30 dims)...")
    X_train_df = extractor.extract_features(train_df, train_context)
    print("Extracting val edge features (30 dims)...")
    X_val_df = extractor.extract_features(val_df, train_context)
    print("Extracting test edge features (30 dims)...")
    X_test_df = extractor.extract_features(test_df, train_context)

    # Derive edge labels
    def get_labels(df: pd.DataFrame, X_df: pd.DataFrame) -> np.ndarray:
        edge_map = df.groupby(["sender_id", "receiver_id"])["is_fraud"].any().to_dict()
        y = np.zeros(len(X_df), dtype=int)
        for idx, edge_key in enumerate(X_df.index):
            u, v = edge_key.split("->", 1)
            if edge_map.get((u, v), False):
                y[idx] = 1
        return y

    y_train = get_labels(train_df, X_train_df)
    y_val = get_labels(val_df, X_val_df)
    y_test = get_labels(test_df, X_test_df)

    print(f"Train edges: {len(y_train)} (Fraud: {int(y_train.sum())})")
    print(f"Val edges  : {len(y_val)} (Fraud: {int(y_val.sum())})")
    print(f"Test edges : {len(y_test)} (Fraud: {int(y_test.sum())})")

    seeds = [0, 1, 2]
    models_dir = "data/models"

    # Variant (a): Leak-free, all 30 features
    print("\n" + "=" * 80)
    print("VARIANT (a): Leak-Free XGBoost (All 30 Features)")
    print("=" * 80)

    results_a = []
    models_a = []
    thresholds_a = []

    X_train_a = X_train_df[BASELINE_FEATURE_COLUMNS].to_numpy(dtype=float)
    X_val_a = X_val_df[BASELINE_FEATURE_COLUMNS].to_numpy(dtype=float)
    X_test_a = X_test_df[BASELINE_FEATURE_COLUMNS].to_numpy(dtype=float)

    for seed in seeds:
        print(f"\n--- Training Variant (a) with Seed {seed} ---")
        xgb = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.1,
            scale_pos_weight=1.0,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=-1,
            tree_method="hist",
        )
        xgb.fit(X_train_a, y_train)

        # Tune threshold on validation set
        val_probs = xgb.predict_proba(X_val_a)[:, 1]
        opt_thresh, best_f2_val = find_optimal_fbeta_threshold(y_val, val_probs, beta=2.0)
        print(f"Seed {seed}: Val Opt Threshold = {opt_thresh:.6f} (Val F2 = {best_f2_val:.4f})")

        # Evaluate on test set
        test_probs = xgb.predict_proba(X_test_a)[:, 1]
        metrics = compute_classification_metrics(y_test, test_probs, threshold=opt_thresh, model_name=f"XGB_LeakFree_Seed_{seed}")
        m_dict = metrics.to_dict()
        results_a.append(m_dict)
        models_a.append(xgb)
        thresholds_a.append(opt_thresh)

        print(f"  Test Results: AUPRC={m_dict['auprc']:.4f} | ROC-AUC={m_dict['roc_auc']:.4f} | "
              f"Recall={m_dict['recall']:.4f} | Precision={m_dict['precision']:.4f} | "
              f"F1={m_dict['f1']:.4f} | F2={m_dict['f2']:.4f} | "
              f"TP={m_dict['true_positives']} FP={m_dict['false_positives']} "
              f"TN={m_dict['true_negatives']} FN={m_dict['false_negatives']}")

        # Save artifact with new name
        model_save_path = os.path.join(models_dir, f"prism_xgb_leakfree_seed{seed}.pkl")
        with open(model_save_path, "wb") as f:
            pickle.dump({
                "model": xgb,
                "seed": seed,
                "threshold": opt_thresh,
                "feature_names": BASELINE_FEATURE_COLUMNS,
                "metrics": m_dict,
            }, f)
        print(f"Saved model bundle: {model_save_path}")

    # Save summary metrics for variant (a)
    with open(os.path.join(models_dir, "prism_xgb_leakfree_metrics.json"), "w") as f:
        json.dump({
            "variant": "leak_free_30_features",
            "seeds": seeds,
            "thresholds": thresholds_a,
            "individual_runs": results_a,
        }, f, indent=2)

    # Variant (b): Ablation without the 6 entity features (24 features)
    print("\n" + "=" * 80)
    print("VARIANT (b): Ablation XGBoost (24 Features — Entity Types Removed)")
    print("=" * 80)

    results_b = []
    models_b = []
    thresholds_b = []

    X_train_b = X_train_df[NON_ENTITY_COLS].to_numpy(dtype=float)
    X_val_b = X_val_df[NON_ENTITY_COLS].to_numpy(dtype=float)
    X_test_b = X_test_df[NON_ENTITY_COLS].to_numpy(dtype=float)

    for seed in seeds:
        print(f"\n--- Training Variant (b) with Seed {seed} ---")
        xgb = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.1,
            scale_pos_weight=1.0,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=-1,
            tree_method="hist",
        )
        xgb.fit(X_train_b, y_train)

        # Tune threshold on validation set
        val_probs = xgb.predict_proba(X_val_b)[:, 1]
        opt_thresh, best_f2_val = find_optimal_fbeta_threshold(y_val, val_probs, beta=2.0)
        print(f"Seed {seed}: Val Opt Threshold = {opt_thresh:.6f} (Val F2 = {best_f2_val:.4f})")

        # Evaluate on test set
        test_probs = xgb.predict_proba(X_test_b)[:, 1]
        metrics = compute_classification_metrics(y_test, test_probs, threshold=opt_thresh, model_name=f"XGB_NoType_Seed_{seed}")
        m_dict = metrics.to_dict()
        results_b.append(m_dict)
        models_b.append(xgb)
        thresholds_b.append(opt_thresh)

        print(f"  Test Results: AUPRC={m_dict['auprc']:.4f} | ROC-AUC={m_dict['roc_auc']:.4f} | "
              f"Recall={m_dict['recall']:.4f} | Precision={m_dict['precision']:.4f} | "
              f"F1={m_dict['f1']:.4f} | F2={m_dict['f2']:.4f} | "
              f"TP={m_dict['true_positives']} FP={m_dict['false_positives']} "
              f"TN={m_dict['true_negatives']} FN={m_dict['false_negatives']}")

        # Save artifact with new name
        model_save_path = os.path.join(models_dir, f"prism_xgb_notype_seed{seed}.pkl")
        with open(model_save_path, "wb") as f:
            pickle.dump({
                "model": xgb,
                "seed": seed,
                "threshold": opt_thresh,
                "feature_names": NON_ENTITY_COLS,
                "metrics": m_dict,
            }, f)
        print(f"Saved model bundle: {model_save_path}")

    # Save summary metrics for variant (b)
    with open(os.path.join(models_dir, "prism_xgb_notype_metrics.json"), "w") as f:
        json.dump({
            "variant": "no_entity_type_24_features",
            "seeds": seeds,
            "thresholds": thresholds_b,
            "individual_runs": results_b,
        }, f, indent=2)

    # 4. TreeSHAP Computation on Variant (a)
    print("\n" + "=" * 80)
    print("TreeSHAP Feature Importance Analysis on Variant (a) [Seed 0]")
    print("=" * 80)

    model_for_shap = models_a[0]
    np.random.seed(42)
    bg_idx = np.random.choice(len(X_train_a), min(100, len(X_train_a)), replace=False)
    bg_sample = X_train_a[bg_idx]
    test_eval_idx = np.random.choice(len(X_test_a), min(500, len(X_test_a)), replace=False)
    test_eval_sample = X_test_a[test_eval_idx]

    print("Computing TreeExplainer SHAP values over 500 test samples...")
    explainer = shap.TreeExplainer(model_for_shap, data=bg_sample)
    shap_vals = explainer.shap_values(test_eval_sample)
    if isinstance(shap_vals, list):
        vals = shap_vals[1]
    else:
        vals = shap_vals

    mean_abs_shap = np.mean(np.abs(vals), axis=0)
    sorted_order = np.argsort(-mean_abs_shap)

    all_shap_ranked = []
    print("\n--- Complete TreeSHAP Ranking (All 30 Features) ---")
    for r, idx in enumerate(sorted_order, 1):
        feat_name = BASELINE_FEATURE_COLUMNS[idx]
        val_score = float(mean_abs_shap[idx])
        is_entity = feat_name in ENTITY_COLS
        flag = " [ENTITY TYPE]" if is_entity else ""
        print(f"  Rank {r:2d}: {feat_name:<28} Mean |SHAP| = {val_score:.6f}{flag}")
        all_shap_ranked.append({
            "rank": r,
            "feature": feat_name,
            "mean_abs_shap": val_score,
            "is_entity_type": is_entity,
        })

    # 5. Part C: Consistency Check & Discrepancy Quantification
    print("\n" + "=" * 80)
    print("PART C: Consistency Check & Edge Discrepancy Quantification")
    print("=" * 80)

    # Check stored Phase 3 outputs:
    alerts_file = "data/processed/pipeline_outputs/prism_alerts.json"
    summary_file = "data/processed/pipeline_outputs/pipeline_summary.json"
    incidents_file = "data/processed/pipeline_outputs/prism_incidents.json"
    champion_file = "data/models/prism_best_model.pkl"

    def get_file_info(p):
        return {
            "path": p,
            "exists": os.path.exists(p),
            "size_bytes": os.path.getsize(p) if os.path.exists(p) else None,
            "mtime": time.ctime(os.path.getmtime(p)) if os.path.exists(p) else None,
        }

    c_info = {
        "champion_bundle": get_file_info(champion_file),
        "alerts_json": get_file_info(alerts_file),
        "summary_json": get_file_info(summary_file),
        "incidents_json": get_file_info(incidents_file),
    }
    print("File Timestamps & Sizes:")
    for k, v in c_info.items():
        print(f"  {k:<18}: {v['mtime']} ({v['size_bytes']} bytes)")

    # Compare legacy vs current features on val and test
    print("\nComparing edge features: Legacy (Global parquet + individual default) vs Current (Training priors + [0,0,0])...")

    # In legacy context:
    # Train context was built from train_df with raw columns:
    # sender_type_map was populated from train_df["sender_type"]
    # and absent nodes defaulted to "individual".
    train_ctx_legacy_g = nx.DiGraph()
    s_map_train = train_df.set_index("sender_id")["sender_type"].to_dict() if "sender_type" in train_df.columns else {}
    r_map_train = train_df.set_index("receiver_id")["receiver_type"].to_dict() if "receiver_type" in train_df.columns else {}
    for nid in set(train_df["sender_id"]).union(set(train_df["receiver_id"])):
        t = s_map_train.get(nid, r_map_train.get(nid, "individual"))
        train_ctx_legacy_g.add_node(nid, type=t.lower() if isinstance(t, str) else "individual", branch="")
    legacy_train_ctx = GraphContext(train_ctx_legacy_g)
    legacy_train_ctx.get_node_type = lambda node: legacy_train_ctx.node_attributes.get(node, {}).get("type", "individual")

    # Extract features with legacy context on val and test
    X_val_legacy = extractor.extract_features(val_df, legacy_train_ctx)
    X_test_legacy = extractor.extract_features(test_df, legacy_train_ctx)

    # Discrepancies in the 6 entity columns:
    val_diff = (X_val_df[ENTITY_COLS] != X_val_legacy[ENTITY_COLS]).any(axis=1)
    val_diff_count = int(val_diff.sum())
    val_total = len(X_val_df)

    test_diff = (X_test_df[ENTITY_COLS] != X_test_legacy[ENTITY_COLS]).any(axis=1)
    test_diff_count = int(test_diff.sum())
    test_total = len(X_test_df)

    print(f"\nDiscrepancies in 6 Entity Features on Validation Set: {val_diff_count} / {val_total} edges ({val_diff_count/val_total*100:.2f}%)")
    print(f"Discrepancies in 6 Entity Features on Test Set      : {test_diff_count} / {test_total} edges ({test_diff_count/test_total*100:.2f}%)")

    # Also check full operational scoring path (Step 8 of runner):
    # In legacy runner Step 8: full_context was built with build_graph_context(df_clean) reading df_clean["sender_type"]
    # In current runner Step 8: full_context is built with entity_types=train_priors.node_types
    full_ctx_legacy_g = nx.DiGraph()
    s_map_all = df_clean.set_index("sender_id")["sender_type"].to_dict() if "sender_type" in df_clean.columns else {}
    r_map_all = df_clean.set_index("receiver_id")["receiver_type"].to_dict() if "receiver_type" in df_clean.columns else {}
    for nid in set(df_clean["sender_id"]).union(set(df_clean["receiver_id"])):
        t = s_map_all.get(nid, r_map_all.get(nid, "individual"))
        full_ctx_legacy_g.add_node(nid, type=t.lower() if isinstance(t, str) else "individual", branch="")
    legacy_full_ctx = GraphContext(full_ctx_legacy_g)
    legacy_full_ctx.get_node_type = lambda node: legacy_full_ctx.node_attributes.get(node, {}).get("type", "individual")

    current_full_ctx = build_graph_context(df_clean, entity_types=train_priors.node_types)

    print("Extracting full operational features (legacy vs current)...")
    X_full_legacy = extractor.extract_features(df_clean, legacy_full_ctx)
    X_full_current = extractor.extract_features(df_clean, current_full_ctx)

    full_diff = (X_full_current[ENTITY_COLS] != X_full_legacy[ENTITY_COLS]).any(axis=1)
    full_diff_count = int(full_diff.sum())
    full_total = len(X_full_current)
    print(f"Discrepancies in 6 Entity Features on Full Operational Pool (Step 8): {full_diff_count} / {full_total} edges ({full_diff_count/full_total*100:.2f}%)")

    # Save complete experiment results JSON
    summary_output = {
        "variant_a_leakfree_30": {
            "runs": results_a,
            "mean_auprc": float(np.mean([r["auprc"] for r in results_a])),
            "std_auprc": float(np.std([r["auprc"] for r in results_a])),
            "mean_f2": float(np.mean([r["f2"] for r in results_a])),
            "std_f2": float(np.std([r["f2"] for r in results_a])),
            "mean_recall": float(np.mean([r["recall"] for r in results_a])),
            "std_recall": float(np.std([r["recall"] for r in results_a])),
            "mean_precision": float(np.mean([r["precision"] for r in results_a])),
            "std_precision": float(np.std([r["precision"] for r in results_a])),
            "mean_roc_auc": float(np.mean([r["roc_auc"] for r in results_a])),
            "std_roc_auc": float(np.std([r["roc_auc"] for r in results_a])),
            "mean_f1": float(np.mean([r["f1"] for r in results_a])),
            "std_f1": float(np.std([r["f1"] for r in results_a])),
            "mean_tp": float(np.mean([r["true_positives"] for r in results_a])),
            "mean_fp": float(np.mean([r["false_positives"] for r in results_a])),
            "mean_tn": float(np.mean([r["true_negatives"] for r in results_a])),
            "mean_fn": float(np.mean([r["false_negatives"] for r in results_a])),
        },
        "variant_b_notype_24": {
            "runs": results_b,
            "mean_auprc": float(np.mean([r["auprc"] for r in results_b])),
            "std_auprc": float(np.std([r["auprc"] for r in results_b])),
            "mean_f2": float(np.mean([r["f2"] for r in results_b])),
            "std_f2": float(np.std([r["f2"] for r in results_b])),
            "mean_recall": float(np.mean([r["recall"] for r in results_b])),
            "std_recall": float(np.std([r["recall"] for r in results_b])),
            "mean_precision": float(np.mean([r["precision"] for r in results_b])),
            "std_precision": float(np.std([r["precision"] for r in results_b])),
            "mean_roc_auc": float(np.mean([r["roc_auc"] for r in results_b])),
            "std_roc_auc": float(np.std([r["roc_auc"] for r in results_b])),
            "mean_f1": float(np.mean([r["f1"] for r in results_b])),
            "std_f1": float(np.std([r["f1"] for r in results_b])),
            "mean_tp": float(np.mean([r["true_positives"] for r in results_b])),
            "mean_fp": float(np.mean([r["false_positives"] for r in results_b])),
            "mean_tn": float(np.mean([r["true_negatives"] for r in results_b])),
            "mean_fn": float(np.mean([r["false_negatives"] for r in results_b])),
        },
        "shap_analysis": all_shap_ranked,
        "consistency_check": {
            "file_info": c_info,
            "val_edge_diff_count": val_diff_count,
            "val_edge_total": val_total,
            "val_edge_diff_pct": val_diff_count / val_total * 100,
            "test_edge_diff_count": test_diff_count,
            "test_edge_total": test_total,
            "test_edge_diff_pct": test_diff_count / test_total * 100,
            "full_operational_diff_count": full_diff_count,
            "full_operational_total": full_total,
            "full_operational_diff_pct": full_diff_count / full_total * 100,
        }
    }

    results_json_path = os.path.join(models_dir, "prism_xgb_qualification_summary.json")
    with open(results_json_path, "w") as f:
        json.dump(summary_output, f, indent=2)
    print(f"\nSaved qualification summary to {results_json_path}")
    print("=" * 80)
    print("EXPERIMENT EXECUTION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    run_experiment()
