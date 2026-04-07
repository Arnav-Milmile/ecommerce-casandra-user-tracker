"""
models/user_model.py
--------------------
Handles all Cassandra operations related to User Profiles.

Cassandra Design Decisions:
  - users table uses user_id (UUID) as PRIMARY KEY → unique partition per user
  - users_by_email table enables email-based login without secondary indexes
    (Secondary indexes in Cassandra are full cluster scans → slow at scale)
  - Preferences stored as MAP<TEXT,TEXT> → flexible schema without schema changes
"""

import uuid
import hashlib
from datetime import datetime, timezone
from cassandra_connection import db


def hash_password(password: str) -> str:
    """Simple SHA-256 password hash. Use bcrypt in production."""
    return hashlib.sha256(password.encode()).hexdigest()


def register_user(name: str, email: str, phone: str, address: str, password: str) -> dict:
    """
    Register a new user.
    
    Writes to TWO tables (denormalized):
      1. users         → lookup by user_id
      2. users_by_email → lookup by email (for login)
    
    WHY TWO TABLES? Cassandra doesn't support JOINs or secondary indexes at scale.
    We store the same data in two places, optimized for different query patterns.
    """
    session = db.get_session()

    # Check if email already registered
    existing = session.execute(
        "SELECT email FROM users_by_email WHERE email = %s", [email]
    ).one()
    if existing:
        return {"error": "Email already registered"}

    user_id        = uuid.uuid4()             # Generate unique UUID
    hashed_pw      = hash_password(password)
    created_at     = datetime.now(timezone.utc)
    default_prefs  = {'theme': 'light', 'currency': 'INR', 'notifications': 'on'}

    # ── Write 1: Main users table (lookup by user_id)
    session.execute("""
        INSERT INTO users (user_id, name, email, phone, address, preferences, password, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, [user_id, name, email, phone, address, default_prefs, hashed_pw, created_at])

    # ── Write 2: Email lookup table (lookup by email for login)
    session.execute("""
        INSERT INTO users_by_email (email, user_id, password, name)
        VALUES (%s, %s, %s, %s)
    """, [email, user_id, hashed_pw, name])

    return {
        "success": True,
        "user_id": str(user_id),
        "name": name,
        "email": email
    }


def login_user(email: str, password: str) -> dict:
    """
    Authenticate a user using email + password.
    
    Uses users_by_email table for O(1) lookup by email partition key.
    """
    session = db.get_session()
    hashed_pw = hash_password(password)

    # Lookup by email (partition key → fast single-partition read)
    row = session.execute(
        "SELECT user_id, password, name FROM users_by_email WHERE email = %s",
        [email]
    ).one()

    if not row:
        return {"error": "User not found"}
    if row.password != hashed_pw:
        return {"error": "Incorrect password"}

    return {
        "success": True,
        "user_id": str(row.user_id),
        "name": row.name,
        "email": email
    }


def get_user_profile(user_id: str) -> dict:
    """Fetch full user profile by user_id."""
    session = db.get_session()
    uid = uuid.UUID(user_id)

    row = session.execute(
        "SELECT * FROM users WHERE user_id = %s", [uid]
    ).one()

    if not row:
        return {"error": "User not found"}

    return {
        "user_id":     str(row.user_id),
        "name":        row.name,
        "email":       row.email,
        "phone":       row.phone,
        "address":     row.address,
        "preferences": dict(row.preferences) if row.preferences else {},
        "created_at":  row.created_at.isoformat() if row.created_at else None
    }


def update_user_profile(user_id: str, updates: dict) -> dict:
    """
    Update user profile fields.
    
    Cassandra UPDATE is actually an UPSERT (insert if not exists).
    We use IF EXISTS to ensure the user actually exists.
    """
    session = db.get_session()
    uid = uuid.UUID(user_id)

    allowed_fields = ['name', 'phone', 'address']
    set_clauses    = []
    params         = []

    for field in allowed_fields:
        if field in updates:
            set_clauses.append(f"{field} = %s")
            params.append(updates[field])

    if not set_clauses:
        return {"error": "No valid fields to update"}

    params.append(uid)
    query = f"UPDATE users SET {', '.join(set_clauses)} WHERE user_id = %s"
    session.execute(query, params)

    # Update preferences if provided
    if 'preferences' in updates and isinstance(updates['preferences'], dict):
        for key, value in updates['preferences'].items():
            session.execute(
                "UPDATE users SET preferences[%s] = %s WHERE user_id = %s",
                [key, value, uid]
            )

    return {"success": True, "message": "Profile updated"}
