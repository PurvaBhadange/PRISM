"""
PRISM Preserved Baseline Artifact Hash Verification
Verifies bitwise SHA-256 integrity of all 7 frozen artifacts.
Zero modification, zero retraining, zero pipeline regeneration.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

EXPECTED_HASHES = {
    "data/models/prism_best_model.pkl": "d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148",
    "data/models/prism_best_model_metrics.json": "acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0",
    "data/models/graphsage_best_model.pt": "43034cf77c53c092897edaece2ae54c55ecbc5383f78268340b0bfac72300df5",
    "data/models/graphsage_metrics.json": "20f34c760138d6937602f2771610b6060110fa795e41260aac920e229d21c6f2",
    "data/models/graphsage_v2_best_model.pt": "f3ae2e1a6b1bf81874ef800785944922420752093381f7e5c2d63b8cce27029f",
    "data/models/graphsage_v2_metrics.json": "8d5458b15fbedc462386ff7070b4695c087727c63ca5dc4c4527814b9d80f560",
    "data/models/graphsage_v2_scaler.json": "8402edb2ce6ee05c9b30da5708d0ded1ce05b1c0bfe89381a67fbaa2c54cc9ea",
}


def verify_all_artifacts(root_dir: Path | None = None) -> int:
    if root_dir is None:
        root_dir = Path(__file__).resolve().parent.parent

    print("=" * 70)
    print("PRISM BASELINE ARTIFACT SHA-256 INTEGRITY VERIFICATION")
    print(f"Root Directory: {root_dir}")
    print("=" * 70)

    all_matched = True
    for rel_path, exp_hash in EXPECTED_HASHES.items():
        full_path = root_dir / rel_path
        if not full_path.exists():
            print(f"  [FAIL] MISSING: {rel_path}")
            all_matched = False
            continue

        actual_hash = hashlib.sha256(full_path.read_bytes()).hexdigest()
        if actual_hash == exp_hash:
            print(f"  [PASS] MATCH: {rel_path}")
            print(f"         SHA-256: {actual_hash}")
        else:
            print(f"  [FAIL] MISMATCH: {rel_path}")
            print(f"         Expected: {exp_hash}")
            print(f"         Actual:   {actual_hash}")
            all_matched = False

    print("=" * 70)
    if not all_matched:
        print("VERIFICATION FAILED: ONE OR MORE ARTIFACTS HAVE CHANGED!")
        return 1

    print("ALL 7 BASELINE ARTIFACTS BITWISE VERIFIED PERFECTLY (ZERO MUTATIONS)")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    sys.exit(verify_all_artifacts(target))
