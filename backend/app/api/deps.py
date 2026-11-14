from datetime import datetime, timezone, timedelta
from typing import Optional, List, Set
from fastapi import Depends, HTTPException, status, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token, generate_visitor_session_token, hash_token
from app.models.db import AdminUser, VisitorSession, Role, Permission, RolePermission, AdminUserRole

security_scheme = HTTPBearer(auto_error=False)


async def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
) -> AdminUser:
    """Validate Bearer token and retrieve active administrative user with roles & permissions."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload["sub"]
    query = (
        select(AdminUser)
        .where(AdminUser.id == user_id, AdminUser.is_active == True)
        .options(
            selectinload(AdminUser.user_roles)
            .selectinload(AdminUserRole.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission)
        )
    )
    result = await db.execute(query)
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_optional_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db)
) -> Optional[AdminUser]:
    """Validate Bearer token if present, returns None if anonymous."""
    if not credentials or not credentials.credentials:
        return None
    try:
        token = credentials.credentials
        payload = decode_access_token(token)
        if not payload or "sub" not in payload:
            return None
        user_id = payload["sub"]
        query = (
            select(AdminUser)
            .where(AdminUser.id == user_id, AdminUser.is_active == True)
            .options(
                selectinload(AdminUser.user_roles)
                .selectinload(AdminUserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
        )
        result = await db.execute(query)
        return result.scalars().first()
    except Exception:
        return None


def require_permission(permission_code: str):
    """Enforces fine-grained role-based access control (RBAC) server-side."""
    async def permission_checker(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
        user_perms: Set[str] = set()
        for ur in admin.user_roles:
            for rp in ur.role.role_permissions:
                user_perms.add(rp.permission.code)
        
        # Super admin has all permissions
        for ur in admin.user_roles:
            if ur.role.name == "super_admin":
                return admin

        if permission_code not in user_perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: Missing required permission '{permission_code}'"
            )
        return admin

    return permission_checker


async def get_or_create_visitor_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db)
) -> VisitorSession:
    """
    Extracts or creates a visitor session identified via a secure HttpOnly cookie.
    Resumes conversations across browser restarts within retention policy.
    """
    cookie_name = "college_chat_session"
    raw_token = request.cookies.get(cookie_name)
    now = datetime.now(timezone.utc)
    ip = request.client.host if request.client else "unknown"
    ip_hashed = hash_token(ip)
    ua = request.headers.get("user-agent", "unknown")[:250]

    session_obj: Optional[VisitorSession] = None

    if raw_token:
        token_hash = hash_token(raw_token)
        query = select(VisitorSession).where(
            VisitorSession.session_token_hash == token_hash,
            VisitorSession.expires_at > now
        )
        result = await db.execute(query)
        session_obj = result.scalars().first()

    if not session_obj:
        # Generate new opaque cryptographically random session token
        raw_token = generate_visitor_session_token()
        token_hash = hash_token(raw_token)
        expires = now + timedelta(days=settings.VISITOR_SESSION_EXPIRE_DAYS)

        session_obj = VisitorSession(
            session_token_hash=token_hash,
            ip_hash=ip_hashed,
            user_agent=ua,
            created_at=now,
            last_seen_at=now,
            expires_at=expires
        )
        db.add(session_obj)
        await db.commit()
        await db.refresh(session_obj)

        # Set secure HttpOnly cookie
        response.set_cookie(
            key=cookie_name,
            value=raw_token,
            max_age=settings.VISITOR_SESSION_EXPIRE_DAYS * 86400,
            expires=settings.VISITOR_SESSION_EXPIRE_DAYS * 86400,
            path="/",
            httponly=True,
            secure=(settings.ENVIRONMENT == "production"),
            samesite="lax"
        )
    else:
        # Refresh last seen timestamp
        session_obj.last_seen_at = now
        await db.commit()

    return session_obj
