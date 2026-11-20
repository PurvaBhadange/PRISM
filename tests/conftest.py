"""
Pytest configuration and global session-level fixtures for PRISM test suite.
Enforces strict test database isolation so the real data/decisions.db is never touched.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Module-level execution: runs at import time BEFORE any backend modules or tests load.
_SESSION_TEMP_DIR = tempfile.TemporaryDirectory(prefix="prism_test_isolation_")
_SESSION_TEMP_DB = Path(_SESSION_TEMP_DIR.name) / "test_decisions.db"
os.environ["PRISM_DB_PATH"] = str(_SESSION_TEMP_DB)

import pytest
from backend.app.data_store import store
from backend.app.services.decision_service import DecisionService

# Ensure the global singleton store points to this temporary path
if hasattr(store, "decision_service"):
    store.decision_service = DecisionService(db_path=str(_SESSION_TEMP_DB))


@pytest.fixture(scope="session", autouse=True)
def enforce_test_db_isolation():
    """Session fixture ensuring PRISM_DB_PATH stays isolated throughout test runs."""
    os.environ["PRISM_DB_PATH"] = str(_SESSION_TEMP_DB)
    if hasattr(store, "decision_service"):
        store.decision_service = DecisionService(db_path=str(_SESSION_TEMP_DB))
    yield str(_SESSION_TEMP_DB)
    try:
        _SESSION_TEMP_DIR.cleanup()
    except Exception:
        pass
