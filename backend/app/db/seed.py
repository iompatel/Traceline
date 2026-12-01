"""
Database seed script — creates initial roles and a demo admin account.

Run with: python -m app.db.seed

This script is idempotent — it checks for existing data before inserting.
Demo credentials are clearly labeled and should not be used in production.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.db.models import Role, User, UserRole

# ── Default roles ────────────────────────────────────────────────
DEFAULT_ROLES = [
    {
        "name": "admin",
        "description": "System administrator — manages users, roles, and system configuration",
    },
    {
        "name": "investigator",
        "description": "Case investigator — uploads evidence, runs NLP, reviews events",
    },
    {
        "name": "reviewer",
        "description": "Case reviewer — accepts/rejects events, reviews timelines",
    },
    {
        "name": "approver",
        "description": "Case supervisor — gives final approval or requests changes",
    },
    {"name": "viewer", "description": "Read-only access to assigned cases and timelines"},
]

# ── Accounts ─────────────────────────────────────────────────────
# Production bootstrap: the first admin is provisioned from environment
# variables (BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD). The
# well-known demonstration accounts below are created ONLY when an
# explicit opt-in flag is set (SEED_DEMO_ACCOUNTS=true) — they must
# never exist in a real deployment.
DEMO_ACCOUNTS: list[dict[str, Any]] = [
    {
        "full_name": "Admin User (Demo)",
        "email": "admin@traceline.demo",
        "password": "Admin@12345",
        "roles": ["admin"],
    },
    {
        "full_name": "Jane Investigator (Demo)",
        "email": "investigator@traceline.demo",
        "password": "Invest@12345",
        "roles": ["investigator"],
    },
    {
        "full_name": "Robert Reviewer (Demo)",
        "email": "reviewer@traceline.demo",
        "password": "Review@12345",
        "roles": ["reviewer"],
    },
    {
        "full_name": "Alice Viewer (Demo)",
        "email": "viewer@traceline.demo",
        "password": "Viewer@12345",
        "roles": ["viewer"],
    },
    {
        "full_name": "Samira Approver (Demo)",
        "email": "approver@traceline.demo",
        "password": "Approve@12345",
        "roles": ["approver"],
    },
]


def seed_roles(db: Session) -> dict[str, Role]:
    """Create roles if they don't exist. Returns a name→Role mapping."""
    role_map = {}
    for role_data in DEFAULT_ROLES:
        role = db.execute(select(Role).where(Role.name == role_data["name"])).scalar_one_or_none()
        if role is None:
            role = Role(**role_data)
            db.add(role)
            db.flush()
            print(f"  Created role: {role.name}")
        else:
            print(f"  Role exists: {role.name}")
        role_map[role.name] = role
    return role_map


def seed_bootstrap_admin(db: Session, role_map: dict[str, Role]) -> None:
    """Provision the first administrator from environment variables."""
    import os

    email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or not password:
        return
    if len(password) < 12:
        raise ValueError("BOOTSTRAP_ADMIN_PASSWORD must be at least 12 characters")
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing:
        print(f"  Bootstrap admin exists: {email}")
        return
    user = User(
        full_name="Administrator",
        email=email,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role_map["admin"].id))
    print(f"  Bootstrap admin created: {email}")


def seed_demo_accounts(db: Session, role_map: dict[str, Role]) -> None:
    """Create demonstration accounts — only with explicit opt-in."""
    import os

    enabled = os.environ.get("SEED_DEMO_ACCOUNTS", "").strip().lower() == "true"
    if not enabled:
        print("  Demo accounts skipped (set SEED_DEMO_ACCOUNTS=true to enable)")
        return
    if settings.ENVIRONMENT == "production":
        raise RuntimeError("Refusing to seed well-known demo accounts in production")
    for acct in DEMO_ACCOUNTS:
        existing = db.execute(select(User).where(User.email == acct["email"])).scalar_one_or_none()
        if existing:
            print(f"  Demo account exists: {acct['email']}")
            continue

        user = User(
            full_name=acct["full_name"],
            email=acct["email"],
            password_hash=hash_password(acct["password"]),
            is_active=True,
        )
        db.add(user)
        db.flush()

        for role_name in acct["roles"]:
            if role_name in role_map:
                db.add(UserRole(user_id=user.id, role_id=role_map[role_name].id))

        print(f"  Created demo account: {acct['email']} (roles: {', '.join(acct['roles'])})")


def run_seed() -> None:
    """Execute the full seed process."""
    print("🌱 Seeding TraceLine database...")
    db = SessionLocal()
    try:
        print("\n📋 Roles:")
        role_map = seed_roles(db)

        print("\n👤 Accounts:")
        seed_bootstrap_admin(db, role_map)
        seed_demo_accounts(db, role_map)

        db.commit()
        print("\n✅ Seed completed successfully.")
    except Exception as e:
        db.rollback()
        print(f"\n❌ Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
