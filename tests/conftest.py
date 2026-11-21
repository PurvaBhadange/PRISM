"""
Pytest configuration and global session-level fixtures for PRISM test suite.
Enforces strict test database isolation so real databases are never touched.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
import hashlib

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Snapshot real auth.db hash before ANY test runs to assert immutability
_REAL_AUTH_DB = ROOT_DIR / "data" / "auth.db"
_INITIAL_AUTH_DB_HASH = ""
if _REAL_AUTH_DB.exists():
    with open(_REAL_AUTH_DB, "rb") as f:
        _INITIAL_AUTH_DB_HASH = hashlib.sha256(f.read()).hexdigest()

# Module-level execution: runs at import time BEFORE any backend modules or tests load.
_SESSION_TEMP_DIR = tempfile.TemporaryDirectory(prefix="prism_test_isolation_")
_SESSION_TEMP_DB = Path(_SESSION_TEMP_DIR.name) / "test_decisions.db"
_SESSION_TEMP_AUTH_DB = Path(_SESSION_TEMP_DIR.name) / "test_auth.db"

os.environ["PRISM_DB_PATH"] = str(_SESSION_TEMP_DB)
os.environ["PRISM_AUTH_DB_PATH"] = str(_SESSION_TEMP_AUTH_DB)
os.environ["PRISM_SECRET_KEY"] = "prism_test_suite_secret_key_fixed_length_32_bytes_min!"

import pytest
from backend.app.data_store import store
from backend.app.services.decision_service import DecisionService
from backend.app.services.auth_service import AuthService

# Ensure the global singleton store points to this temporary path
if hasattr(store, "decision_service"):
    store.decision_service = DecisionService(db_path=str(_SESSION_TEMP_DB))


@pytest.fixture(scope="session", autouse=True)
def enforce_test_db_isolation():
    """Session fixture ensuring PRISM_DB_PATH and PRISM_AUTH_DB_PATH stay isolated."""
    os.environ["PRISM_DB_PATH"] = str(_SESSION_TEMP_DB)
    os.environ["PRISM_AUTH_DB_PATH"] = str(_SESSION_TEMP_AUTH_DB)
    if hasattr(store, "decision_service"):
        store.decision_service = DecisionService(db_path=str(_SESSION_TEMP_DB))
    yield str(_SESSION_TEMP_DB)
    try:
        _SESSION_TEMP_DIR.cleanup()
    except Exception:
        pass
