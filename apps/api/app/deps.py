from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import OrganizationMember, User, UserRole
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: User
    membership: OrganizationMember


async def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    user_id = payload.get("sub")
    org_id = payload.get("org_id")
    if not user_id or not org_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    result = await session.execute(
        select(User)
        .where(User.id == UUID(user_id))
        .where(User.is_active.is_(True))
        .where(User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    membership_result = await session.execute(
        select(OrganizationMember)
        .options(selectinload(OrganizationMember.organization))
        .where(OrganizationMember.user_id == user.id)
        .where(OrganizationMember.organization_id == UUID(org_id))
        .where(OrganizationMember.deleted_at.is_(None))
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization access denied")

    return AuthContext(user=user, membership=membership)


def require_roles(*roles: UserRole):
    async def _checker(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if auth.membership.role not in roles and auth.membership.role != UserRole.ADMIN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return auth

    return _checker


READ_ROLES = (
    UserRole.ADMIN,
    UserRole.BRAND_MANAGER,
    UserRole.OPERATOR,
    UserRole.REVIEWER,
    UserRole.EDITOR,
    UserRole.VIEWER,
)

WRITE_BRAND_ROLES = (UserRole.ADMIN, UserRole.BRAND_MANAGER)
WRITE_PROJECT_ROLES = (UserRole.ADMIN, UserRole.BRAND_MANAGER, UserRole.OPERATOR)
REVIEW_DECISION_ROLES = (UserRole.ADMIN, UserRole.BRAND_MANAGER, UserRole.REVIEWER)
REVIEW_COMMENT_ROLES = (
    UserRole.ADMIN,
    UserRole.BRAND_MANAGER,
    UserRole.OPERATOR,
    UserRole.REVIEWER,
    UserRole.EDITOR,
)
