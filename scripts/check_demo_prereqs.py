"""
PRISM Demo Prerequisites Checker
Verifies that all required datasets, model artifacts, configuration files,
and frontend dependencies exist and are non-empty before launching the demo workstation.
Exits with code 0 if all prerequisites are satisfied, or 1 with an actionable error list.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

REQUIRED_DATA_FILES = [
    "data/processed/ibm_aml/transactions.parquet",
    "data/processed/pipeline_outputs_v2/prism_alerts.json",
    "data/processed/pipeline_outputs_v2/prism_incidents.json",
    "data/processed/pipeline_outputs_v2/pipeline_summary.json",
]

REQUIRED_MODEL_FILES = [
    "data/models/OPERATIONAL_MODEL.json",
    "data/models/prism_xgb_notype_seed0.pkl",
    "data/models/prism_xgb_notype_metrics.json",
    "data/models/graphsage_v2_best_model.pt",
    "data/models/graphsage_v2_metrics.json",
    "data/models/graphsage_v2_scaler.json",
]

OPTIONAL_LEGACY_FILES = [
    "data/models/prism_best_model.pkl",
    "data/models/prism_best_model_metrics.json",
    "data/models/graphsage_best_model.pt",
    "data/models/graphsage_metrics.json",
]

REQUIRED_FRONTEND_PATHS = [
    "frontend/package.json",
    "frontend/node_modules",
    "frontend/src/App.jsx",
]


def check_prerequisites() -> int:
    missing: list[str] = []
    present: list[str] = []

    print("=" * 70)
    print("PRISM DEMO PRE-FLIGHT VERIFICATION")
    print(f"Working Directory: {ROOT_DIR}")
    print("=" * 70)

    # 1. Check Data Files
    print("\n[1/3] Inspecting Surveillance Datasets...")
    for rel_path in REQUIRED_DATA_FILES:
        target = ROOT_DIR / rel_path
        if target.exists() and target.stat().st_size > 0:
            size_mb = target.stat().st_size / (1024 * 1024)
            present.append(f"DATA:  {rel_path} ({size_mb:.2f} MB)")
            print(f"  [OK] {rel_path} ({size_mb:.2f} MB)")
        else:
            missing.append(f"DATA:  {rel_path}")
            print(f"  [MISSING] {rel_path}")

    # 2. Check Model Files
    print("\n[2/3] Inspecting Model Artifacts...")
    for rel_path in REQUIRED_MODEL_FILES:
        target = ROOT_DIR / rel_path
        if target.exists() and target.stat().st_size > 0:
            size_kb = target.stat().st_size / 1024
            present.append(f"MODEL: {rel_path} ({size_kb:.1f} KB)")
            print(f"  [OK] {rel_path} ({size_kb:.1f} KB)")
        else:
            missing.append(f"MODEL: {rel_path}")
            print(f"  [MISSING] {rel_path}")

    # 3. Check Frontend Paths
    print("\n[3/3] Inspecting Frontend Dependencies...")
    for rel_path in REQUIRED_FRONTEND_PATHS:
        target = ROOT_DIR / rel_path
        if target.exists():
            present.append(f"FRONTEND: {rel_path}")
            print(f"  [OK] {rel_path}")
        else:
            missing.append(f"FRONTEND: {rel_path}")
            print(f"  [MISSING] {rel_path}")

    print("\n" + "=" * 70)
    if missing:
        print(f"FAILURE: {len(missing)} required item(s) are missing:")
        for item in missing:
            print(f"  - {item}")
        print("\nPlease generate or restore missing files before starting demo.")
        print("=" * 70)
        return 1

    print(f"SUCCESS: All {len(present)} required prerequisites are present and verified.")
    print("System is ready for local surveillance demo launch.")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(check_prerequisites())
