"""
Script to regenerate Phase 3 surveillance artifacts into data/processed/pipeline_outputs_v2/
using the operational 24-feature XGBoost model (seed 0).
Guarantees:
- Output directory is isolated to data/processed/pipeline_outputs_v2/
- Does NOT overwrite any existing champion or GraphSAGE model/metric/scaler artifacts.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Ensure PRISM is in sys.path
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

from ml.pipelines.runner import run_prism_pipeline

# 24 Operational features from OPERATIONAL_MODEL.json
OPERATIONAL_FEATURES = [
    "log_total_amount",
    "log_avg_amount",
    "log_max_amount",
    "log_min_amount",
    "amount_cv",
    "time_span_hours",
    "night_ratio",
    "weekend_ratio",
    "txn_count",
    "sender_in_degree",
    "sender_out_degree",
    "sender_log_in_strength",
    "sender_log_out_strength",
    "receiver_in_degree",
    "receiver_out_degree",
    "receiver_log_in_strength",
    "receiver_log_out_strength",
    "same_branch",
    "in_scc_3plus",
    "channel_diversity",
    "rail_diversity",
    "high_value_rail_share",
    "upi_share",
    "near_threshold_score",
]

OUTPUT_DIR = PRISM_ROOT / "data" / "processed" / "pipeline_outputs_v2"
MODEL_PATH = PRISM_ROOT / "data" / "models" / "prism_xgb_notype_seed0.pkl"


def main():
    print("=" * 80)
    print("Regenerating Phase 3 Outputs using Operational 24-Feature XGBoost Model")
    print("=" * 80)
    print(f"Target Output Directory: {OUTPUT_DIR}")
    print(f"Model Path: {MODEL_PATH}")
    print(f"Feature Count: {len(OPERATIONAL_FEATURES)}")

    # Verify no entity-type features
    forbidden = [f for f in OPERATIONAL_FEATURES if "is_type" in f or "sender_is" in f or "receiver_is" in f]
    assert len(forbidden) == 0, f"ERROR: Forbidden entity-type features found: {forbidden}"

    txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.parquet"
    if not txns_path.exists():
        txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.csv"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = run_prism_pipeline(
        data_path=str(txns_path),
        output_dir=str(OUTPUT_DIR),
        model_path=str(MODEL_PATH),
        feature_columns=OPERATIONAL_FEATURES,
        use_existing_model=True,
    )

    print("\nPhase 3 Regeneration Complete.")
    print(f"Tier Summary: {results['tier_counts']}")
    print(f"Incidents: {results['incident_count']}")
    print(f"Outputs saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
