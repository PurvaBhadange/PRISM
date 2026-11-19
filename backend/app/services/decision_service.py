"""
PRISM Analyst Decision Service
Provides a persistent SQLite audit trail for analyst decisions on clustered Incidents.
Strictly non-destructive and auditable.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


class DecisionService:
    """Manages analyst review decisions with an SQLite audit trail."""

    def __init__(self, db_path: Optional[str] = None):
        import os
        self.db_path = db_path if db_path is not None else os.getenv("PRISM_DB_PATH", "data/decisions.db")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    alert_id TEXT,
                    action TEXT NOT NULL CHECK(action IN ('escalate', 'dismiss', 'needs-info')),
                    note TEXT NOT NULL,
                    analyst_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            # Add alert_id column if table already existed without it
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(decisions)")
            columns = [row["name"] for row in cursor.fetchall()]
            if "alert_id" not in columns:
                cursor.execute("ALTER TABLE decisions ADD COLUMN alert_id TEXT")

            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_incident_id ON decisions(incident_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_alert_id ON decisions(alert_id)"
            )
            conn.commit()

    def record_decision(
        self,
        incident_id: str,
        action: str,
        note: str,
        analyst_id: str = "analyst_1",
        alert_id: Optional[str] = None,
    ) -> Dict:
        """Records an analyst action with a UTC timestamp."""
        action_clean = action.strip().lower()
        if action_clean not in {"escalate", "dismiss", "needs-info"}:
            raise ValueError(f"Invalid decision action '{action}'. Must be 'escalate', 'dismiss', or 'needs-info'.")

        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO decisions (incident_id, alert_id, action, note, analyst_id, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (incident_id, alert_id, action_clean, note.strip(), analyst_id.strip(), now_iso),
            )
            decision_id = cursor.lastrowid
            conn.commit()

        return {
            "id": decision_id,
            "incident_id": incident_id,
            "alert_id": alert_id,
            "action": action_clean,
            "note": note.strip(),
            "analyst_id": analyst_id.strip(),
            "timestamp": now_iso,
        }

    def get_decisions_for_incident(self, incident_id: str) -> List[Dict]:
        """Retrieves all historical audit records for an incident in chronological order."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, incident_id, alert_id, action, note, analyst_id, timestamp
                FROM decisions
                WHERE incident_id = ?
                ORDER BY id ASC
                """,
                (incident_id,),
            )
            rows = cursor.fetchall()

        return [dict(r) for r in rows]

    def get_decisions_for_alert(self, alert_id: str) -> List[Dict]:
        """Retrieves all historical audit records for an alert in chronological order."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, incident_id, alert_id, action, note, analyst_id, timestamp
                FROM decisions
                WHERE alert_id = ?
                ORDER BY id ASC
                """,
                (alert_id,),
            )
            rows = cursor.fetchall()

        return [dict(r) for r in rows]

    def get_all_decisions(self, alert_id: Optional[str] = None, incident_id: Optional[str] = None) -> List[Dict]:
        """Retrieves audit log decisions with optional filtering."""
        query = "SELECT id, incident_id, alert_id, action, note, analyst_id, timestamp FROM decisions WHERE 1=1"
        params = []
        if alert_id:
            query += " AND alert_id = ?"
            params.append(alert_id)
        if incident_id:
            query += " AND incident_id = ?"
            params.append(incident_id)
        query += " ORDER BY id DESC"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()

        return [dict(r) for r in rows]
