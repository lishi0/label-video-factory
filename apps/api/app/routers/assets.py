from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import Asset, Project, TimelineSegment
from app.schemas.asset import AssetResponse, AssetSegmentResponse, AssetUpdate
from app.schemas.common import PaginatedResponse
from app.services.asset_upload import reanalyze_asset, upload_project_asset
from app.storage.base import get_storage_backend

router = APIRouter(tags=["assets"])

ALLOWED_CONTENT_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/webm",
    "video/x-matroska",
    "image/jpeg",
    "image/png",
    "image/webp",
}


def _asset_response(asset: Asset) -> AssetResponse:
    return AssetResponse(
        id=asset.id,
        project_id=asset.project_id,
        shot_task_id=asset.shot_task_id,
        asset_number=asset.asset_number,
        asset_type=asset.asset_type,
        original_filename=asset.original_filename,
        content_type=asset.content_type,
        file_size_bytes=asset.file_size_bytes,
        storage_key=asset.storage_key,
        duration_seconds=asset.duration_seconds,
        width=asset.width,
        height=asset.height,
        fps=asset.fps,
        has_audio=asset.has_audio,
        codec=asset.codec,
        orientation=asset.orientation,
        manual_tags=asset.manual_tags,
        inferred_tags=asset.inferred_tags,
        status=asset.status,
        error_message=asset.error_message,
        segments=[
            AssetSegmentResponse(
                id=segment.id,
                order=segment.order,
                start=segment.start,
                end=segment.end,
                duration=segment.duration,
                shot_type=segment.shot_type,
                tags=segment.tags,
                quality_score=segment.quality_score,
            )
            for segment in sorted(asset.segments, key=lambda s: s.order)
        ],
        created_at=asset.created_at,
    )


async def _get_project(session: AsyncSession, org_id: UUID, project_id: UUID) -> Project:
    project = (
        await session.execute(
            select(Project)
            .where(Project.id == project_id)
            .where(Project.organization_id == org_id)
            .where(Project.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


async def _get_asset(session: AsyncSession, org_id: UUID, asset_id: UUID) -> Asset:
    asset = (
        await session.execute(
            select(Asset)
            .options(selectinload(Asset.segments))
            .where(Asset.id == asset_id)
            .where(Asset.organization_id == org_id)
            .where(Asset.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.get("/projects/{project_id}/assets", response_model=PaginatedResponse[AssetResponse])
async def list_project_assets(
    project_id: UUID,
    page: int = 1,
    page_size: int = 20,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AssetResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base_query = (
        select(Asset)
        .where(Asset.project_id == project_id)
        .where(Asset.organization_id == auth.membership.organization_id)
        .where(Asset.deleted_at.is_(None))
    )
    total = (await session.execute(select(func.count()).select_from(base_query.subquery()))).scalar_one()
    items = (
        await session.execute(
            base_query.options(selectinload(Asset.segments))
            .order_by(Asset.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return PaginatedResponse(
        items=[_asset_response(asset) for asset in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/projects/{project_id}/assets", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    project_id: UUID,
    file: UploadFile = File(...),
    shot_task_id: UUID | None = Form(default=None),
    tags: str = Form(default=""),
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> AssetResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required")

    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES and not content_type.startswith(("video/", "image/")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported content type: {content_type}")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")
    if len(data) > settings.asset_max_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large")

    manual_tags = [tag.strip() for tag in tags.split(",") if tag.strip()]
    storage = get_storage_backend()
    try:
        asset = await upload_project_asset(
            session,
            storage,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
            filename=file.filename,
            content_type=content_type or "application/octet-stream",
            data=data,
            manual_tags=manual_tags,
            shot_task_id=shot_task_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await session.commit()
    await session.refresh(asset, attribute_names=["segments"])
    return _asset_response(asset)


@router.get("/assets/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> AssetResponse:
    asset = await _get_asset(session, auth.membership.organization_id, asset_id)
    return _asset_response(asset)


@router.patch("/assets/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: UUID,
    payload: AssetUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> AssetResponse:
    asset = await _get_asset(session, auth.membership.organization_id, asset_id)
    if payload.manual_tags is not None:
        asset.manual_tags = payload.manual_tags
    if payload.shot_task_id is not None:
        asset.shot_task_id = payload.shot_task_id
    asset.updated_by = auth.user.id
    await session.commit()
    await session.refresh(asset, attribute_names=["segments"])
    return _asset_response(asset)


@router.post("/assets/{asset_id}/analyze", response_model=AssetResponse)
async def analyze_asset(
    asset_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> AssetResponse:
    asset = await _get_asset(session, auth.membership.organization_id, asset_id)
    storage = get_storage_backend()
    asset = await reanalyze_asset(session, storage, asset)
    await session.commit()
    await session.refresh(asset, attribute_names=["segments"])
    return _asset_response(asset)


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> None:
    asset = await _get_asset(session, auth.membership.organization_id, asset_id)
    in_use = (
        await session.execute(
            select(func.count())
            .select_from(TimelineSegment)
            .where(TimelineSegment.asset_id == asset.id)
            .where(TimelineSegment.deleted_at.is_(None))
        )
    ).scalar_one()
    if in_use > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Asset is referenced by a timeline and cannot be deleted",
        )
    asset.deleted_at = datetime.now(UTC)
    storage = get_storage_backend()
    await storage.delete(asset.storage_key)
    await session.commit()
