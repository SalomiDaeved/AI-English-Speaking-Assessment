"""Run `python -m scripts.create_admin` after configuring .env and MongoDB."""
import os
from datetime import datetime, timezone
from pymongo.errors import DuplicateKeyError
from app.db.mongo import get_users_collection, ensure_indexes
from app.core.security import hash_password


def main():
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or "@" not in email or len(password) < 12 or password == "change-me-before-running-seed":
        raise SystemExit("Set ADMIN_EMAIL and a unique ADMIN_PASSWORD (at least 12 characters) in .env")
    ensure_indexes()
    users = get_users_collection()
    if users.find_one({"email": email}):
        raise SystemExit("That email already exists. No changes made.")
    try:
        users.insert_one({"name": "Administrator", "email": email, "password_hash": hash_password(password), "role": "admin", "is_active": True, "created_at": datetime.now(timezone.utc)})
    except DuplicateKeyError:
        raise SystemExit("Email already exists")
    print("Admin user created")

if __name__ == "__main__":
    main()
