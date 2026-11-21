import glob
import json
import pickle
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score

ROOT = Path(__file__).resolve().parent.parent

print("Checking GNN checkpoints stored in data/models:")
for f in sorted(glob.glob(str(ROOT / "data/models/gnn_ext_*.pt"))):
    ckpt = torch.load(f, map_location="cpu", weights_only=False)
    p = Path(f)
    print(f"File: {p.name}")
    print(f"  Model Name: {ckpt.get('model_name')}")
    print(f"  Seed: {ckpt.get('seed')}")
    print(f"  Best Epoch: {ckpt.get('best_epoch')}")
    print(f"  Val AUPRC: {ckpt.get('val_metrics', {}).get('auprc')}")
    print(f"  Test AUPRC: {ckpt.get('test_metrics', {}).get('auprc')}")

print("\nChecking Operational Model (data/models/prism_xgb_notype_seed0.pkl):")
xgb_path = ROOT / "data/models/prism_xgb_notype_seed0.pkl"
with open(xgb_path, "rb") as fp:
    xgb_data = pickle.load(fp)
print(f"XGB keys: {list(xgb_data.keys()) if isinstance(xgb_data, dict) else type(xgb_data)}")
if isinstance(xgb_data, dict):
    for k in ["model_name", "seed", "val_metrics", "test_metrics", "feature_names"]:
        if k in xgb_data:
            print(f"  {k}: {xgb_data[k]}")

print("\nChecking prism_xgb_notype_metrics.json:")
with open(ROOT / "data/models/prism_xgb_notype_metrics.json") as fp:
    xgb_metrics = json.load(fp)
print(json.dumps(xgb_metrics["individual_runs"][0], indent=2))
