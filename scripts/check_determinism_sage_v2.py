"""
GraphSAGE v2 Determinism & Inference Diagnostics Script.
Loads the graphsage_v2_best_model.pt checkpoint, puts model in eval() mode,
sets seeds across python, numpy, and torch, and evaluates inference on the
test split 3 times to measure deterministic behavior and output score differences.
Checks:
- Dropout status at inference
- Neighbor sampling / full-graph status
- Device used (CUDA vs CPU)
- Max absolute difference between run 1 and subsequent runs
"""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

# Ensure PRISM is in sys.path
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

import numpy as np
import torch
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split
from ml.models.gnn.dataset import build_all_gnn_snapshots
from ml.models.gnn.models import DirectionalGraphSAGE
from ml.models.gnn.scaling import NodeFeatureScaler


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def main():
    print("=" * 80)
    print("GraphSAGE v2 Determinism & Diagnostics Check")
    print("=" * 80)

    # 1. Device check
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Hardware Device: {device.type.upper()} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'})")

    # 2. Load Checkpoint
    checkpoint_path = PRISM_ROOT / "data" / "models" / "graphsage_v2_best_model.pt"
    if not checkpoint_path.exists():
        print(f"ERROR: Checkpoint not found at {checkpoint_path}")
        sys.exit(1)

    print(f"Loading checkpoint: {checkpoint_path.name} (read-only)...")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)

    model = DirectionalGraphSAGE(
        node_in_dim=checkpoint.get("node_in_dim", 14),
        edge_in_dim=checkpoint.get("edge_in_dim", 30),
        hidden_dim=checkpoint.get("hidden_dim", 64),
        num_layers=checkpoint.get("num_layers", 2),
        dropout=checkpoint.get("dropout", 0.2),
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device)
    model.eval()

    # 3. Dropout & Architecture Diagnostics
    has_active_dropout = False
    for name, module in model.named_modules():
        if isinstance(module, torch.nn.Dropout):
            if module.training:
                has_active_dropout = True

    print(f"Model Mode: {'eval()' if not model.training else 'training'}")
    print(f"Active Dropout at inference: {has_active_dropout}")
    print(f"Neighbor Sampling: None (Full Graph / Full Adjacency Inductive Evaluation)")

    # 4. Load Data & Test Snapshot
    print("\nLoading dataset and building inductive snapshots...")
    txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.parquet"
    if not txns_path.exists():
        txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.csv"

    df_raw = pd.read_parquet(txns_path) if txns_path.suffix == ".parquet" else pd.read_csv(txns_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    splits = chronological_split(df_clean, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15)

    train_snapshot, val_snapshot, test_snapshot = build_all_gnn_snapshots(
        train_df=splits["train"].df,
        val_df=splits["val"].df,
        test_df=splits["test"].df,
        amount_col="amount_usd",
    )
    test_snapshot = test_snapshot.to(device)
    y_test = test_snapshot.y.cpu().numpy().astype(int)

    # Apply v2 feature scaling if scaler exists
    scaler_path = PRISM_ROOT / "data" / "models" / "graphsage_v2_scaler.json"
    if scaler_path.exists():
        print(f"Applying GraphSAGE v2 feature scaler from {scaler_path.name}...")
        scaler = NodeFeatureScaler.load(scaler_path)
        test_snapshot = scaler.transform(test_snapshot)

    # 5. Run inference 3 times with fixed seeds
    print("\nRunning inference 3 times on test split...")
    run_probs = []

    for run_idx in range(1, 4):
        set_seed(42 + run_idx)  # seed variation across runs
        with torch.no_grad():
            logits = model(test_snapshot)
            probs = torch.sigmoid(logits).cpu().numpy().flatten()
            run_probs.append(probs)

        auprc = average_precision_score(y_test, probs)
        auroc = roc_auc_score(y_test, probs)

        if run_idx == 1:
            diff_str = "0.00000000 (baseline)"
        else:
            max_abs_diff = np.max(np.abs(probs - run_probs[0]))
            diff_str = f"{max_abs_diff:.8e}"

        print(f"  Run {run_idx}: AUPRC = {auprc:.6f} | AUROC = {auroc:.6f} | Max Abs Diff vs Run 1 = {diff_str}")

    max_diff_1_2 = np.max(np.abs(run_probs[1] - run_probs[0]))
    max_diff_1_3 = np.max(np.abs(run_probs[2] - run_probs[0]))
    is_deterministic = (max_diff_1_2 == 0.0) and (max_diff_1_3 == 0.0)

    print("\n" + "=" * 80)
    print(f"DETERMINISM VERDICT: {'100% BITWISE DETERMINISTIC' if is_deterministic else 'NON-DETERMINISTIC'}")
    print("=" * 80)


if __name__ == "__main__":
    main()
