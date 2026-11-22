"""
PRISM Authentication & User Management Service
Manages users, Argon2id credentials, server-side sessions, and lockout policies
in an isolated SQLite database (data/auth.db).
"""

from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from backend.app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    log_security_event,
    validate_password_policy,
    verify_dummy_hash,
    verify_password,
)


class AuthService:
    """Provides authentication, role management, and session lifecycle management."""

    def __init__(self, db_path: Optional[str] = None, clock: Optional[Callable[[], datetime]] = None):
        self.db_path = db_path if db_path is not None else os.getenv("PRISM_AUTH_DB_PATH", "data/auth.db")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock if clock is not None else lambda: datetime.now(timezone.utc)
        self._last_prune_time: float = 0.0
        self._init_db()
        try:
            self.prune_old_login_attempts(30)
        except Exception:
            pass

    def prune_old_login_attempts(self, days: int = 30) -> int:
        """Prunes login_attempts records older than specified days (default 30)."""
        cutoff = (self._now() - timedelta(days=days)).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM login_attempts WHERE timestamp < ?", (cutoff,))
            pruned_count = cursor.rowcount
            conn.commit()
        return pruned_count

    def prune_if_needed(self) -> None:
        """Performs hourly cleanup of expired login attempts."""
        now_ts = time.time()
        if now_ts - self._last_prune_time >= 3600:
            self._last_prune_time = now_ts
            try:
                self.prune_old_login_attempts(30)
            except Exception:
                pass

    def _now(self) -> datetime:
        return self._clock()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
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
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE COLLATE NOCASE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('viewer', 'analyst', 'admin')),
                    is_active INTEGER NOT NULL DEFAULT 1,
                    must_change_password INTEGER NOT NULL DEFAULT 0,
                    failed_logins INTEGER NOT NULL DEFAULT 0,
                    locked_until TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_token_hash TEXT UNIQUE NOT NULL,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    csrf_token TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_active_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS login_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ip_address TEXT NOT NULL,
                    username TEXT COLLATE NOCASE NOT NULL,
                    timestamp TEXT NOT NULL,
                    success INTEGER NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_token_hash ON sessions(session_token_hash)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_attempts_ip_time ON login_attempts(ip_address, timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_attempts_user_time ON login_attempts(username, timestamp)")
            conn.commit()

    def create_user(
        self,
        username: str,
        password: str,
        role: str,
        must_change_password: bool = False,
    ) -> Dict[str, Any]:
        """Creates a new user record following password policy."""
        username_clean = username.strip()
        if not username_clean:
            raise ValueError("Username cannot be empty.")
        if role not in ("viewer", "analyst", "admin"):
            raise ValueError(f"Invalid role '{role}'. Must be viewer, analyst, or admin.")

        is_valid, err = validate_password_policy(password, username_clean)
        if not is_valid:
            raise ValueError(err)

        pwd_hash = hash_password(password)
        now_iso = self._now().isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    """
                    INSERT INTO users (username, password_hash, role, is_active, must_change_password, failed_logins, created_at)
                    VALUES (?, ?, ?, 1, ?, 0, ?)
                    """,
                    (username_clean, pwd_hash, role, 1 if must_change_password else 0, now_iso),
                )
                user_id = cursor.lastrowid
                conn.commit()
            except sqlite3.IntegrityError:
                raise ValueError(f"Username '{username_clean}' already exists.")

        log_security_event("user_created", {"user_id": user_id, "username": username_clean, "role": role})
        return {
            "id": user_id,
            "username": username_clean,
            "role": role,
            "is_active": True,
            "must_change_password": bool(must_change_password),
            "created_at": now_iso,
        }

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Retrieves user profile dictionary by username."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, username, role, is_active, must_change_password, failed_logins, locked_until, created_at FROM users WHERE username = ?",
                (username.strip(),),
            )
            r = cur.fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "username": r["username"],
                "role": r["role"],
                "is_active": bool(r["is_active"]),
                "must_change_password": bool(r["must_change_password"]),
                "failed_logins": r["failed_logins"],
                "locked_until": r["locked_until"],
                "created_at": r["created_at"],
            }

    def authenticate(
        self,
        username: str,
        password: str,
        ip_address: str = "127.0.0.1",
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], Optional[int]]:
        """
        Authenticates username and password against lockout policies.
        Returns (user_dict, error_message, http_status_code).
        Returns equalized timing and identical message for unknown/invalid credentials.
        """
        self.prune_if_needed()
        username_clean = username.strip()
        now = self._now()
        fifteen_mins_ago = (now - timedelta(minutes=15)).isoformat()
        now_iso = now.isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Check IP-level lockout (5 failures within 15 min)
            cursor.execute(
                """
                SELECT COUNT(*) FROM login_attempts
                WHERE ip_address = ? AND success = 0 AND timestamp >= ?
                """,
                (ip_address, fifteen_mins_ago),
            )
            ip_fails = cursor.fetchone()[0]
            if ip_fails >= 5:
                log_security_event("lockout_triggered_ip", {"ip_address": ip_address, "username": username_clean})
                return None, "Too many failed login attempts. IP locked for 15 minutes.", 429

            # Query user
            cursor.execute(
                """
                SELECT id, username, password_hash, role, is_active, must_change_password, failed_logins, locked_until, created_at
                FROM users WHERE username = ?
                """,
                (username_clean,),
            )
            user_row = cursor.fetchone()

            if not user_row:
                verify_dummy_hash(password)
                cursor.execute(
                    "INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES (?, ?, ?, 0)",
                    (ip_address, username_clean, now_iso),
                )
                conn.commit()
                log_security_event("login_failed_unknown_user", {"ip_address": ip_address, "username": username_clean})
                return None, "Invalid username or password.", 401

            user_dict = dict(user_row)

            # Check user account lockout
            locked_until = user_dict.get("locked_until")
            if locked_until:
                try:
                    lock_time = datetime.fromisoformat(locked_until)
                    if lock_time > now:
                        log_security_event("login_attempt_locked_account", {"username": username_clean, "locked_until": locked_until})
                        return None, "Account is temporarily locked due to failed login attempts. Try again later.", 429
                except Exception:
                    pass

            if not user_dict.get("is_active"):
                verify_dummy_hash(password)
                log_security_event("login_failed_inactive_account", {"username": username_clean})
                return None, "Account is disabled. Contact system administrator.", 403

            # Verify password
            is_valid, needs_rehash = verify_password(password, user_dict["password_hash"])
            if not is_valid:
                new_fails = user_dict["failed_logins"] + 1
                new_lock = None
                if new_fails >= 5:
                    new_lock = (now + timedelta(minutes=15)).isoformat()
                    log_security_event("lockout_triggered_user", {"username": username_clean, "locked_until": new_lock})

                cursor.execute(
                    "UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                    (new_fails, new_lock, user_dict["id"]),
                )
                cursor.execute(
                    "INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES (?, ?, ?, 0)",
                    (ip_address, username_clean, now_iso),
                )
                conn.commit()
                log_security_event("login_failed_bad_password", {"username": username_clean, "ip_address": ip_address, "failed_count": new_fails})
                if new_fails >= 5:
                    return None, "Too many failed attempts. Account locked for 15 minutes.", 429
                return None, "Invalid username or password.", 401

            # Successful login: reset failed counters and rehash if needed
            new_hash = hash_password(password) if needs_rehash else user_dict["password_hash"]
            cursor.execute(
                "UPDATE users SET failed_logins = 0, locked_until = NULL, password_hash = ? WHERE id = ?",
                (new_hash, user_dict["id"]),
            )
            cursor.execute(
                "INSERT INTO login_attempts (ip_address, username, timestamp, success) VALUES (?, ?, ?, 1)",
                (ip_address, username_clean, now_iso),
            )
            conn.commit()

        log_security_event("login_success", {"username": username_clean, "user_id": user_dict["id"], "role": user_dict["role"]})
        return {
            "id": user_dict["id"],
            "username": user_dict["username"],
            "role": user_dict["role"],
            "is_active": bool(user_dict["is_active"]),
            "must_change_password": bool(user_dict["must_change_password"]),
            "created_at": user_dict["created_at"],
        }, None, 200

    def create_session(self, user_id: int) -> Tuple[str, str]:
        """
        Creates a new server-side session.
        Returns (raw_session_token, csrf_token).
        Idle timeout: 30 minutes, absolute timeout: 8 hours.
        """
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        csrf_token = generate_csrf_token()

        now = self._now()
        created_at_iso = now.isoformat()
        last_active_iso = now.isoformat()
        expires_at_iso = (now + timedelta(hours=8)).isoformat()

        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_token_hash, user_id, csrf_token, created_at, last_active_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (token_hash, user_id, csrf_token, created_at_iso, last_active_iso, expires_at_iso),
            )
            conn.commit()

        return raw_token, csrf_token

    def validate_session(self, raw_token: str) -> Optional[Tuple[Dict[str, Any], str]]:
        """
        Validates session against idle timeout (30 min) and absolute timeout (8 hours).
        Updates last_active_at on success.
        Returns (user_dict, csrf_token) or None.
        """
        if not raw_token:
            return None

        token_hash = hash_session_token(raw_token)
        now = self._now()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.id as session_id, s.user_id, s.csrf_token, s.created_at, s.last_active_at, s.expires_at,
                       u.id, u.username, u.role, u.is_active, u.must_change_password, u.created_at as user_created_at
                FROM sessions s
                JOIN users u ON s.user_id = u.id
                WHERE s.session_token_hash = ?
                """,
                (token_hash,),
            )
            row = cursor.fetchone()
            if not row:
                return None

            row_dict = dict(row)
            if not row_dict["is_active"]:
                return None

            # Check absolute timeout (8 hours)
            try:
                abs_expiry = datetime.fromisoformat(row_dict["expires_at"])
                if now > abs_expiry:
                    cursor.execute("DELETE FROM sessions WHERE id = ?", (row_dict["session_id"],))
                    conn.commit()
                    return None
            except Exception:
                return None

            # Check idle timeout (30 minutes)
            try:
                last_active = datetime.fromisoformat(row_dict["last_active_at"])
                if now > (last_active + timedelta(minutes=30)):
                    cursor.execute("DELETE FROM sessions WHERE id = ?", (row_dict["session_id"],))
                    conn.commit()
                    return None
            except Exception:
                return None

            # Update last_active_at
            cursor.execute(
                "UPDATE sessions SET last_active_at = ? WHERE id = ?",
                (now.isoformat(), row_dict["session_id"]),
            )
            conn.commit()

        user = {
            "id": row_dict["id"],
            "username": row_dict["username"],
            "role": row_dict["role"],
            "is_active": bool(row_dict["is_active"]),
            "must_change_password": bool(row_dict["must_change_password"]),
            "created_at": row_dict["user_created_at"],
        }
        return user, row_dict["csrf_token"]

    def terminate_session(self, raw_token: str) -> None:
        """Invalidates a single session on logout."""
        token_hash = hash_session_token(raw_token)
        with self._get_connection() as conn:
            conn.execute("DELETE FROM sessions WHERE session_token_hash = ?", (token_hash,))
            conn.commit()
        log_security_event("session_terminated", {})

    def terminate_all_user_sessions(self, user_id: int, except_token: Optional[str] = None) -> None:
        """Invalidates all sessions for a user (e.g. on password change)."""
        with self._get_connection() as conn:
            if except_token:
                keep_hash = hash_session_token(except_token)
                conn.execute("DELETE FROM sessions WHERE user_id = ? AND session_token_hash != ?", (user_id, keep_hash))
            else:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.commit()

    def change_password(self, user_id: int, current_password: str, new_password: str) -> Tuple[bool, Optional[str]]:
        """Changes user password, validates policy, and invalidates other sessions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, username, password_hash FROM users WHERE id = ?", (user_id,))
            user_row = cursor.fetchone()
            if not user_row:
                return False, "User not found."

            user_dict = dict(user_row)
            is_valid, _ = verify_password(current_password, user_dict["password_hash"])
            if not is_valid:
                return False, "Current password is incorrect."

            is_valid_new, err = validate_password_policy(new_password, user_dict["username"])
            if not is_valid_new:
                return False, err

            new_hash = hash_password(new_password)
            cursor.execute(
                "UPDATE users SET password_hash = ?, must_change_password = 0 WHERE id = ?",
                (new_hash, user_id),
            )
            # Invalidate all other sessions
            cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.commit()

        log_security_event("password_changed", {"user_id": user_id, "username": user_dict["username"]})
        return True, None

    def list_users(self) -> List[Dict[str, Any]]:
        """Returns all registered users (excluding sensitive password hashes)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, username, role, is_active, must_change_password, failed_logins, locked_until, created_at
                FROM users ORDER BY id ASC
                """
            )
            rows = cursor.fetchall()
        return [
            {
                "id": r["id"],
                "username": r["username"],
                "role": r["role"],
                "is_active": bool(r["is_active"]),
                "must_change_password": bool(r["must_change_password"]),
                "failed_logins": r["failed_logins"],
                "locked_until": r["locked_until"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def update_user(
        self,
        user_id: int,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        reset_password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Updates user role, active status, or resets password.
        Guarantees that the last active admin cannot be disabled or demoted.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, username, role, is_active FROM users WHERE id = ?", (user_id,))
            target = cursor.fetchone()
            if not target:
                raise ValueError("User not found.")

            target_dict = dict(target)

            # Prevent demoting or disabling the last active admin
            if target_dict["role"] == "admin" and target_dict["is_active"] == 1:
                demoting = role is not None and role != "admin"
                disabling = is_active is not None and is_active is False
                if demoting or disabling:
                    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1")
                    active_admins = cursor.fetchone()[0]
                    if active_admins <= 1:
                        raise ValueError("Cannot disable or demote the last active administrator.")

            updates = []
            params = []
            if role is not None:
                if role not in ("viewer", "analyst", "admin"):
                    raise ValueError(f"Invalid role '{role}'.")
                updates.append("role = ?")
                params.append(role)
            if is_active is not None:
                updates.append("is_active = ?")
                params.append(1 if is_active else 0)
                if not is_active:
                    # Invalidate active sessions
                    cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            if reset_password is not None:
                is_valid, err = validate_password_policy(reset_password, target_dict["username"])
                if not is_valid:
                    raise ValueError(err)
                new_hash = hash_password(reset_password)
                updates.append("password_hash = ?")
                params.append(new_hash)
                updates.append("must_change_password = 1")
                # Invalidate active sessions
                cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

            if updates:
                params.append(user_id)
                cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", tuple(params))
                conn.commit()

        log_security_event("user_updated", {"target_user_id": user_id, "role": role, "is_active": is_active})
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, username, role, is_active, must_change_password, created_at FROM users WHERE id = ?", (user_id,))
            updated = dict(cursor.fetchone())
        return {
            "id": updated["id"],
            "username": updated["username"],
            "role": updated["role"],
            "is_active": bool(updated["is_active"]),
            "must_change_password": bool(updated["must_change_password"]),
            "created_at": updated["created_at"],
        }
