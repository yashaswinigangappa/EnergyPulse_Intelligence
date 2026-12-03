"""CLI utility to provision an admin or analyst user from env vars or interactive prompt."""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.config.settings import load_settings  # noqa: E402
from backend.models.db import DatabaseClient  # noqa: E402
from backend.services.validation import validate_email  # noqa: E402


def main() -> int:
    settings = load_settings()
    name = os.environ.get("PROVISION_USER_NAME") or input("Full name: ").strip()
    raw_email = os.environ.get("PROVISION_USER_EMAIL") or input("Email: ").strip()
    role = (os.environ.get("PROVISION_USER_ROLE") or input("Role (admin/analyst) [admin]: ").strip() or "admin").lower()
    password = os.environ.get("PROVISION_USER_PASSWORD") or getpass.getpass("Password (min 8 chars): ")

    email = validate_email(raw_email)
    if not email or len(name) < 2 or role not in {"admin", "analyst"} or len(password) < 8:
        print("Error: invalid name, email, role, or password (< 8 chars).", file=sys.stderr)
        return 1

    db = DatabaseClient(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
    )
    pw_hash = generate_password_hash(password, method="scrypt")
    existing = db.query_one("SELECT user_id FROM users WHERE email = %s", (email,))
    if existing:
        db.execute(
            "UPDATE users SET name = %s, password_hash = %s, role = %s WHERE user_id = %s",
            (name, pw_hash, role, existing["user_id"]),
        )
        print(f"Updated existing {role} user: {email} (user_id={existing['user_id']})")
    else:
        uid = db.execute_insert(
            "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, %s)",
            (name, email, pw_hash, role),
        )
        print(f"Created {role} user: {email} (user_id={uid})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
