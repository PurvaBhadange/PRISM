"""
PRISM Analyst Decision Service
Provides a persistent, tamper-evident SQLite audit trail for analyst decisions
with HMAC-SHA256 cryptographic chaining.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.security import (
    compute_audit_row_hash,
    compute_assistant_audit_row_hash,
    get_prism_secret_key,
    log_security_event,
)

GENESIS_HASH = "0" * 64


class DecisionService:
    """Manages analyst review decisions with an HMAC-SHA256 tamper-evident audit trail."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path if db_path is not None else os.getenv("PRISM_DB_PATH", "data/decisions.db")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            try:
                conn.execute("PRAGMA journal_mode = WAL")
            except Exception:
                pass
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    alert_id TEXT,
                    action TEXT NOT NULL CHECK(action IN ('escalate', 'dismiss', 'needs-info')),
                    note TEXT NOT NULL,
                    user_id INTEGER NOT NULL DEFAULT 1,
                    user_role TEXT NOT NULL DEFAULT 'analyst',
                    analyst_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    prev_hash TEXT NOT NULL DEFAULT '0000000000000000000000000000000000000000000000000000000000000000',
                    row_hash TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Add new columns if table existed from an earlier schema version
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(decisions)")
            columns = [row["name"] for row in cursor.fetchall()]

            for col, col_def in [
                ("alert_id", "TEXT"),
                ("user_id", "INTEGER NOT NULL DEFAULT 1"),
                ("user_role", "TEXT NOT NULL DEFAULT 'analyst'"),
                ("prev_hash", "TEXT NOT NULL DEFAULT '0000000000000000000000000000000000000000000000000000000000000000'"),
                ("row_hash", "TEXT NOT NULL DEFAULT ''"),
            ]:
                if col not in columns:
                    cursor.execute(f"ALTER TABLE decisions ADD COLUMN {col} {col_def}")

            conn.execute("CREATE INDEX IF NOT EXISTS idx_incident_id ON decisions(incident_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_alert_id ON decisions(alert_id)")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assistant_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    target_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    user_role TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    draft_sha256 TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL,
                    prev_hash TEXT NOT NULL DEFAULT '0000000000000000000000000000000000000000000000000000000000000000',
                    row_hash TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_assistant_target ON assistant_audit(target_id)")
            conn.commit()

    def get_head_hash(self) -> str:
        """Returns the row_hash of the latest decision in the audit chain or GENESIS_HASH if empty."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT row_hash FROM decisions ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row and row["row_hash"]:
                return row["row_hash"]
        return GENESIS_HASH

    def get_assistant_head_hash(self) -> str:
        """Returns the row_hash of the latest assistant audit record or GENESIS_HASH if empty."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT row_hash FROM assistant_audit ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row and row["row_hash"]:
                return row["row_hash"]
        return GENESIS_HASH

    def record_decision(
        self,
        incident_id: str,
        action: str,
        note: str,
        user_id: int = 1,
        user_role: str = "analyst",
        username: str = "analyst_1",
        alert_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Records an analyst action with cryptographic HMAC-SHA256 tamper-evident chaining.
        """
        action_clean = action.strip().lower()
        if action_clean not in {"escalate", "dismiss", "needs-info"}:
            raise ValueError(f"Invalid decision action '{action}'. Must be 'escalate', 'dismiss', or 'needs-info'.")

        # Strip control characters from note and enforce 2000 character limit
        note_clean = "".join(ch for ch in note if ch == "\n" or ch == "\t" or (32 <= ord(ch) <= 126) or ord(ch) > 127).strip()
        if len(note_clean) > 2000:
            note_clean = note_clean[:2000]

        now_iso = datetime.now(timezone.utc).isoformat()
        secret_key = get_prism_secret_key()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")

            # Retrieve previous row's hash
            cursor.execute("SELECT id, row_hash FROM decisions ORDER BY id DESC LIMIT 1")
            last_row = cursor.fetchone()
            prev_hash = last_row["row_hash"] if last_row and last_row["row_hash"] else GENESIS_HASH

            # Insert tentative row to obtain autoincrement ID
            cursor.execute(
                """
                INSERT INTO decisions (incident_id, alert_id, action, note, user_id, user_role, analyst_id, timestamp, prev_hash, row_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '')
                """,
                (incident_id, alert_id, action_clean, note_clean, user_id, user_role, username, now_iso, prev_hash),
            )
            decision_id = cursor.lastrowid

            # Compute HMAC-SHA256 signature
            row_dict = {
                "id": decision_id,
                "incident_id": incident_id,
                "alert_id": alert_id,
                "action": action_clean,
                "note": note_clean,
                "user_id": user_id,
                "user_role": user_role,
                "timestamp": now_iso,
            }
            row_hash = compute_audit_row_hash(secret_key, row_dict, prev_hash)

            # Update row with computed hash
            cursor.execute("UPDATE decisions SET row_hash = ? WHERE id = ?", (row_hash, decision_id))
            conn.commit()

        log_security_event(
            "decision_recorded",
            {
                "decision_id": decision_id,
                "incident_id": incident_id,
                "alert_id": alert_id,
                "action": action_clean,
                "user_id": user_id,
                "user_role": user_role,
            },
        )

        return {
            "id": decision_id,
            "incident_id": incident_id,
            "alert_id": alert_id,
            "action": action_clean,
            "note": note_clean,
            "user_id": user_id,
            "user_role": user_role,
            "analyst_id": username,
            "timestamp": now_iso,
            "prev_hash": prev_hash,
            "row_hash": row_hash,
        }

    def verify_chain(self) -> Tuple[bool, Optional[str], int]:
        """
        Validates cryptographic integrity of entire audit log.
        Detects tampering, unauthorized edits, reorderings, or mid-chain deletions.
        Returns (is_valid, error_message, count_verified).
        """
        secret_key = get_prism_secret_key()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, incident_id, alert_id, action, note, user_id, user_role, analyst_id, timestamp, prev_hash, row_hash
                FROM decisions
                ORDER BY id ASC
                """
            )
            rows = cursor.fetchall()

        if not rows:
            return True, None, 0

        expected_prev = GENESIS_HASH
        for idx, row in enumerate(rows):
            r = dict(row)
            # 1. Check prev_hash linkage
            if r["prev_hash"] != expected_prev:
                return (
                    False,
                    f"Audit chain broken at row ID {r['id']}: prev_hash '{r['prev_hash']}' does not match expected previous hash '{expected_prev}'. (Indicates reordering or mid-chain deletion)",
                    idx,
                )

            # 2. Recalculate HMAC-SHA256 signature
            calc_hash = compute_audit_row_hash(secret_key, r, r["prev_hash"])
            if calc_hash != r["row_hash"]:
                return (
                    False,
                    f"Audit record tampered at row ID {r['id']}: signature '{r['row_hash']}' does not match computed HMAC '{calc_hash}'. (Unauthorized record edit)",
                    idx,
                )

            expected_prev = r["row_hash"]

        return True, None, len(rows)

    def get_decisions_for_incident(self, incident_id: str) -> List[Dict[str, Any]]:
        """Retrieves all historical audit records for an incident in chronological order."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, incident_id, alert_id, action, note, user_id, user_role, analyst_id, timestamp, prev_hash, row_hash
                FROM decisions
                WHERE incident_id = ?
                ORDER BY id ASC
                """,
                (incident_id,),
            )
            rows = cursor.fetchall()
        return [dict(r) for r in rows]

    def get_decisions_for_alert(self, alert_id: str) -> List[Dict[str, Any]]:
        """Retrieves all historical audit records for an alert in chronological order."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, incident_id, alert_id, action, note, user_id, user_role, analyst_id, timestamp, prev_hash, row_hash
                FROM decisions
                WHERE alert_id = ?
                ORDER BY id ASC
                """,
                (alert_id,),
            )
            rows = cursor.fetchall()
        return [dict(r) for r in rows]

    def get_all_decisions(self, alert_id: Optional[str] = None, incident_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves audit log decisions with optional filtering."""
        query = "SELECT id, incident_id, alert_id, action, note, user_id, user_role, analyst_id, timestamp, prev_hash, row_hash FROM decisions WHERE 1=1"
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

    def get_assistant_head_hash(self) -> str:
        """Returns row_hash of the latest record in the assistant audit chain."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT row_hash FROM assistant_audit ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row and row["row_hash"]:
                return row["row_hash"]
        return GENESIS_HASH

    def record_assistant_event(
        self,
        event_type: str,
        target_type: str,
        target_id: str,
        user_id: int,
        user_role: str,
        mode: str,
        draft_sha256: str,
        notes: str = "",
    ) -> Dict[str, Any]:
        """
        Records an assistant generation or review event with HMAC-SHA256 hash chaining.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        secret_key = get_prism_secret_key()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            cursor.execute("SELECT row_hash FROM assistant_audit ORDER BY id DESC LIMIT 1")
            last_row = cursor.fetchone()
            prev_hash = last_row["row_hash"] if last_row and last_row["row_hash"] else GENESIS_HASH

            cursor.execute(
                """
                INSERT INTO assistant_audit (event_type, target_type, target_id, user_id, user_role, mode, draft_sha256, notes, timestamp, prev_hash, row_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '')
                """,
                (event_type, target_type, target_id, user_id, user_role, mode, draft_sha256, notes, now_iso, prev_hash),
            )
            event_id = cursor.lastrowid

            row_dict = {
                "id": event_id,
                "event_type": event_type,
                "target_type": target_type,
                "target_id": target_id,
                "user_id": user_id,
                "user_role": user_role,
                "mode": mode,
                "draft_sha256": draft_sha256,
                "notes": notes,
                "timestamp": now_iso,
            }
            row_hash = compute_assistant_audit_row_hash(secret_key, row_dict, prev_hash)
            cursor.execute("UPDATE assistant_audit SET row_hash = ? WHERE id = ?", (row_hash, event_id))
            conn.commit()

        log_security_event(
            "assistant_audit_event",
            {
                "event_id": event_id,
                "event_type": event_type,
                "target_type": target_type,
                "target_id": target_id,
                "user_id": user_id,
                "mode": mode,
            },
        )

        return {
            "id": event_id,
            "event_type": event_type,
            "target_type": target_type,
            "target_id": target_id,
            "user_id": user_id,
            "user_role": user_role,
            "mode": mode,
            "draft_sha256": draft_sha256,
            "notes": notes,
            "timestamp": now_iso,
            "prev_hash": prev_hash,
            "row_hash": row_hash,
        }

    def verify_assistant_chain(self) -> Tuple[bool, Optional[str], int]:
        """
        Validates cryptographic integrity of the assistant audit chain.
        Returns (is_valid, error_message, count_verified).
        """
        secret_key = get_prism_secret_key()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, event_type, target_type, target_id, user_id, user_role, mode, draft_sha256, notes, timestamp, prev_hash, row_hash
                FROM assistant_audit
                ORDER BY id ASC
                """
            )
            rows = cursor.fetchall()

        if not rows:
            return True, None, 0

        expected_prev_hash = GENESIS_HASH
        for idx, row in enumerate(rows):
            r_id = row["id"]
            if row["prev_hash"] != expected_prev_hash:
                return (
                    False,
                    f"Chain break at record #{r_id}: prev_hash '{row['prev_hash']}' does not match expected '{expected_prev_hash}'.",
                    idx,
                )

            row_dict = {
                "id": r_id,
                "event_type": row["event_type"],
                "target_type": row["target_type"],
                "target_id": row["target_id"],
                "user_id": row["user_id"],
                "user_role": row["user_role"],
                "mode": row["mode"],
                "draft_sha256": row["draft_sha256"],
                "notes": row["notes"],
                "timestamp": row["timestamp"],
            }
            recomputed = compute_assistant_audit_row_hash(secret_key, row_dict, expected_prev_hash)
            if row["row_hash"] != recomputed:
                return (
                    False,
                    f"Signature mismatch at record #{r_id}: stored row_hash '{row['row_hash']}' != computed '{recomputed}'.",
                    idx,
                )

            expected_prev_hash = row["row_hash"]

        return True, None, len(rows)

    def get_assistant_events(self, target_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves assistant audit records, optionally filtered by target_id."""
        query = "SELECT * FROM assistant_audit"
        params = []
        if target_id:
            query += " WHERE target_id = ?"
            params.append(target_id)
        query += " ORDER BY id DESC"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
        return [dict(r) for r in rows]
