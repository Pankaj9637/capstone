import sys
import os
import asyncio
import argparse
from datetime import datetime, timezone

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.future import select
from app.core.database import async_session_factory, init_db
from app.core.security import hash_password
from app.models.db import (
    AdminUser, Role, Permission, RolePermission, AdminUserRole,
    EmbeddingIndexVersion, AppSetting
)
from app.core.config import settings

PERMISSIONS_MAP = [
    ("documents:read", "Read documents", "Permission to view uploaded and indexed documents"),
    ("documents:write", "Write documents", "Permission to upload, parse, and activate documents"),
    ("documents:delete", "Delete documents", "Permission to archive or delete documents"),
    ("crawler:manage", "Manage website crawler", "Permission to configure and trigger web crawls"),
    ("conversations:read", "Read conversations", "Permission to view redacted visitor conversation logs"),
    ("conversations:delete", "Delete conversations", "Permission to delete or archive conversations"),
    ("privacy:reveal", "Reveal raw PII", "Special authorization to inspect original unredacted PII"),
    ("intent:correct", "Correct intents", "Permission to manually adjust intent classification tags"),
    ("analytics:view", "View analytics", "Permission to inspect aggregate metrics and query trends"),
    ("models:configure", "Configure AI models", "Permission to adjust local LLM and embedding configurations"),
    ("system:settings", "Manage system settings", "Permission to update system branding and policies"),
    ("audit:read", "Read audit logs", "Permission to inspect administrative activity logs"),
]

ROLES_PERMISSIONS = {
    "super_admin": [p[0] for p in PERMISSIONS_MAP],
    "content_admin": [
        "documents:read", "documents:write", "documents:delete",
        "crawler:manage", "conversations:read", "intent:correct", "analytics:view"
    ],
    "analyst": [
        "conversations:read", "intent:correct", "analytics:view"
    ],
    "privacy_officer": [
        "conversations:read", "privacy:reveal", "audit:read"
    ]
}


async def bootstrap(admin_email: str, admin_password: str, admin_name: str = "College Administrator"):
    print(f"[*] Initializing database tables...")
    await init_db()

    async with async_session_factory() as session:
        # 1. Seed Permissions
        print("[*] Seeding permissions...")
        db_perms = {}
        for code, name, desc in PERMISSIONS_MAP:
            result = await session.execute(select(Permission).where(Permission.code == code))
            perm = result.scalars().first()
            if not perm:
                perm = Permission(code=code, name=name, description=desc)
                session.add(perm)
                await session.flush()
            db_perms[code] = perm

        # 2. Seed Roles and RolePermissions
        print("[*] Seeding roles and role-permission mappings...")
        db_roles = {}
        for role_name, perm_codes in ROLES_PERMISSIONS.items():
            result = await session.execute(select(Role).where(Role.name == role_name))
            role = result.scalars().first()
            if not role:
                role = Role(
                    name=role_name,
                    description=f"{role_name.replace('_', ' ').title()} role for college staff"
                )
                session.add(role)
                await session.flush()
            db_roles[role_name] = role

            # Assign permissions
            for code in perm_codes:
                perm = db_perms[code]
                rp_result = await session.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm.id
                    )
                )
                if not rp_result.scalars().first():
                    session.add(RolePermission(role_id=role.id, permission_id=perm.id))

        # 3. Create Super Admin User
        print(f"[*] Bootstrapping Super Admin user: {admin_email}...")
        result = await session.execute(select(AdminUser).where(AdminUser.email == admin_email))
        user = result.scalars().first()
        if not user:
            user = AdminUser(
                email=admin_email,
                password_hash=hash_password(admin_password),
                full_name=admin_name,
                is_active=True
            )
            session.add(user)
            await session.flush()

            # Assign super_admin role
            super_role = db_roles["super_admin"]
            session.add(AdminUserRole(user_id=user.id, role_id=super_role.id))
            print(f"[+] Created Super Admin: {admin_email}")
        else:
            print(f"[-] Admin {admin_email} already exists. Updating password...")
            user.password_hash = hash_password(admin_password)
            user.is_active = True

        # 4. Seed Embedding Index Version
        print("[*] Registering active embedding index...")
        idx_result = await session.execute(
            select(EmbeddingIndexVersion).where(
                EmbeddingIndexVersion.model_name == settings.EMBEDDING_MODEL_NAME
            )
        )
        if not idx_result.scalars().first():
            session.add(EmbeddingIndexVersion(
                model_name=settings.EMBEDDING_MODEL_NAME,
                dimension=settings.EMBEDDING_DIMENSION,
                is_active=True
            ))

        # 5. Seed Initial App Settings
        print("[*] Seeding default app settings...")
        default_settings = {
            "widget_branding": {
                "college_name": "College of Arts & Sciences",
                "bot_title": "College Assistant",
                "welcome_message": "Hello! Ask me any questions about admissions, fees, courses, exams, or campus life.",
                "primary_color": "#1e3a8a",
                "position": "bottom-right"
            },
            "retention_policy": {
                "visitor_session_days": 30,
                "pii_vault_days": 90,
                "audit_log_days": 365
            },
            "crawler_policy": {
                "approved_domains": ["college.edu", "www.college.edu"],
                "rate_limit_rps": 2.0,
                "max_depth": 3
            }
        }
        for key, val in default_settings.items():
            s_result = await session.execute(select(AppSetting).where(AppSetting.key == key))
            if not s_result.scalars().first():
                session.add(AppSetting(
                    key=key,
                    value_json=val,
                    category="system",
                    description=f"Default {key.replace('_', ' ')}"
                ))

        await session.commit()
        print("[SUCCESS] Bootstrap completed successfully!")


def main():
    parser = argparse.ArgumentParser(description="Bootstrap College RAG Admin User and Configuration")
    parser.add_argument("--email", default="admin@college.edu", help="Admin email address")
    parser.add_argument("--password", default="AdminSecure2026!", help="Admin password")
    parser.add_argument("--name", default="Super Administrator", help="Admin display name")
    args = parser.parse_args()

    asyncio.run(bootstrap(args.email, args.password, args.name))


if __name__ == "__main__":
    main()
