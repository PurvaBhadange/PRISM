"""
PRISM Experiment: Train and Benchmark Direction-Preserving Inductive GraphSAGE v2.
Integrates leak-free training-fitted standardization on continuous features,
preserves binary indicators, enforces explicit PRNG seeding,
and evaluates performance against GraphSAGE v1 and Champion XGBoost.
"""

from __future__ import annotations

import json
import logging
import random
import sys
import time
from pathlib import Path

# Ensure PRISM root is in sys.path
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

import numpy as np
import pandas as pd
import torch

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split
from ml.models.gnn.dataset import build_all_gnn_snapshots
from ml.models.gnn.models import DirectionalGraphSAGE
from ml.models.gnn.scaling import GraphFeatureScaler
from ml.models.gnn.trainer import GraphSAGETrainer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("PRISM.TrainGraphSAGE_v2")

SEED: int = 42


def set_seed(seed: int = SEED) -> None:
    """Set explicit random seeds across all libraries."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def main():
    start_time = time.time()
    set_seed(SEED)
    logger.info(f"Initialized PRNG seeds with SEED={SEED}")

    data_path = Path("PRISM/data/processed/ibm_aml/transactions.parquet")
    if not data_path.exists():
        data_path = Path("data/processed/ibm_aml/transactions.parquet")
    if not data_path.exists():
        raise FileNotFoundError(f"Cannot find transactions dataset at {data_path}")

    logger.info(f"Loading transactions dataset from {data_path}...")
    df_raw = pd.read_parquet(data_path)
    logger.info(f"Loaded {len(df_raw):,} raw transactions.")

    # 1. Clean, USD convert, and sort chronologically
    logger.info("Cleaning and chronologically sorting transactions...")
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    # 2. Chronological Split (70% Train, 15% Val, 15% Test)
    logger.info("Partitioning into chronological Train (70%), Val (15%), Test (15%)...")
    train_df, val_df, test_df, summaries = chronological_split(df_clean)
    logger.info(
        f"Splits: Train={len(train_df):,} txns ({summaries['train'].fraud_count} fraud), "
        f"Val={len(val_df):,} txns ({summaries['val'].fraud_count} fraud), "
        f"Test={len(test_df):,} txns ({summaries['test'].fraud_count} fraud)"
    )

    # 3. Build Raw GraphSnapshots
    logger.info("Building PyG GraphSnapshots with 14-dim node features and 30-dim edge features...")
    t0 = time.time()
    train_raw, val_raw, test_raw = build_all_gnn_snapshots(
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        amount_col="amount_usd",
    )
    logger.info(f"Raw snapshots built in {time.time() - t0:.2f}s.")

    # 4. Fit Feature Scaler Exclusively on Training Data
    models_dir = Path("PRISM/data/models")
    if not models_dir.exists():
        models_dir = Path("data/models")
    scaler_path = models_dir / "graphsage_v2_scaler.json"

    logger.info("Fitting GraphFeatureScaler strictly on training node and edge continuous features...")
    scaler = GraphFeatureScaler()
    scaler.fit(train_raw.x, train_raw.edge_attr)
    scaler.save(scaler_path)

    # 5. Transform Train, Validation, and Test Snapshots
    logger.info("Applying training-fitted transformations to Train, Val, and Test snapshots...")
    train_snapshot = scaler.transform_snapshot(train_raw)
    val_snapshot = scaler.transform_snapshot(val_raw)
    test_snapshot = scaler.transform_snapshot(test_raw)

    # 6. Compute training pos_weight
    y_train = train_snapshot.y
    neg_count = float((y_train == 0).sum().item())
    pos_count = float((y_train == 1).sum().item())
    pos_weight = neg_count / max(pos_count, 1.0)
    logger.info(f"Training edge class distribution: {neg_count:.0f} legit, {pos_count:.0f} fraud -> pos_weight = {pos_weight:.4f}")

    # 7. Initialize DirectionalGraphSAGE Model
    set_seed(SEED)
    model = DirectionalGraphSAGE(
        node_in_dim=14,
        edge_in_dim=30,
        hidden_dim=64,
        num_layers=2,
        dropout=0.2,
    )
    logger.info(f"Initialized DirectionalGraphSAGE v2:\n{model}")

    # 8. Initialize Trainer
    trainer = GraphSAGETrainer(
        model=model,
        lr=0.001,
        weight_decay=1e-4,
        pos_weight=pos_weight,
        device="cpu",
    )

    # 9. Fit on Train, Tune on Val
    logger.info("Commencing GraphSAGE v2 model training...")
    fit_summary = trainer.fit(
        train_snapshot=train_snapshot,
        val_snapshot=val_snapshot,
        epochs=25,
        patience=8,
    )

    # 10. Evaluate on Validation Set
    val_thresh = fit_summary["best_val_threshold"]
    val_metrics, _ = trainer.evaluate(val_snapshot, threshold=val_thresh, split_name="val_v2")
    logger.info("=" * 60)
    logger.info("VALIDATION SET RESULTS (GraphSAGE v2 with Scaled Features):")
    logger.info(f"Optimal Threshold: {val_metrics.threshold:.4f}")
    logger.info(f"Precision:         {val_metrics.precision:.4f}")
    logger.info(f"Recall:            {val_metrics.recall:.4f}")
    logger.info(f"F1 Score:          {val_metrics.f1:.4f}")
    logger.info(f"F2 Score:          {val_metrics.f2:.4f}")
    logger.info(f"AUPRC:             {val_metrics.auprc:.4f}")
    logger.info(f"ROC-AUC:           {val_metrics.roc_auc:.4f}")
    logger.info(f"Confusion Matrix:  TP={val_metrics.true_positives}, FP={val_metrics.false_positives}, "
                f"TN={val_metrics.true_negatives}, FN={val_metrics.false_negatives}")

    # 11. Quarantined Evaluation on Held-Out Test Set
    test_metrics, _ = trainer.evaluate(test_snapshot, threshold=val_thresh, split_name="test_v2")
    logger.info("=" * 60)
    logger.info("HELD-OUT TEST SET RESULTS (GraphSAGE v2 with Scaled Features):")
    logger.info(f"Decision Threshold: {test_metrics.threshold:.4f} (from validation)")
    logger.info(f"Precision:          {test_metrics.precision:.4f}")
    logger.info(f"Recall:             {test_metrics.recall:.4f}")
    logger.info(f"F1 Score:           {test_metrics.f1:.4f}")
    logger.info(f"F2 Score:           {test_metrics.f2:.4f}")
    logger.info(f"AUPRC:              {test_metrics.auprc:.4f}")
    logger.info(f"ROC-AUC:            {test_metrics.roc_auc:.4f}")
    logger.info(f"Confusion Matrix:   TP={test_metrics.true_positives}, FP={test_metrics.false_positives}, "
                f"TN={test_metrics.true_negatives}, FN={test_metrics.false_negatives}")
    logger.info("=" * 60)

    # 12. Persist v2 Model and Metrics (Distinct from v1)
    model_path = models_dir / "graphsage_v2_best_model.pt"
    metrics_path = models_dir / "graphsage_v2_metrics.json"

    trainer.save_checkpoint(
        model_path=model_path,
        metrics_path=metrics_path,
        val_metrics=val_metrics,
        test_metrics=test_metrics,
        extra_metadata={
            "experiment_version": "v2_feature_scaled",
            "seed": SEED,
            "pos_weight": pos_weight,
            "training_time_seconds": round(time.time() - start_time, 2),
            "architecture": "DirectionalGraphSAGE",
            "node_in_dim": 14,
            "edge_in_dim": 30,
            "hidden_dim": 64,
            "num_layers": 2,
            "scaler_file": "graphsage_v2_scaler.json",
            "zero_variance_node_cols": scaler.zero_variance_node_cols,
            "zero_variance_edge_cols": scaler.zero_variance_edge_cols,
        },
    )

    logger.info(f"GraphSAGE v2 experiment completed in {time.time() - start_time:.2f}s.")


if __name__ == "__main__":
    main()
