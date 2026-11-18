"""
Regenerate Phase 3 Surveillance Outputs into data/processed/pipeline_outputs_v2/
using the newly designated OPERATIONAL model: prism_xgb_notype_seed0.pkl (24 features).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Add PRISM root
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

from ml.pipelines.runner import run_prism_pipeline

def main():
    data_path = "data/processed/ibm_aml/transactions.parquet"
    output_dir = "data/processed/pipeline_outputs_v2"
    model_bundle = "data/models/prism_xgb_notype_seed0.pkl"

    print("=" * 80)
    print("REGENERATING PHASE 3 SURVEILLANCE ARTIFACTS (V2)")
    print(f"Data: {data_path}")
    print(f"Model: {model_bundle}")
    print(f"Output Directory: {output_dir}")
    print("=" * 80)

    result = run_prism_pipeline(
        data_path=data_path,
        output_dir=output_dir,
        model_output_dir="data/models",
        use_existing_model=True,
        model_bundle_path=model_bundle,
    )

    print("\nPhase 3 Regeneration Complete!")
    print("Summary:")
    print("Tier counts:", result["tier_counts"])
    print("Incident count:", result["incident_count"])

if __name__ == "__main__":
    main()
