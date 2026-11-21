"""
PRISM Audit Log Cryptographic Integrity Verification Tool
Verifies HMAC-SHA256 hash chaining of data/decisions.db.
Detects tampering, unauthorized edits, reorderings, or mid-chain deletions.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.services.decision_service import DecisionService


def main() -> int:
    db_path = sys.argv[1] if len(sys.argv) > 1 else os.getenv("PRISM_DB_PATH", "data/decisions.db")
    print("=" * 70)
    print("PRISM AUDIT LOG CRYPTOGRAPHIC INTEGRITY VERIFIER")
    print(f"Target Database: {db_path}")
    print("=" * 70)

    if not Path(db_path).exists():
        print(f"Database file '{db_path}' does not exist. (Clean empty state)")
        return 0

    service = DecisionService(db_path=db_path)
    is_valid, err_msg, count = service.verify_chain()
    head_hash = service.get_head_hash()

    print(f"Records Evaluated: {count}")
    print(f"Current Head Hash: {head_hash}")

    if is_valid:
        print("\n[PASS] AUDIT TRAIL VERIFICATION SUCCESSFUL: 100% CRYPTOGRAPHIC PARITY")
        print("All records match HMAC-SHA256 signatures and strict sequential hash chaining.")
        return 0
    else:
        print(f"\n[FAIL] TAMPERING DETECTED: {err_msg}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
