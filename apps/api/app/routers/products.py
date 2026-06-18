from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_BRAND_ROLES, require_roles
from app.models import Brand, Product, ProductClaim, Project
from app.schemas.common import PaginatedResponse
from app.schemas.product import ProductCreate, ProductResponse, ProductUpdate
from app.services.project_number import slug_code

router = APIRouter(prefix="/products", tags=["products"])


def _to_product_response(product: Product) -> ProductResponse:
    return ProductResponse.model_validate(product)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProductResponse:
    brand = await session.execute(
        select(Brand)
        .where(Brand.id == payload.brand_id)
        .where(Brand.organization_id == auth.membership.organization_id)
        .where(Brand.deleted_at.is_(None))
    )
    if brand.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brand not found")

    product_code = payload.product_code or slug_code(payload.model_name)
    product = Product(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        brand_id=payload.brand_id,
        model_name=payload.model_name,
        product_code=product_code,
        product_category=payload.product_category,
        sku=payload.sku,
        key_features=payload.key_features,
        customer_pain_points=payload.customer_pain_points,
        target_scenarios=payload.target_scenarios,
    )
    session.add(product)
    await session.flush()

    for claim in payload.claims:
        session.add(
            ProductClaim(
                organization_id=auth.membership.organization_id,
                created_by=auth.user.id,
                updated_by=auth.user.id,
                product_id=product.id,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                approved=claim.approved,
            )
        )

    await session.commit()
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.claims))
        .where(Product.id == product.id)
    )
    return _to_product_response(result.scalar_one())


@router.get("", response_model=PaginatedResponse[ProductResponse])
async def list_products(
    brand_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    base = (
        select(Product)
        .options(selectinload(Product.claims))
        .where(Product.organization_id == auth.membership.organization_id)
        .where(Product.deleted_at.is_(None))
    )
    if brand_id:
        base = base.where(Product.brand_id == brand_id)

    count_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(count_result.scalar_one())
    result = await session.execute(
        base.order_by(Product.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    items = [_to_product_response(item) for item in result.scalars().unique().all()]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProductResponse:
    product = await _get_product_or_404(session, auth.membership.organization_id, product_id)
    return _to_product_response(product)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProductResponse:
    product = await _get_product_or_404(session, auth.membership.organization_id, product_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    product.updated_by = auth.user.id
    await session.commit()
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.claims))
        .where(Product.id == product.id)
    )
    return _to_product_response(result.scalar_one())


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    product = await _get_product_or_404(session, auth.membership.organization_id, product_id)
    project_count = await session.execute(
        select(func.count())
        .select_from(Project)
        .where(Project.product_id == product_id)
        .where(Project.organization_id == auth.membership.organization_id)
        .where(Project.deleted_at.is_(None))
    )
    if int(project_count.scalar_one()) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product has active projects; delete projects first",
        )
    product.deleted_at = datetime.now(UTC)
    product.updated_by = auth.user.id
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _get_product_or_404(session: AsyncSession, org_id: UUID, product_id: UUID) -> Product:
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.claims))
        .where(Product.id == product_id)
        .where(Product.organization_id == org_id)
        .where(Product.deleted_at.is_(None))
    )
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product
