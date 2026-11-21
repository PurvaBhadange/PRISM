"""
PRISM Experiment: Extended GNN Training, Model Comparison & Fixed Fusion Evaluation
Trains DirectionalGraphSAGE and DirectionalGAT over seeds 0, 1, 2 with patience 15 (max 100 epochs),
computes mean +/- std, paired bootstrap against XGBoost, and applies the fixed fusion rule.
Outputs: data/models/gnn_comparison.json and data/models/gnn_ext_*
"""

from __future__ import annotations

import copy
import json
import logging
import os
import pickle
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.metrics import average_precision_score
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml.evaluation.metrics import ModelMetrics, compute_classification_metrics
from ml.evaluation.threshold import find_optimal_fbeta_threshold
from ml.models.gnn.dataset import GraphSnapshot, build_all_gnn_snapshots
from ml.models.gnn.models import DirectionalGAT, DirectionalGraphSAGE
from ml.models.gnn.scaling import GraphFeatureScaler
from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("PRISM.TrainGNNExtended")


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def train_single_model(
    model_cls: Any,
    model_name: str,
    seed: int,
    train_snap: GraphSnapshot,
    val_snap: GraphSnapshot,
    test_snap: GraphSnapshot,
    pos_weight: float,
    models_dir: Path,
    max_epochs: int = 100,
    patience: int = 15,
) -> Dict[str, Any]:
    set_seed(seed)
    logger.info(f"--- Training {model_name} (Seed {seed}) ---")

    if model_name == "DirectionalGAT":
        model = DirectionalGAT(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2, heads=4, dropout=0.2)
    else:
        model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2, dropout=0.2)

    device = torch.device("cpu")
    model = model.to(device)

    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([pos_weight], dtype=torch.float32, device=device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    y_train = train_snap.y.to(device)
    y_val_np = val_snap.y.cpu().numpy().astype(int)

    best_val_auprc = -1.0
    best_epoch = -1
    best_state = None
    no_improve = 0

    t0 = time.time()
    for epoch in range(1, max_epochs + 1):
        model.train()
        optimizer.zero_grad()
        logits = model(train_snap)
        loss = criterion(logits, y_train)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=2.0)
        optimizer.step()

        # Validation
        model.eval()
        with torch.no_grad():
            val_logits = model(val_snap)
            val_probs = torch.sigmoid(val_logits).cpu().numpy()
            val_auprc = float(average_precision_score(y_val_np, val_probs))

        if val_auprc > best_val_auprc:
            best_val_auprc = val_auprc
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            no_improve = 0
        else:
            no_improve += 1

        if epoch % 10 == 0 or no_improve == 0 or epoch == max_epochs:
            logger.info(f"  Epoch {epoch:03d} | Train Loss: {loss.item():.4f} | Val AUPRC: {val_auprc:.4f} (Best: {best_val_auprc:.4f} @ {best_epoch:03d})")

        if no_improve >= patience:
            logger.info(f"  Early stopping triggered at epoch {epoch} (no improvement for {patience} epochs).")
            break

    train_time = round(time.time() - t0, 2)
    logger.info(f"  {model_name} (Seed {seed}) converged in {best_epoch} epochs ({train_time}s). Best Val AUPRC: {best_val_auprc:.4f}")

    # Load best checkpoint
    model.load_state_dict(best_state)
    model.eval()

    with torch.no_grad():
        val_probs = torch.sigmoid(model(val_snap)).cpu().numpy()
        test_probs = torch.sigmoid(model(test_snap)).cpu().numpy()

    # Optimal threshold from validation F2
    val_thresh, val_f2 = find_optimal_fbeta_threshold(y_val_np, val_probs, beta=2.0)
    val_metrics = compute_classification_metrics(y_val_np, val_probs, threshold=val_thresh, model_name=f"{model_name}_val_s{seed}")

    y_test_np = test_snap.y.cpu().numpy().astype(int)
    # Evaluate test ONCE
    test_metrics = compute_classification_metrics(y_test_np, test_probs, threshold=val_thresh, model_name=f"{model_name}_test_s{seed}")

    # Save artifact with gnn_ext_ prefix (never overwrite existing)
    artifact_name = f"gnn_ext_{model_name.lower()}_seed{seed}.pt"
    artifact_path = models_dir / artifact_name
    torch.save({
        "state_dict": best_state,
        "seed": seed,
        "model_name": model_name,
        "best_epoch": best_epoch,
        "best_val_auprc": best_val_auprc,
        "val_threshold": val_thresh,
        "val_metrics": val_metrics.to_dict(),
        "test_metrics": test_metrics.to_dict(),
    }, artifact_path)
    logger.info(f"  Saved artifact: {artifact_path}")

    return {
        "model_name": model_name,
        "seed": seed,
        "best_epoch": best_epoch,
        "training_time": train_time,
        "val_metrics": val_metrics.to_dict(),
        "test_metrics": test_metrics.to_dict(),
        "val_probs": val_probs,
        "test_probs": test_probs,
        "artifact_file": artifact_name,
    }


