"""
PRISM User Creation CLI Tool
Creates a new user in the PRISM authentication database (data/auth.db).
Supports interactive password input with getpass or --random for automated setups.
"""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.services.auth_service import AuthService


def generate_secure_password(length: int = 20) -> str:
    """Generates an unambiguous high-entropy random password satisfying policy."""
    chars = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    while True:
        pwd = "".join(secrets.choice(chars) for _ in range(length))
        if (any(c.islower() for c in pwd) and
            any(c.isupper() for c in pwd) and
            any(c.isdigit() for c in pwd) and
            any(c in "!@#$%^&*()-_=+" for c in pwd)):
            return pwd


def main() -> int:
    parser = argparse.ArgumentParser(description="PRISM User Creation Utility")
    parser.add_argument("username", help="Unique username")
    parser.add_argument("--role", choices=["viewer", "analyst", "admin"], default="analyst", help="User role")
    parser.add_argument("--random", action="store_true", help="Generate a random password and print it once")
    parser.add_argument("--password", help="Direct password argument (primarily for testing/automation)")
    parser.add_argument("--must-change-password", action="store_true", help="Force password change on initial login")
    parser.add_argument("--upsert", action="store_true", help="Update existing user if username already exists")
    parser.add_argument("--db-path", help="Path to auth.db (defaults to PRISM_AUTH_DB_PATH or data/auth.db)")

    args = parser.parse_args()
    auth_service = AuthService(db_path=args.db_path)

    if args.random:
        password = generate_secure_password(24)
    elif args.password:
        password = args.password
    else:
        password = getpass.getpass(f"Enter password for '{args.username}': ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    try:
        try:
            user = auth_service.create_user(
                username=args.username,
                password=password,
                role=args.role,
                must_change_password=args.must_change_password,
            )
        except ValueError as ve:
            if args.upsert and "already exists" in str(ve).lower():
                # Find existing user and update credentials
                with auth_service._get_connection() as conn:
                    c = conn.cursor()
                    c.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (args.username,))
                    row = c.fetchone()
                    if not row:
                        raise
                    existing_id = row["id"]
                    c.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (existing_id,))
                    conn.commit()
                user = auth_service.update_user(
                    user_id=existing_id,
                    role=args.role,
                    is_active=True,
                    reset_password=password,
                )
                if not args.must_change_password:
                    with auth_service._get_connection() as conn:
                        c = conn.cursor()
                        c.execute("UPDATE users SET must_change_password = 0 WHERE id = ?", (existing_id,))
                        conn.commit()
                    user["must_change_password"] = False
            else:
                raise

        print("=" * 60)
        print("PRISM USER PROVISIONED SUCCESSFULLY")
        print("=" * 60)
        print(f"User ID:               {user['id']}")
        print(f"Username:              {user['username']}")
        print(f"Role:                  {user['role']}")
        print(f"Must Change Password:  {user['must_change_password']}")
        if args.random or args.password:
            print(f"Password:              {password}")
            print("NOTE: Store this password securely; it will not be displayed again.")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"Failed to provision user: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
