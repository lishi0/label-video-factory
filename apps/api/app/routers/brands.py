from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_BRAND_ROLES, require_roles
from app.models import Brand, Product
from app.schemas.brand import BrandCreate, BrandResponse, BrandUpdate
from app.schemas.common import PaginatedResponse
from app.services.project_number import slug_code

router = APIRouter(prefix="/brands", tags=["brands"])


@router.post("", response_model=BrandResponse, status_code=status.HTTP_201_CREATED)
async def create_brand(
    payload: BrandCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> BrandResponse:
    brand_code = payload.brand_code or slug_code(payload.brand_name)
    existing = await session.execute(
        select(Brand)
        .where(Brand.organization_id == auth.membership.organization_id)
        .where(Brand.brand_code == brand_code)
        .where(Brand.deleted_at.is_(None))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Brand code already exists")

    brand = Brand(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        brand_code=brand_code,
        brand_name=payload.brand_name,
        brand_description=payload.brand_description,
        primary_market=payload.primary_market,
        default_language=payload.default_language,
        supported_languages=payload.supported_languages,
        brand_tone=payload.brand_tone,
        target_audiences=payload.target_audiences,
        website_url=payload.website_url,
        forbidden_words=payload.forbidden_words,
        allowed_claims=payload.allowed_claims,
        forbidden_claims=payload.forbidden_claims,
        default_cta=payload.default_cta,
    )
    session.add(brand)
    await session.commit()
    await session.refresh(brand)
    return BrandResponse.model_validate(brand)


@router.get("", response_model=PaginatedResponse[BrandResponse])
async def list_brands(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[BrandResponse]:
    org_id = auth.membership.organization_id
    base = select(Brand).where(Brand.organization_id == org_id).where(Brand.deleted_at.is_(None))
    total_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(total_result.scalar_one())
    result = await session.execute(
        base.order_by(Brand.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    items = [BrandResponse.model_validate(item) for item in result.scalars().all()]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{brand_id}", response_model=BrandResponse)
async def get_brand(
    brand_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> BrandResponse:
    brand = await _get_brand_or_404(session, auth.membership.organization_id, brand_id)
    return BrandResponse.model_validate(brand)


@router.patch("/{brand_id}", response_model=BrandResponse)
async def update_brand(
    brand_id: UUID,
    payload: BrandUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> BrandResponse:
    brand = await _get_brand_or_404(session, auth.membership.organization_id, brand_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(brand, field, value)
    brand.updated_by = auth.user.id
    await session.commit()
    await session.refresh(brand)
    return BrandResponse.model_validate(brand)


@router.delete("/{brand_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brand(
    brand_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    brand = await _get_brand_or_404(session, auth.membership.organization_id, brand_id)
    product_count = await session.execute(
        select(func.count())
        .select_from(Product)
        .where(Product.brand_id == brand_id)
        .where(Product.organization_id == auth.membership.organization_id)
        .where(Product.deleted_at.is_(None))
    )
    if int(product_count.scalar_one()) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Brand has active products; delete products first",
        )
    brand.deleted_at = datetime.now(UTC)
    brand.updated_by = auth.user.id
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _get_brand_or_404(session: AsyncSession, org_id: UUID, brand_id: UUID) -> Brand:
    result = await session.execute(
        select(Brand)
        .where(Brand.id == brand_id)
        .where(Brand.organization_id == org_id)
        .where(Brand.deleted_at.is_(None))
    )
    brand = result.scalar_one_or_none()
    if brand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brand not found")
    return brand
