#!/usr/bin/env sh
set -eu

# 1. Download and extract runtime data bundle if missing and URL is provided
if [ ! -f "data/processed/pipeline_outputs_v2/prism_alerts.json" ] && [ -n "${PRISM_RUNTIME_DATA_URL:-}" ]; then
  echo "[PRISM] Downloading runtime data bundle from PRISM_RUNTIME_DATA_URL..."
  mkdir -p /app/data
  curl -fsSL "$PRISM_RUNTIME_DATA_URL" -o /tmp/prism-runtime-data.tar.gz
  tar -xzf /tmp/prism-runtime-data.tar.gz -C /app
  rm -f /tmp/prism-runtime-data.tar.gz
  echo "[PRISM] Runtime data extracted."
fi

# 2. Bootstrap initial admin user if auth.db has no users and credentials are provided
if [ -n "${PRISM_BOOTSTRAP_ADMIN_USER:-}" ] && [ -n "${PRISM_BOOTSTRAP_ADMIN_PASSWORD:-}" ]; then
  python - <<'PY'
import os
import sqlite3
from backend.app.services.auth_service import AuthService

auth = AuthService()
with auth._get_connection() as conn:
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

if count == 0:
    username = os.environ["PRISM_BOOTSTRAP_ADMIN_USER"].strip()
    password = os.environ["PRISM_BOOTSTRAP_ADMIN_PASSWORD"]
    user = auth.create_user(username=username, password=password, role="admin", must_change_password=False)
    print(f"[PRISM] Bootstrapped initial admin user: {user['username']}")
else:
    print(f"[PRISM] Auth DB already has {count} user(s); skipping bootstrap.")
PY
fi

# 3. Start Uvicorn with single worker (fits standard container memory) and dynamic PORT
PORT_TO_USE="${PORT:-8000}"
echo "[PRISM] Starting Uvicorn on 0.0.0.0:${PORT_TO_USE}..."
exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT_TO_USE}" --workers 1
