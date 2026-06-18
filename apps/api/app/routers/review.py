from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import get_db
from app.deps import (
    AuthContext,
    READ_ROLES,
    REVIEW_COMMENT_ROLES,
    REVIEW_DECISION_ROLES,
    WRITE_PROJECT_ROLES,
    require_roles,
)
from app.models import ExportPackage, JobStatus, Project, RenderJob, ReviewComment, VideoVersion
from app.schemas.common import PaginatedResponse
from app.schemas.review import (
    ExportPackageResponse,
    ReviewCommentCreate,
    ReviewCommentResponse,
    ReviewCommentUpdate,
    VideoVersionRejectRequest,
    VideoVersionResponse,
)
from app.services.export_service import create_export_package
from app.services.video_version import (
    approve_video_version,
    publish_render_as_video_version,
    reject_video_version,
    submit_video_version_for_review,
)
from app.utils.paths import resolve_path_under_root

router = APIRouter(tags=["review"])


def _comment_response(comment: ReviewComment) -> ReviewCommentResponse:
    return ReviewCommentResponse(
        id=comment.id,
        video_version_id=comment.video_version_id,
        author_user_id=comment.author_user_id,
        timestamp_seconds=comment.timestamp_seconds,
        body=comment.body,
        severity=comment.severity,
        resolved=comment.resolved,
        created_at=comment.created_at,
    )


def _video_version_response(version: VideoVersion) -> VideoVersionResponse:
    return VideoVersionResponse(
        id=version.id,
        project_id=version.project_id,
        render_job_id=version.render_job_id,
        timeline_id=version.timeline_id,
        version_number=version.version_number,
        version_code=version.version_code,
        status=version.status,
        platform=version.platform,
        aspect_ratio=version.aspect_ratio,
        storage_key=version.storage_key,
        duration_seconds=version.duration_seconds,
        file_size_bytes=version.file_size_bytes,
        width=version.width,
        height=version.height,
        fps=version.fps,
        has_watermark=version.has_watermark,
        approved_by=version.approved_by,
        approved_at=version.approved_at,
        rejection_reason=version.rejection_reason,
        comments=[_comment_response(comment) for comment in sorted(version.comments, key=lambda c: c.timestamp_seconds)],
        created_at=version.created_at,
    )


