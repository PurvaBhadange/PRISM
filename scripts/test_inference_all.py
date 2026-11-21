import json
import pickle
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
import torch

ROOT = Path(__file__).resolve().parent.parent

from ml.features.extractor import BASELINE_FEATURE_COLUMNS
from ml.models.gnn.dataset import GraphSnapshot, build_all_gnn_snapshots, NODE_FEATURE_NAMES
from ml.models.gnn.models import DirectionalGAT, DirectionalGraphSAGE
from ml.models.gnn.scaling import GraphFeatureScaler
from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split

NON_ENTITY_COLS = [c for c in BASELINE_FEATURE_COLUMNS if not (
    c.startswith("sender_is_") or c.startswith("receiver_is_")
)]

def main():
    t0 = time.time()
    print("Loading transactions.parquet...")
    data_path = ROOT / "data/processed/ibm_aml/transactions.parquet"
    df_raw = pd.read_parquet(data_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    train_df, val_df, test_df, _ = chronological_split(df_clean)

    print("Building GNN snapshots...")
    train_raw, val_raw, test_raw = build_all_gnn_snapshots(train_df, val_df, test_df, "amount_usd")
    scaler_path = ROOT / "data/models/graphsage_v2_scaler.json"
    scaler = GraphFeatureScaler.load(scaler_path)

    val_snap = scaler.transform_snapshot(val_raw)
    test_snap = scaler.transform_snapshot(test_raw)

    y_val = val_snap.y.cpu().numpy().astype(int)
    y_test = test_snap.y.cpu().numpy().astype(int)

    print(f"Dataset ready in {time.time()-t0:.2f}s. Val edges: {len(y_val)}, Test edges: {len(y_test)}")

    # 1. Operational XGBoost
    print("\n--- Operational XGBoost (data/models/prism_xgb_notype_seed0.pkl) ---")
    xgb_path = ROOT / "data/models/prism_xgb_notype_seed0.pkl"
    with open(xgb_path, "rb") as f:
        xgb_bundle = pickle.load(f)
    xgb_model = xgb_bundle["model"]
    
    # Feature matrix for XGBoost
    val_edge_df = pd.DataFrame(val_raw.edge_attr.numpy(), columns=BASELINE_FEATURE_COLUMNS)
    test_edge_df = pd.DataFrame(test_raw.edge_attr.numpy(), columns=BASELINE_FEATURE_COLUMNS)

    X_val_xgb = val_edge_df[NON_ENTITY_COLS].to_numpy(dtype=float)
    X_test_xgb = test_edge_df[NON_ENTITY_COLS].to_numpy(dtype=float)

    xgb_val_probs = xgb_model.predict_proba(X_val_xgb)[:, 1]
    xgb_test_probs = xgb_model.predict_proba(X_test_xgb)[:, 1]

    xgb_val_auprc = average_precision_score(y_val, xgb_val_probs)
    xgb_test_auprc = average_precision_score(y_test, xgb_test_probs)
    print(f"Operational XGBoost Live Inference: Val AUPRC = {xgb_val_auprc:.4f}, Test AUPRC = {xgb_test_auprc:.4f}")

    # 2. GNN Models
    models_to_test = [
        ("DirectionalGraphSAGE", 0, "gnn_ext_directionalgraphsage_seed0.pt"),
        ("DirectionalGraphSAGE", 1, "gnn_ext_directionalgraphsage_seed1.pt"),
        ("DirectionalGraphSAGE", 2, "gnn_ext_directionalgraphsage_seed2.pt"),
        ("DirectionalGAT", 0, "gnn_ext_directionalgat_seed0.pt"),
        ("DirectionalGAT", 1, "gnn_ext_directionalgat_seed1.pt"),
        ("DirectionalGAT", 2, "gnn_ext_directionalgat_seed2.pt"),
    ]

    results = []
    gnn_test_probs_dict = {}
    gnn_val_probs_dict = {}

    for arch, seed, filename in models_to_test:
        ckpt_path = ROOT / "data/models" / filename
        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        if arch == "DirectionalGAT":
            model = DirectionalGAT(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2, heads=4, dropout=0.2)
        else:
            model = DirectionalGraphSAGE(node_in_dim=14, edge_in_dim=30, hidden_dim=64, num_layers=2, dropout=0.2)
        model.load_state_dict(ckpt["state_dict"])
        model.eval()

        with torch.no_grad():
            v_probs = torch.sigmoid(model(val_snap)).cpu().numpy()
            t_probs = torch.sigmoid(model(test_snap)).cpu().numpy()

        v_auprc = average_precision_score(y_val, v_probs)
        t_auprc = average_precision_score(y_test, t_probs)
        best_ep = ckpt.get("best_epoch")
        saved_val_au = ckpt.get("val_metrics", {}).get("auprc")
        saved_test_au = ckpt.get("test_metrics", {}).get("auprc")

        match_val = abs(v_auprc - saved_val_au) < 1e-3
        match_test = abs(t_auprc - saved_test_au) < 1e-3

        print(f"{filename:40s} | Ep: {best_ep:3d} | Live Val: {v_auprc:.4f} (Saved: {saved_val_au:.4f}) {'MATCH' if match_val else 'DIFF'} | Live Test: {t_auprc:.4f} (Saved: {saved_test_au:.4f}) {'MATCH' if match_test else 'DIFF'}")
        
        results.append({
            "model": f"{arch} (Seed {seed})",
            "checkpoint": f"data/models/{filename}",
            "seed": seed,
            "epochs": best_ep,
            "val_auprc": round(v_auprc, 4),
            "test_auprc": round(t_auprc, 4),
            "live_match": match_val and match_test,
        })
        gnn_test_probs_dict[filename] = t_probs
        gnn_val_probs_dict[filename] = v_probs

    # 3. Paired Bootstrap against OPERATIONAL XGBoost for Best GNN (Seed 2)
    print("\n--- Paired Bootstrap: Best GNN (Seed 2) vs OPERATIONAL XGBoost ---")
    best_gnn_probs = gnn_test_probs_dict["gnn_ext_directionalgraphsage_seed2.pt"]
    np.random.seed(42)
    n_samples = len(y_test)
    n_resamples = 1000
    diffs = []
    for _ in range(n_resamples):
        idx = np.random.choice(n_samples, size=n_samples, replace=True)
        if y_test[idx].sum() == 0:
            continue
        au_gnn = average_precision_score(y_test[idx], best_gnn_probs[idx])
        au_xgb = average_precision_score(y_test[idx], xgb_test_probs[idx])
        diffs.append(au_gnn - au_xgb)

    diffs_arr = np.array(diffs)
    ci_lower = float(np.percentile(diffs_arr, 2.5))
    ci_upper = float(np.percentile(diffs_arr, 97.5))
    mean_diff = float(np.mean(diffs_arr))
    point_diff = average_precision_score(y_test, best_gnn_probs) - xgb_test_auprc
    print(f"Point Difference: {point_diff:+.4f}")
    print(f"Bootstrap Mean Diff: {mean_diff:+.4f}")
    print(f"95% Bootstrap CI: [{ci_lower:.4f}, {ci_upper:.4f}]")
    print(f"Strictly Positive: {ci_lower > 0}")

if __name__ == "__main__":
    main()
