from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import Brand, Product, Project
from app.schemas.common import PaginatedResponse
from app.schemas.project import PROJECT_STEPS, ProjectCreate, ProjectResponse, ProjectStepStatus, ProjectUpdate
from app.services.project_number import generate_project_number

router = APIRouter(prefix="/projects", tags=["projects"])


def _build_steps(project: Project) -> list[ProjectStepStatus]:
    steps: list[ProjectStepStatus] = []
    for step_def in PROJECT_STEPS:
        step_num = step_def["step"]
        if step_num < project.current_step:
            step_status = "completed"
            blocked = None
        elif step_num == project.current_step:
            step_status = "active"
            blocked = None
        else:
            step_status = "pending"
            blocked = None
        steps.append(
            ProjectStepStatus(
                step=step_num,
                key=step_def["key"],
                label=step_def["label"],
                status=step_status,
                blocked_reason=blocked,
            )
        )
    return steps


def _to_project_response(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        organization_id=project.organization_id,
        project_number=project.project_number,
        brand_id=project.brand_id,
        product_id=project.product_id,
        project_name=project.project_name,
        platforms=project.platforms,
        target_market=project.target_market,
        target_language=project.target_language,
        content_track=project.content_track,
        campaign_goal=project.campaign_goal,
        audience=project.audience,
        duration_min=project.duration_min,
        duration_max=project.duration_max,
        aspect_ratios=project.aspect_ratios,
        output_count=project.output_count,
        status=project.status,
        current_step=project.current_step,
        steps=_build_steps(project),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    if payload.duration_min > payload.duration_max:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="duration_min must be <= duration_max")

    brand = await _get_brand(session, auth.membership.organization_id, payload.brand_id)
    product = await _get_product(session, auth.membership.organization_id, payload.product_id)
    if product.brand_id != brand.id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Product does not belong to brand")

    project_number = await generate_project_number(session, brand, product)
    project = Project(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        project_number=project_number,
        brand_id=payload.brand_id,
        product_id=payload.product_id,
        project_name=payload.project_name,
        platforms=payload.platforms,
        target_market=payload.target_market,
        target_language=payload.target_language,
        content_track=payload.content_track,
        campaign_goal=payload.campaign_goal,
        audience=payload.audience,
        duration_min=payload.duration_min,
        duration_max=payload.duration_max,
        aspect_ratios=payload.aspect_ratios,
        output_count=payload.output_count,
    )
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return _to_project_response(project)


@router.get("", response_model=PaginatedResponse[ProjectResponse])
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ProjectResponse]:
    base = (
        select(Project)
        .where(Project.organization_id == auth.membership.organization_id)
        .where(Project.deleted_at.is_(None))
    )
    total_result = await session.execute(select(func.count()).select_from(base.subquery()))
    total = int(total_result.scalar_one())
    result = await session.execute(
        base.order_by(Project.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    items = [_to_project_response(item) for item in result.scalars().all()]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    project = await _get_project_or_404(session, auth.membership.organization_id, project_id)
    return _to_project_response(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ProjectResponse:
    project = await _get_project_or_404(session, auth.membership.organization_id, project_id)
    updates = payload.model_dump(exclude_unset=True)
    if "duration_min" in updates or "duration_max" in updates:
        dmin = updates.get("duration_min", project.duration_min)
        dmax = updates.get("duration_max", project.duration_max)
        if dmin > dmax:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="duration_min must be <= duration_max")
    for field, value in updates.items():
        setattr(project, field, value)
    project.updated_by = auth.user.id
    await session.commit()
    await session.refresh(project)
    return _to_project_response(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    project = await _get_project_or_404(session, auth.membership.organization_id, project_id)
    project.deleted_at = datetime.now(UTC)
    project.updated_by = auth.user.id
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _get_brand(session: AsyncSession, org_id: UUID, brand_id: UUID) -> Brand:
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


async def _get_product(session: AsyncSession, org_id: UUID, product_id: UUID) -> Product:
    result = await session.execute(
        select(Product)
        .where(Product.id == product_id)
        .where(Product.organization_id == org_id)
        .where(Product.deleted_at.is_(None))
    )
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


async def _get_project_or_404(session: AsyncSession, org_id: UUID, project_id: UUID) -> Project:
    result = await session.execute(
        select(Project)
        .where(Project.id == project_id)
        .where(Project.organization_id == org_id)
        .where(Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project
