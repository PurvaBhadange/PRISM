"""
PRISM End-to-End Execution Pipeline
Integrates Phase 2 (Preprocessing, Chronological Split, Feature Extraction, Model Training,
Threshold Tuning, and SHAP Explainability) with Phase 3 (ML Alert Generation, Rule Corroboration,
Alert Tiering, Recurrence Analysis, and Incident Clustering).
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Dict, Optional, Tuple
import numpy as np
import pandas as pd

from ..preprocessing.cleaner import clean_and_sort_transactions
from ..preprocessing.splitter import chronological_split
from ..features.context import build_graph_context
from ..features.extractor import FeatureExtractor, BASELINE_FEATURE_COLUMNS
from ..models.baselines import train_logistic_regression, train_random_forest
from ..models.xgboost_model import train_xgboost, save_model_bundle, load_model_bundle
from ..features.priors import build_historical_priors
from ..evaluation.metrics import compute_classification_metrics
from ..evaluation.threshold import find_optimal_fbeta_threshold
from ..explainability.shap_explainer import PRISMShapExplainer
from .rule_detectors import RuleDetectorSuite
from .alert_generator import generate_ml_alerts, apply_alert_tiers, tier_summary
from .clustering import cluster_alerts_into_incidents
from .recurrence import compute_recurrence_and_escalate

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def _extract_edge_dataset(
    split_df: pd.DataFrame,
    context,
    extractor: FeatureExtractor,
) -> Tuple[pd.DataFrame, np.ndarray, list]:
    """Extract feature matrix X, binary labels y, and edge keys from a split DataFrame."""
    if split_df.empty:
        return pd.DataFrame(), np.array([]), []

    X = extractor.extract_features(split_df, context)
    if X.empty:
        return X, np.array([]), []

    # Derive edge labels: 1 if any transaction on that edge is fraudulent, else 0
    edge_fraud_map = (
        split_df.groupby(["sender_id", "receiver_id"])["is_fraud"]
        .any()
        .to_dict()
    )

    y_list = []
    edges = list(X.index)
    for edge_key in edges:
        u, v = edge_key.split("->", 1)
        is_f = edge_fraud_map.get((u, v), False)
        y_list.append(1 if is_f else 0)

    y = np.array(y_list, dtype=int)
    return X, y, edges


def run_prism_pipeline(
    data_path: str,
    output_dir: str = "PRISM/data/processed/pipeline_outputs",
    model_output_dir: str = "PRISM/data/models",
    random_state: int = 42,
    use_existing_model: bool = False,
    model_bundle_path: Optional[str] = None,
    feature_columns: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Executes the complete Phase 2 and Phase 3 workflow.
    """
    t0 = time.perf_counter()
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(model_output_dir, exist_ok=True)

    # -------------------------------------------------------------------------
    # 1. Ingestion & Preprocessing
    # -------------------------------------------------------------------------
    logger.info(f"Step 1: Loading raw dataset from {data_path}...")
    if data_path.endswith(".parquet"):
        df_raw = pd.read_parquet(data_path)
    else:
        df_raw = pd.read_csv(data_path, keep_default_na=False)

    logger.info(f"Loaded {len(df_raw)} transactions. Preprocessing and sorting chronologically...")
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    # -------------------------------------------------------------------------
    # 2. Chronological Splitting (70% Train, 15% Val, 15% Test)
    # -------------------------------------------------------------------------
    logger.info("Step 2: Splitting chronologically into Train (70%), Val (15%), Test (15%)...")
    train_df, val_df, test_df, split_summaries = chronological_split(df_clean, train_frac=0.70, val_frac=0.15)

    for name, s in split_summaries.items():
        logger.info(
            f"  Split '{name}': {s.total_records} txns | {s.fraud_count} fraud ({s.fraud_rate*100:.2f}%) | "
            f"Span: {s.start_time} to {s.end_time}"
        )

    # -------------------------------------------------------------------------
    # 3. Leakage-Safe Feature Engineering
    # -------------------------------------------------------------------------
    logger.info("Step 3: Building GraphContext strictly from Training Split (No Look-Ahead)...")
    train_priors = build_historical_priors(train_df, amount_col="amount_usd")
    train_context = build_graph_context(
        train_df,
        amount_col="amount_usd",
        entity_types=train_priors.node_types,
    )
    extractor = FeatureExtractor()

    logger.info("Extracting 30 baseline features for Train, Val, and Test splits...")
    X_train_df, y_train, train_edges = _extract_edge_dataset(train_df, train_context, extractor)
    X_val_df, y_val, val_edges = _extract_edge_dataset(val_df, train_context, extractor)
    X_test_df, y_test, test_edges = _extract_edge_dataset(test_df, train_context, extractor)

    X_train = X_train_df.to_numpy(dtype=float)
    X_val = X_val_df.to_numpy(dtype=float)
    X_test = X_test_df.to_numpy(dtype=float)

    logger.info(
        f"Feature matrices ready:\n"
        f"  X_train: {X_train.shape} (Fraud edges: {int(y_train.sum())} / {len(y_train)})\n"
        f"  X_val  : {X_val.shape} (Fraud edges: {int(y_val.sum())} / {len(y_val)})\n"
        f"  X_test : {X_test.shape} (Fraud edges: {int(y_test.sum())} / {len(y_test)})"
    )

    target_bundle = model_bundle_path or os.path.join(model_output_dir, "prism_best_model.pkl")
    if (use_existing_model or model_bundle_path is not None) and os.path.exists(target_bundle):
        logger.info(f"Loading existing model bundle from {target_bundle}...")
        bundle = load_model_bundle(target_bundle)
        best_model = bundle["model"]
        best_model_name = bundle.get("metrics", {}).get("model_name", "XGBoost_Operational" if model_bundle_path else "XGBoost_Unweighted")
        saved_metrics = bundle.get("metrics", {})
        best_threshold = bundle.get("threshold") or saved_metrics.get("optimal_threshold", 0.01086969)
        active_features = feature_columns or bundle.get("feature_names", BASELINE_FEATURE_COLUMNS)
        val_eval_results = saved_metrics.get("validation", {})
        test_metrics = saved_metrics.get("test", saved_metrics)
        global_importance = []
    else:
        active_features = feature_columns or BASELINE_FEATURE_COLUMNS
        # -------------------------------------------------------------------------
        # 4. Model Training & Comparison
        # -------------------------------------------------------------------------
        logger.info("Step 4: Training and comparing models...")

        # Model 1: Logistic Regression Baseline
        logger.info("  [1/4] Training Logistic Regression...")
        lr_model = train_logistic_regression(X_train, y_train, random_state=random_state)
        lr_val_prob = lr_model.predict_proba(X_val)[:, 1]

        # Model 2: Random Forest Baseline
        logger.info("  [2/4] Training Random Forest...")
        rf_model = train_random_forest(X_train, y_train, random_state=random_state)
        rf_val_prob = rf_model.predict_proba(X_val)[:, 1]

        # Model 3: XGBoost (Unweighted)
        logger.info("  [3/4] Training XGBoost (Unweighted, scale_pos_weight=1.0)...")
        xgb_unweighted, _ = train_xgboost(X_train, y_train, use_scale_pos_weight=False, random_state=random_state)
        xgb_unweighted_val_prob = xgb_unweighted.predict_proba(X_val)[:, 1]

        # Model 4: XGBoost (Cost-Sensitive Weighted)
        logger.info("  [4/4] Training XGBoost (Cost-Sensitive with train-derived scale_pos_weight)...")
        xgb_weighted, applied_spw = train_xgboost(X_train, y_train, use_scale_pos_weight=True, random_state=random_state)
        xgb_weighted_val_prob = xgb_weighted.predict_proba(X_val)[:, 1]
        logger.info(f"        Train-derived scale_pos_weight = {applied_spw:.4f}")

        # -------------------------------------------------------------------------
        # 5. Model Evaluation & F2 Threshold Optimization on Validation Set
        # -------------------------------------------------------------------------
        logger.info("Step 5: Optimizing decision thresholds at F2 (beta=2.0) on Validation Set...")

        models = {
            "LogisticRegression": (lr_model, lr_val_prob),
            "RandomForest": (rf_model, rf_val_prob),
            "XGBoost_Unweighted": (xgb_unweighted, xgb_unweighted_val_prob),
            "XGBoost_CostSensitive": (xgb_weighted, xgb_weighted_val_prob),
        }

        val_eval_results = {}
        optimal_thresholds = {}

        for name, (mod, probs) in models.items():
            opt_thresh, best_f2 = find_optimal_fbeta_threshold(y_val, probs, beta=2.0)
            optimal_thresholds[name] = opt_thresh
            metrics_obj = compute_classification_metrics(y_val, probs, threshold=opt_thresh, model_name=name)
            val_eval_results[name] = metrics_obj.to_dict()
            logger.info(
                f"  {name:<22}: Val AUPRC={metrics_obj.auprc:.4f} | Opt Threshold={opt_thresh:.4f} | "
                f"Recall={metrics_obj.recall:.4f} | Precision={metrics_obj.precision:.4f} | F2={metrics_obj.f2:.4f}"
            )

        # Select best model based on validation AUPRC and F2
        best_model_name = max(val_eval_results.keys(), key=lambda k: (val_eval_results[k]["auprc"], val_eval_results[k]["f2"]))
        best_model, best_val_prob = models[best_model_name]
        best_threshold = optimal_thresholds[best_model_name]

        logger.info(f"Best model selected: '{best_model_name}' (Optimal F2 Threshold = {best_threshold:.4f})")

        # -------------------------------------------------------------------------
        # 6. Evaluation on Held-Out Test Set (Untouched until now)
        # -------------------------------------------------------------------------
        logger.info("Step 6: Evaluating best model on Held-Out Test Set...")
        test_prob = best_model.predict_proba(X_test)[:, 1]
        test_metrics = compute_classification_metrics(
            y_test, test_prob, threshold=best_threshold, model_name=f"{best_model_name}_Test"
        ).to_dict()

        logger.info(
            f"  Test Evaluation ({best_model_name}): AUPRC={test_metrics['auprc']:.4f} | "
            f"Recall={test_metrics['recall']:.4f} | Precision={test_metrics['precision']:.4f} | "
            f"F2={test_metrics['f2']:.4f} | ROC-AUC={test_metrics['roc_auc']:.4f}"
        )

        # -------------------------------------------------------------------------
        # 7. SHAP Explainability
        # -------------------------------------------------------------------------
        logger.info("Step 7: Computing SHAP explainability on selected model...")
        bg_sample = X_train[np.random.choice(len(X_train), min(100, len(X_train)), replace=False)]
        shap_explainer = PRISMShapExplainer(best_model, BASELINE_FEATURE_COLUMNS, background_sample=bg_sample)

        eval_sample = X_test[np.random.choice(len(X_test), min(500, len(X_test)), replace=False)]
        global_importance = shap_explainer.get_global_importance(eval_sample)
        logger.info("Top 5 Global Features by SHAP importance:")
        for feat in global_importance[:5]:
            logger.info(f"  {feat['rank']}. {feat['feature']:<25} (Mean |SHAP|: {feat['mean_abs_shap']:.4f})")

        # Save model bundle
        save_model_bundle(
            best_model,
            metrics={"validation": val_eval_results, "test": test_metrics, "optimal_threshold": best_threshold},
            output_dir=model_output_dir,
            feature_names=BASELINE_FEATURE_COLUMNS,
            background_sample=bg_sample,
            bundle_name="prism_best_model",
        )

    # -------------------------------------------------------------------------
    # 8. Phase 3: Fraud Intelligence Layer Execution
    # -------------------------------------------------------------------------
    logger.info("Step 8: Executing Phase 3 Fraud Intelligence Layer...")

    # Build full operational graph
    full_context = build_graph_context(
        df_clean,
        amount_col="amount_usd",
        entity_types=train_priors.node_types,
    )
    full_graph = full_context.graph

    # Run Rule Detectors
    logger.info("  [1/4] Running Heuristic Rule Detectors...")
    rule_suite = RuleDetectorSuite(full_graph, transactions_df=df_clean)
    rule_alerts = rule_suite.detect_all(max_alerts_per_detector=50)
    logger.info(f"        Generated {len(rule_alerts)} rule-based alerts.")

    # Score all operational edges with best model
    logger.info(f"  [2/4] Scoring operational edges using {len(active_features)} features for ML alert generation...")
    X_full_df = extractor.extract_features(df_clean, full_context)
    X_full = X_full_df[active_features].to_numpy(dtype=float)
    full_probs = best_model.predict_proba(X_full)[:, 1]

    edge_scores = {edge_key: float(full_probs[i]) for i, edge_key in enumerate(X_full_df.index)}

    # Generate ML alerts
    ml_alerts = generate_ml_alerts(
        full_graph, edge_scores, threshold=best_threshold, model_name=best_model_name
    )
    logger.info(f"        Generated {len(ml_alerts)} ML-detected alerts at F2 threshold ({best_threshold:.4f}).")

    # Apply 3-Tier Confidence Hierarchy
    logger.info("  [3/4] Fusing into 3-Tier Confidence Hierarchy...")
    tiered_alerts = apply_alert_tiers(rule_alerts, ml_alerts)
    tier_counts = tier_summary(tiered_alerts)
    logger.info(
        f"        Tiered Alerts: Total={tier_counts['total']} | "
        f"Tier 1 (ML+Rule)={tier_counts['tier1']} | "
        f"Tier 2 (ML Only)={tier_counts['tier2']} | "
        f"Tier 3 (Rule Only)={tier_counts['tier3']}"
    )

    # Recurrence Analysis & Escalation
    logger.info("  [4/5] Computing Temporal Recurrence & Escalation (L1 / L2 / L3)...")
    escalated_alerts = compute_recurrence_and_escalate(tiered_alerts, full_graph, window_hours=24.0)

    # Incident Clustering
    logger.info("  [5/5] Clustering into Incidents via Union-Find with Hub Filtering...")
    incidents = cluster_alerts_into_incidents(escalated_alerts, graph=full_graph)
    logger.info(f"        Clustered {len(escalated_alerts)} alerts into {len(incidents)} distinct Incidents.")

    # -------------------------------------------------------------------------
    # 9. Persist Pipeline Artifacts
    # -------------------------------------------------------------------------
    alerts_path = os.path.join(output_dir, "prism_alerts.json")
    incidents_path = os.path.join(output_dir, "prism_incidents.json")
    summary_path = os.path.join(output_dir, "pipeline_summary.json")

    with open(alerts_path, "w") as f:
        json.dump(escalated_alerts, f, indent=2)

    with open(incidents_path, "w") as f:
        json.dump(incidents, f, indent=2)

    recurrence_counts = {
        "level1": sum(1 for a in escalated_alerts if a.get("escalation", {}).get("level") == 1),
        "level2": sum(1 for a in escalated_alerts if a.get("escalation", {}).get("level") == 2),
        "level3": sum(1 for a in escalated_alerts if a.get("escalation", {}).get("level") == 3),
        "missing_timestamp_count": sum(1 for a in escalated_alerts if a.get("escalation", {}).get("missing_timestamp")),
    }
    logger.info(
        f"        Recurrence Levels: L1 (Suspected)={recurrence_counts['level1']} | "
        f"L2 (Multi-Window)={recurrence_counts['level2']} | "
        f"L3 (Serial Ring)={recurrence_counts['level3']} | "
        f"Missing TS={recurrence_counts['missing_timestamp_count']}"
    )

    pipeline_summary = {
        "execution_time_seconds": round(time.perf_counter() - t0, 2),
        "split_summaries": {k: s.__dict__ for k, s in split_summaries.items()},
        "validation_evaluations": val_eval_results,
        "selected_model": best_model_name,
        "optimal_f2_threshold": round(best_threshold, 4),
        "test_evaluation": test_metrics,
        "global_shap_importance": global_importance[:10] if global_importance else [],
        "tier_summary": tier_counts,
        "recurrence_summary": recurrence_counts,
        "total_incidents": len(incidents),
    }

    with open(summary_path, "w") as f:
        json.dump(pipeline_summary, f, indent=2)

    logger.info(f"Pipeline successfully completed in {time.perf_counter() - t0:.2f} seconds.")
    logger.info(f"Outputs written to {output_dir}")

    return {
        "pipeline_summary": pipeline_summary,
        "best_model_name": best_model_name,
        "test_metrics": test_metrics,
        "tier_counts": tier_counts,
        "incident_count": len(incidents),
    }


if __name__ == "__main__":
    benchmark_path = "PRISM/data/processed/ibm_aml/transactions.parquet"
    if not os.path.exists(benchmark_path):
        benchmark_path = "PRISM/data/processed/ibm_aml/transactions.csv"
    run_prism_pipeline(benchmark_path)