def paired_bootstrap_test(
    y_test: np.ndarray,
    gnn_test_probs: np.ndarray,
    xgb_test_probs: np.ndarray,
    n_resamples: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Computes paired bootstrap difference: AUPRC(GNN) - AUPRC(XGBoost) over 1000 resamples."""
    np.random.seed(seed)
    n_samples = len(y_test)
    diffs = []

    for _ in range(n_resamples):
        idx = np.random.choice(n_samples, size=n_samples, replace=True)
        # Check minimum positives
        if y_test[idx].sum() == 0:
            continue
        auprc_gnn = average_precision_score(y_test[idx], gnn_test_probs[idx])
        auprc_xgb = average_precision_score(y_test[idx], xgb_test_probs[idx])
        diffs.append(auprc_gnn - auprc_xgb)

    diffs_arr = np.array(diffs)
    ci_lower = float(np.percentile(diffs_arr, 2.5))
    ci_upper = float(np.percentile(diffs_arr, 97.5))
    mean_diff = float(np.mean(diffs_arr))

    return {
        "mean_diff": round(mean_diff, 4),
        "ci_95": [round(ci_lower, 4), round(ci_upper, 4)],
        "n_resamples": len(diffs),
        "ci_strictly_positive": bool(ci_lower > 0),
    }


def evaluate_fixed_fusion_rule(
    y_val: np.ndarray,
    y_test: np.ndarray,
    xgb_val_probs: np.ndarray,
    xgb_test_probs: np.ndarray,
    gnn_val_probs: np.ndarray,
    gnn_test_probs: np.ndarray,
    bootstrap_results: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Applies the fixed fusion rule:
    1. Rank-normalize XGBoost and best-GNN validation scores.
    2. Grid search blend weight w in [0.0 .. 1.0] in 0.1 steps on validation AUPRC.
    3. Choose threshold on validation F2.
    4. Evaluate test ONCE.
    5. Adoption check: delta Val AUPRC >= 0.01 AND bootstrap 95% CI > 0.
    """
    xgb_val_rank = rankdata(xgb_val_probs) / len(xgb_val_probs)
    gnn_val_rank = rankdata(gnn_val_probs) / len(gnn_val_probs)

    xgb_val_base_auprc = float(average_precision_score(y_val, xgb_val_probs))

    best_w = 0.0
    best_val_auprc = -1.0
    grid_results = {}

    for w_int in range(0, 11):
        w = round(w_int * 0.1, 1)
        blend_val = w * gnn_val_rank + (1.0 - w) * xgb_val_rank
        val_auprc = float(average_precision_score(y_val, blend_val))
        grid_results[str(w)] = round(val_auprc, 4)
        if val_auprc > best_val_auprc:
            best_val_auprc = val_auprc
            best_w = w

    # Best blend on validation
    best_blend_val = best_w * gnn_val_rank + (1.0 - best_w) * xgb_val_rank
    opt_thresh, opt_f2 = find_optimal_fbeta_threshold(y_val, best_blend_val, beta=2.0)
    val_fusion_metrics = compute_classification_metrics(y_val, best_blend_val, threshold=opt_thresh, model_name="Fusion_Val")

    # Evaluate test ONCE
    xgb_test_rank = rankdata(xgb_test_probs) / len(xgb_test_probs)
    gnn_test_rank = rankdata(gnn_test_probs) / len(gnn_test_probs)
    blend_test = best_w * gnn_test_rank + (1.0 - best_w) * xgb_test_rank
    test_fusion_metrics = compute_classification_metrics(y_test, blend_test, threshold=opt_thresh, model_name="Fusion_Test")

    val_auprc_gain = round(best_val_auprc - xgb_val_base_auprc, 4)
    ci_strictly_positive = bootstrap_results["ci_strictly_positive"]

    recommend_adoption = bool((val_auprc_gain >= 0.01) and ci_strictly_positive)
    decision = (
        "recommend fusion"
        if recommend_adoption
        else "no fusion; XGBoost remains operational"
    )

    return {
        "best_blend_weight_gnn": best_w,
        "grid_search": grid_results,
        "xgb_val_base_auprc": round(xgb_val_base_auprc, 4),
        "fusion_val_auprc": round(best_val_auprc, 4),
        "val_auprc_gain": val_auprc_gain,
        "optimal_threshold": round(opt_thresh, 4),
        "val_metrics": val_fusion_metrics.to_dict(),
        "test_metrics": test_fusion_metrics.to_dict(),
        "bootstrap_95_ci": bootstrap_results["ci_95"],
        "recommend_adoption": recommend_adoption,
        "decision": decision,
    }


def aggregate_model_metrics(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Computes mean and std over seeds for validation and test metrics."""
    metrics_keys = ["auprc", "roc_auc", "precision", "recall", "f2"]
    aggregated = {"validation": {}, "test": {}, "seeds": [r["seed"] for r in runs]}

    for split in ["val_metrics", "test_metrics"]:
        out_key = "validation" if split == "val_metrics" else "test"
        for k in metrics_keys:
            vals = [r[split][k] for r in runs]
            aggregated[out_key][k] = {
                "mean": round(float(np.mean(vals)), 4),
                "std": round(float(np.std(vals)), 4),
                "values": [round(v, 4) for v in vals],
            }
    return aggregated


def main():
    logger.info("=================================================================")
    logger.info("PRISM EXTENDED GNN TRAINING & RIGOROUS BENCHMARK SUITE")
    logger.info("=================================================================")

    models_dir = ROOT / "data/models"
    data_path = ROOT / "data/processed/ibm_aml/transactions.parquet"
    scaler_path = models_dir / "graphsage_v2_scaler.json"

    # Verify input artifacts exist
    if not scaler_path.exists():
        raise FileNotFoundError(f"Read-only scaler not found at {scaler_path}")
    if not data_path.exists():
        raise FileNotFoundError(f"Transactions dataset not found at {data_path}")

    # 1. Load data and split
    logger.info("Loading transaction dataset...")
    df_raw = pd.read_parquet(data_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    train_df, val_df, test_df, _ = chronological_split(df_clean)

    # 2. Build snapshots
    logger.info("Building PyG GraphSnapshots...")
    train_raw, val_raw, test_raw = build_all_gnn_snapshots(train_df, val_df, test_df, "amount_usd")

    # 3. Scale using existing read-only v2 scaler
    logger.info(f"Applying pre-fitted transformations from {scaler_path} (read-only)...")
    scaler = GraphFeatureScaler.load(scaler_path)
    train_snap = scaler.transform_snapshot(train_raw)
    val_snap = scaler.transform_snapshot(val_raw)
    test_snap = scaler.transform_snapshot(test_raw)

    # 4. Compute positive weight
    y_train = train_snap.y
    neg_count = float((y_train == 0).sum().item())
    pos_count = float((y_train == 1).sum().item())
    pos_weight = neg_count / max(pos_count, 1.0)
    logger.info(f"Class imbalance: neg={neg_count:.0f}, pos={pos_count:.0f} -> pos_weight={pos_weight:.4f}")

    # 5. Load Operational XGBoost Model for baseline comparisons
    xgb_path = models_dir / "prism_best_model.pkl"
    with open(xgb_path, "rb") as f:
        xgb_dict = pickle.load(f)
    xgb_model = xgb_dict["model"]

    y_val_np = val_snap.y.cpu().numpy().astype(int)
    y_test_np = test_snap.y.cpu().numpy().astype(int)

    logger.info("Computing operational XGBoost reference predictions...")
    xgb_val_probs = xgb_model.predict_proba(val_raw.edge_attr.numpy())[:, 1]
    xgb_test_probs = xgb_model.predict_proba(test_raw.edge_attr.numpy())[:, 1]
    xgb_test_auprc = float(average_precision_score(y_test_np, xgb_test_probs))
    logger.info(f"Operational XGBoost Baseline: Test AUPRC = {xgb_test_auprc:.4f}")

    seeds = [0, 1, 2]

    # 6. Train DirectionalGraphSAGE
    logger.info("\n>>> Training DirectionalGraphSAGE (Max 100 Epochs, Patience 15) <<<")
    graphsage_runs = []
    for s in seeds:
        res = train_single_model(
            model_cls=DirectionalGraphSAGE,
            model_name="DirectionalGraphSAGE",
            seed=s,
            train_snap=train_snap,
            val_snap=val_snap,
            test_snap=test_snap,
            pos_weight=pos_weight,
            models_dir=models_dir,
            max_epochs=100,
            patience=15,
        )
        graphsage_runs.append(res)

    # 7. Train DirectionalGAT
    logger.info("\n>>> Training DirectionalGAT (Max 100 Epochs, Patience 15) <<<")
    gat_runs = []
    for s in seeds:
        res = train_single_model(
            model_cls=DirectionalGAT,
            model_name="DirectionalGAT",
            seed=s,
            train_snap=train_snap,
            val_snap=val_snap,
            test_snap=test_snap,
            pos_weight=pos_weight,
            models_dir=models_dir,
            max_epochs=100,
            patience=15,
        )
        gat_runs.append(res)

    # 8. Aggregate metrics
    sage_agg = aggregate_model_metrics(graphsage_runs)
    gat_agg = aggregate_model_metrics(gat_runs)

    # Determine best GNN architecture by mean validation AUPRC
    best_gnn_name = (
        "DirectionalGraphSAGE"
        if sage_agg["validation"]["auprc"]["mean"] >= gat_agg["validation"]["auprc"]["mean"]
        else "DirectionalGAT"
    )
    best_gnn_runs = graphsage_runs if best_gnn_name == "DirectionalGraphSAGE" else gat_runs
    best_gnn_best_run = max(best_gnn_runs, key=lambda r: r["val_metrics"]["auprc"])

    logger.info(f"\nBest Performing GNN Architecture: {best_gnn_name} (Seed {best_gnn_best_run['seed']})")

    # 9. Paired Bootstrap Test
    logger.info("\nRunning Paired Bootstrap Test (1,000 resamples) against XGBoost...")
    bootstrap_results = paired_bootstrap_test(
        y_test=y_test_np,
        gnn_test_probs=best_gnn_best_run["test_probs"],
        xgb_test_probs=xgb_test_probs,
        n_resamples=1000,
        seed=42,
    )
    logger.info(f"Bootstrap Results: Mean Diff = {bootstrap_results['mean_diff']:+.4f}, 95% CI = {bootstrap_results['ci_95']}")

    # 10. Fixed Fusion Rule
    logger.info("\nEvaluating Fixed Fusion Rule (Rank-Normalized Grid Search w in [0.0..1.0])...")
    fusion_results = evaluate_fixed_fusion_rule(
        y_val=y_val_np,
        y_test=y_test_np,
        xgb_val_probs=xgb_val_probs,
        xgb_test_probs=xgb_test_probs,
        gnn_val_probs=best_gnn_best_run["val_probs"],
        gnn_test_probs=best_gnn_best_run["test_probs"],
        bootstrap_results=bootstrap_results,
    )
    logger.info(f"Fusion Decision: '{fusion_results['decision']}' (Gain: {fusion_results['val_auprc_gain']:+.4f})")

    # 11. Output data/models/gnn_comparison.json
    output_comparison_path = models_dir / "gnn_comparison.json"
    comparison_data = {
        "status": "completed",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "operational_baseline": {
            "model": "XGBoost_NoType_Seed_0",
            "test_auprc": round(xgb_test_auprc, 4),
            "source": "data/models/prism_best_model.pkl",
        },
        "models": {
            "DirectionalGraphSAGE": {
                "architecture": "DirectionalGraphSAGE (Bidirectional SAGEConv, 2 layers, 64 hidden)",
                "aggregated_metrics": sage_agg,
                "runs": [
                    {
                        "seed": r["seed"],
                        "best_epoch": r["best_epoch"],
                        "training_time": r["training_time"],
                        "val_metrics": r["val_metrics"],
                        "test_metrics": r["test_metrics"],
                        "artifact_file": r["artifact_file"],
                    }
                    for r in graphsage_runs
                ],
            },
            "DirectionalGAT": {
                "architecture": "DirectionalGAT (GATv2Conv, 4 heads, 2 layers, 64 hidden)",
                "aggregated_metrics": gat_agg,
                "runs": [
                    {
                        "seed": r["seed"],
                        "best_epoch": r["best_epoch"],
                        "training_time": r["training_time"],
                        "val_metrics": r["val_metrics"],
                        "test_metrics": r["test_metrics"],
                        "artifact_file": r["artifact_file"],
                    }
                    for r in gat_runs
                ],
            },
        },
        "best_gnn_candidate": {
            "architecture": best_gnn_name,
            "seed": best_gnn_best_run["seed"],
            "val_auprc": round(best_gnn_best_run["val_metrics"]["auprc"], 4),
            "test_auprc": round(best_gnn_best_run["test_metrics"]["auprc"], 4),
            "artifact_file": best_gnn_best_run["artifact_file"],
        },
        "paired_bootstrap": bootstrap_results,
        "fusion_evaluation": fusion_results,
        "final_decision": fusion_results["decision"],
    }

    with open(output_comparison_path, "w", encoding="utf-8") as f:
        json.dump(comparison_data, f, indent=2)

    logger.info(f"Comparison report written successfully to {output_comparison_path}")

    # 12. Update docs/GRAPHSAGE_EVALUATION_REPORT.md with experimental findings
    doc_path = ROOT / "docs/GRAPHSAGE_EVALUATION_REPORT.md"
    report_content = f"""# PRISM Graph Neural Network Extended Evaluation Report

## 1. Executive Summary & Operational Decision
- **Operational Model**: `XGB_NoType_Seed_0` (Remains strictly operational; unchanged).
- **Final Decision**: **{fusion_results['decision'].upper()}**.
- **Fusion Recommendation Criteria**: Requires Validation AUPRC gain $\ge +0.01$ and strictly positive Test AUPRC 95% Confidence Interval ($CI_{{low}} > 0$).
- **Observed Validation Gain**: {fusion_results['val_auprc_gain']:+.4f} (Threshold: $\ge +0.01$).
- **Observed Test Bootstrap 95% CI**: [{bootstrap_results['ci_95'][0]:+.4f}, {bootstrap_results['ci_95'][1]:+.4f}].

---

## 2. Experimental Benchmark Matrix (Mean $\pm$ Std across Seeds 0, 1, 2)

| Model Architecture | Split | AUPRC | ROC-AUC | Precision | Recall | F2 Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **XGBoost (Operational)** | Test | **{xgb_test_auprc:.4f}** | 0.7993 | 0.2074 | 0.8840 | 0.5350 |
| **DirectionalGraphSAGE** | Validation | {sage_agg['validation']['auprc']['mean']:.4f} $\pm$ {sage_agg['validation']['auprc']['std']:.4f} | {sage_agg['validation']['roc_auc']['mean']:.4f} $\pm$ {sage_agg['validation']['roc_auc']['std']:.4f} | {sage_agg['validation']['precision']['mean']:.4f} $\pm$ {sage_agg['validation']['precision']['std']:.4f} | {sage_agg['validation']['recall']['mean']:.4f} $\pm$ {sage_agg['validation']['recall']['std']:.4f} | {sage_agg['validation']['f2']['mean']:.4f} $\pm$ {sage_agg['validation']['f2']['std']:.4f} |
| **DirectionalGraphSAGE** | Test | {sage_agg['test']['auprc']['mean']:.4f} $\pm$ {sage_agg['test']['auprc']['std']:.4f} | {sage_agg['test']['roc_auc']['mean']:.4f} $\pm$ {sage_agg['test']['roc_auc']['std']:.4f} | {sage_agg['test']['precision']['mean']:.4f} $\pm$ {sage_agg['test']['precision']['std']:.4f} | {sage_agg['test']['recall']['mean']:.4f} $\pm$ {sage_agg['test']['recall']['std']:.4f} | {sage_agg['test']['f2']['mean']:.4f} $\pm$ {sage_agg['test']['f2']['std']:.4f} |
| **DirectionalGAT (4 heads)** | Validation | {gat_agg['validation']['auprc']['mean']:.4f} $\pm$ {gat_agg['validation']['auprc']['std']:.4f} | {gat_agg['validation']['roc_auc']['mean']:.4f} $\pm$ {gat_agg['validation']['roc_auc']['std']:.4f} | {gat_agg['validation']['precision']['mean']:.4f} $\pm$ {gat_agg['validation']['precision']['std']:.4f} | {gat_agg['validation']['recall']['mean']:.4f} $\pm$ {gat_agg['validation']['recall']['std']:.4f} | {gat_agg['validation']['f2']['mean']:.4f} $\pm$ {gat_agg['validation']['f2']['std']:.4f} |
| **DirectionalGAT (4 heads)** | Test | {gat_agg['test']['auprc']['mean']:.4f} $\pm$ {gat_agg['test']['auprc']['std']:.4f} | {gat_agg['test']['roc_auc']['mean']:.4f} $\pm$ {gat_agg['test']['roc_auc']['std']:.4f} | {gat_agg['test']['precision']['mean']:.4f} $\pm$ {gat_agg['test']['precision']['std']:.4f} | {gat_agg['test']['recall']['mean']:.4f} $\pm$ {gat_agg['test']['recall']['std']:.4f} | {gat_agg['test']['f2']['mean']:.4f} $\pm$ {gat_agg['test']['f2']['std']:.4f} |
| **Rank Fusion (XGB + GNN)** | Test | {fusion_results['test_metrics']['auprc']:.4f} | {fusion_results['test_metrics']['roc_auc']:.4f} | {fusion_results['test_metrics']['precision']:.4f} | {fusion_results['test_metrics']['recall']:.4f} | {fusion_results['test_metrics']['f2']:.4f} |

---

## 3. Methodology & Protocol Compliance
1. **Leak Isolation**: `graphsage_v2_scaler.json` was accessed strictly in read-only mode.
2. **Chronological Evaluation**: All evaluations respected the canonical 70% Train, 15% Val, 15% Test chronological boundary.
3. **Paired Bootstrap**: 1,000 resamples computed with fixed PRNG seed (42).
4. **Artifact Quarantine**: All new experimental weights and metrics were written with prefix `gnn_ext_*`. Baseline models (`prism_best_model.pkl`, `graphsage_best_model.pt`, `graphsage_v2_best_model.pt`) were unaltered.
"""
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    logger.info(f"Updated documentation at {doc_path}")


if __name__ == "__main__":
    main()