def _export_response(package: ExportPackage) -> ExportPackageResponse:
    return ExportPackageResponse(
        id=package.id,
        video_version_id=package.video_version_id,
        status=package.status,
        formats=package.formats,
        manifest=package.manifest,
        error_message=package.error_message,
        created_at=package.created_at,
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


async def _get_render_job(session: AsyncSession, org_id: UUID, render_id: UUID) -> RenderJob:
    job = (
        await session.execute(
            select(RenderJob)
            .where(RenderJob.id == render_id)
            .where(RenderJob.organization_id == org_id)
            .where(RenderJob.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render job not found")
    return job


async def _get_video_version(session: AsyncSession, org_id: UUID, version_id: UUID) -> VideoVersion:
    version = (
        await session.execute(
            select(VideoVersion)
            .options(selectinload(VideoVersion.comments))
            .where(VideoVersion.id == version_id)
            .where(VideoVersion.organization_id == org_id)
            .where(VideoVersion.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video version not found")
    return version


@router.post("/renders/{render_id}/publish", response_model=VideoVersionResponse, status_code=status.HTTP_201_CREATED)
async def publish_render(
    render_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> VideoVersionResponse:
    render_job = await _get_render_job(session, auth.membership.organization_id, render_id)
    try:
        version = await publish_render_as_video_version(
            session,
            render_job=render_job,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    await session.refresh(version, attribute_names=["comments"])
    return _video_version_response(version)


@router.get("/projects/{project_id}/video-versions", response_model=PaginatedResponse[VideoVersionResponse])
async def list_video_versions(
    project_id: UUID,
    page: int = 1,
    page_size: int = 20,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[VideoVersionResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(VideoVersion)
        .options(selectinload(VideoVersion.comments))
        .where(VideoVersion.project_id == project_id)
        .where(VideoVersion.organization_id == auth.membership.organization_id)
        .where(VideoVersion.deleted_at.is_(None))
    )
    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    items = (
        await session.execute(
            base.order_by(VideoVersion.version_number.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return PaginatedResponse(
        items=[_video_version_response(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/video-versions/{version_id}", response_model=VideoVersionResponse)
async def get_video_version(
    version_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> VideoVersionResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    return _video_version_response(version)


@router.post("/video-versions/{version_id}/submit-review", response_model=VideoVersionResponse)
async def submit_for_review(
    version_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> VideoVersionResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    try:
        version = await submit_video_version_for_review(session, version, user_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    await session.refresh(version, attribute_names=["comments"])
    return _video_version_response(version)


@router.post("/video-versions/{version_id}/approve", response_model=VideoVersionResponse)
async def approve_version(
    version_id: UUID,
    auth: AuthContext = Depends(require_roles(*REVIEW_DECISION_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> VideoVersionResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    try:
        version = await approve_video_version(session, version, user_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    await session.refresh(version, attribute_names=["comments"])
    return _video_version_response(version)


@router.post("/video-versions/{version_id}/reject", response_model=VideoVersionResponse)
async def reject_version(
    version_id: UUID,
    payload: VideoVersionRejectRequest,
    auth: AuthContext = Depends(require_roles(*REVIEW_DECISION_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> VideoVersionResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    try:
        version = await reject_video_version(session, version, user_id=auth.user.id, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    await session.refresh(version, attribute_names=["comments"])
    return _video_version_response(version)


@router.post("/video-versions/{version_id}/comments", response_model=ReviewCommentResponse, status_code=status.HTTP_201_CREATED)
async def add_comment(
    version_id: UUID,
    payload: ReviewCommentCreate,
    auth: AuthContext = Depends(require_roles(*REVIEW_COMMENT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ReviewCommentResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    comment = ReviewComment(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        video_version_id=version.id,
        author_user_id=auth.user.id,
        timestamp_seconds=payload.timestamp_seconds,
        body=payload.body,
        severity=payload.severity,
    )
    session.add(comment)
    await session.commit()
    await session.refresh(comment)
    return _comment_response(comment)


@router.patch("/comments/{comment_id}", response_model=ReviewCommentResponse)
async def update_comment(
    comment_id: UUID,
    payload: ReviewCommentUpdate,
    auth: AuthContext = Depends(require_roles(*REVIEW_COMMENT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ReviewCommentResponse:
    comment = (
        await session.execute(
            select(ReviewComment)
            .where(ReviewComment.id == comment_id)
            .where(ReviewComment.organization_id == auth.membership.organization_id)
            .where(ReviewComment.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if comment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    if payload.resolved is not None:
        comment.resolved = payload.resolved
    if payload.body is not None:
        comment.body = payload.body
    comment.updated_by = auth.user.id
    await session.commit()
    await session.refresh(comment)
    return _comment_response(comment)


@router.post("/video-versions/{version_id}/export", response_model=ExportPackageResponse, status_code=status.HTTP_201_CREATED)
async def export_video_version(
    version_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ExportPackageResponse:
    version = await _get_video_version(session, auth.membership.organization_id, version_id)
    try:
        package = await create_export_package(
            session,
            video_version=version,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    return _export_response(package)


@router.get("/video-versions/{version_id}/exports", response_model=PaginatedResponse[ExportPackageResponse])
async def list_exports(
    version_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ExportPackageResponse]:
    await _get_video_version(session, auth.membership.organization_id, version_id)
    base = (
        select(ExportPackage)
        .where(ExportPackage.video_version_id == version_id)
        .where(ExportPackage.organization_id == auth.membership.organization_id)
        .where(ExportPackage.deleted_at.is_(None))
    )
    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    items = (await session.execute(base.order_by(ExportPackage.created_at.desc()))).scalars().all()
    return PaginatedResponse(
        items=[_export_response(item) for item in items],
        total=total,
        page=1,
        page_size=total or 1,
    )


@router.get("/exports/{export_id}/download/{format_key}")
async def download_export_file(
    export_id: UUID,
    format_key: str,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> FileResponse:
    package = (
        await session.execute(
            select(ExportPackage)
            .where(ExportPackage.id == export_id)
            .where(ExportPackage.organization_id == auth.membership.organization_id)
            .where(ExportPackage.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if package is None or package.status != JobStatus.SUCCEEDED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export package not found")
    normalized = format_key.upper()
    file_path = package.manifest.get(normalized)
    if not file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Format not available")
    try:
        path = resolve_path_under_root(Path(file_path), Path(settings.export_output_path))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid export path") from exc
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file missing on disk")
    media_types = {
        "MP4": "video/mp4",
        "SRT": "application/x-subrip",
        "METADATA_JSON": "application/json",
    }
    return FileResponse(path=path, media_type=media_types.get(normalized, "application/octet-stream"), filename=path.name)
