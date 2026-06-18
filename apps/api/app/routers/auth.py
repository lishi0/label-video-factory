from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import AuthContext, get_current_auth
from app.models import Organization, OrganizationMember, User, UserRole
from app.schemas.auth import LoginRequest, MeResponse, MembershipResponse, RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    existing = await session.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    org = Organization(name=payload.organization_name)
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    membership = OrganizationMember(organization=org, user=user, role=UserRole.ADMIN)
    session.add_all([org, user, membership])
    await session.commit()
    await session.refresh(user)
    await session.refresh(org)

    token = create_access_token(str(user.id), {"org_id": str(org.id), "role": UserRole.ADMIN.value})
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    result = await session.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User inactive")

    membership_result = await session.execute(
        select(OrganizationMember)
        .where(OrganizationMember.user_id == user.id)
        .where(OrganizationMember.deleted_at.is_(None))
        .order_by(OrganizationMember.created_at.asc())
        .limit(1)
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No organization membership")

    token = create_access_token(
        str(user.id),
        {"org_id": str(membership.organization_id), "role": membership.role.value},
    )
    return TokenResponse(access_token=token)


@router.get("/me", response_model=MeResponse)
async def me(auth: AuthContext = Depends(get_current_auth), session: AsyncSession = Depends(get_db)) -> MeResponse:
    result = await session.execute(
        select(OrganizationMember, Organization)
        .join(Organization, Organization.id == OrganizationMember.organization_id)
        .where(OrganizationMember.user_id == auth.user.id)
        .where(OrganizationMember.deleted_at.is_(None))
    )
    memberships = [
        MembershipResponse(
            organization_id=member.organization_id,
            organization_name=org.name,
            role=member.role,
        )
        for member, org in result.all()
    ]
    return MeResponse(
        user=UserResponse.model_validate(auth.user),
        memberships=memberships,
    )
