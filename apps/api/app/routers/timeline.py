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
from app.deps import AuthContext, READ_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import Project, RenderJob, Timeline
from app.schemas.common import PaginatedResponse
from app.schemas.timeline import (
    RenderJobResponse,
    TimelineGenerateRequest,
    TimelineResponse,
    TimelineSegmentResponse,
)
from app.services.render_service import create_and_run_render
from app.services.timeline_matching import generate_timeline_for_project
from app.storage.base import get_storage_backend
from app.utils.paths import resolve_path_under_root

router = APIRouter(tags=["timeline"])


def _timeline_response(timeline: Timeline) -> TimelineResponse:
    return TimelineResponse(
        id=timeline.id,
        project_id=timeline.project_id,
        template_id=timeline.template_id,
        version=timeline.version,
        status=timeline.status,
        total_duration=timeline.total_duration,
        average_match_score=timeline.average_match_score,
        warnings=timeline.warnings,
        segments=[
            TimelineSegmentResponse(
                id=segment.id,
                order=segment.order,
                template_segment_id=segment.template_segment_id,
                purpose=segment.purpose,
                target_duration=segment.target_duration,
                asset_id=segment.asset_id,
                asset_segment_id=segment.asset_segment_id,
                source_start=segment.source_start,
                source_end=segment.source_end,
                output_duration=segment.output_duration,
                subtitle_text=segment.subtitle_text,
                match_score=segment.match_score,
                match_reason=segment.match_reason,
                warnings=segment.warnings,
            )
            for segment in sorted(timeline.segments, key=lambda item: item.order)
        ],
        created_at=timeline.created_at,
    )


def _render_response(job: RenderJob) -> RenderJobResponse:
    return RenderJobResponse(
        id=job.id,
        project_id=job.project_id,
        timeline_id=job.timeline_id,
        status=job.status,
        output_storage_key=job.output_storage_key,
        output_filename=job.output_filename,
        width=job.width,
        height=job.height,
        fps=job.fps,
        duration_seconds=job.duration_seconds,
        file_size_bytes=job.file_size_bytes,
        watermark_applied=job.watermark_applied,
        stage=job.stage,
        error_message=job.error_message,
        created_at=job.created_at,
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


async def _get_timeline(session: AsyncSession, org_id: UUID, timeline_id: UUID) -> Timeline:
    timeline = (
        await session.execute(
            select(Timeline)
            .options(selectinload(Timeline.segments), selectinload(Timeline.template))
            .where(Timeline.id == timeline_id)
            .where(Timeline.organization_id == org_id)
            .where(Timeline.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if timeline is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timeline not found")
    return timeline


@router.post("/projects/{project_id}/timeline/generate", response_model=TimelineResponse)
async def generate_timeline(
    project_id: UUID,
    payload: TimelineGenerateRequest = TimelineGenerateRequest(),
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TimelineResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    try:
        timeline = await generate_timeline_for_project(
            session,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
            template_id=payload.template_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    await session.refresh(timeline, attribute_names=["segments"])
    return _timeline_response(timeline)


@router.get("/projects/{project_id}/timeline", response_model=TimelineResponse)
async def get_project_timeline(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TimelineResponse:
    await _get_project(session, auth.membership.organization_id, project_id)
    timeline = (
        await session.execute(
            select(Timeline)
            .options(selectinload(Timeline.segments))
            .where(Timeline.project_id == project_id)
            .where(Timeline.organization_id == auth.membership.organization_id)
            .where(Timeline.deleted_at.is_(None))
            .order_by(Timeline.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if timeline is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timeline not found")
    return _timeline_response(timeline)


@router.get("/timelines/{timeline_id}", response_model=TimelineResponse)
async def get_timeline(
    timeline_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TimelineResponse:
    timeline = await _get_timeline(session, auth.membership.organization_id, timeline_id)
    return _timeline_response(timeline)


@router.post("/timelines/{timeline_id}/render", response_model=RenderJobResponse, status_code=status.HTTP_201_CREATED)
async def render_timeline(
    timeline_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> RenderJobResponse:
    timeline = await _get_timeline(session, auth.membership.organization_id, timeline_id)
    storage = get_storage_backend()
    job = await create_and_run_render(
        session,
        storage,
        timeline=timeline,
        organization_id=auth.membership.organization_id,
        user_id=auth.user.id,
    )
    await session.commit()
    return _render_response(job)


@router.get("/projects/{project_id}/renders", response_model=PaginatedResponse[RenderJobResponse])
async def list_renders(
    project_id: UUID,
    page: int = 1,
    page_size: int = 20,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RenderJobResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(RenderJob)
        .where(RenderJob.project_id == project_id)
        .where(RenderJob.organization_id == auth.membership.organization_id)
        .where(RenderJob.deleted_at.is_(None))
    )
    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    items = (
        await session.execute(
            base.order_by(RenderJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return PaginatedResponse(
        items=[_render_response(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/renders/{render_id}", response_model=RenderJobResponse)
async def get_render(
    render_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> RenderJobResponse:
    job = (
        await session.execute(
            select(RenderJob)
            .where(RenderJob.id == render_id)
            .where(RenderJob.organization_id == auth.membership.organization_id)
            .where(RenderJob.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render job not found")
    return _render_response(job)


@router.get("/renders/{render_id}/file")
async def download_render_file(
    render_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> FileResponse:
    job = (
        await session.execute(
            select(RenderJob)
            .where(RenderJob.id == render_id)
            .where(RenderJob.organization_id == auth.membership.organization_id)
            .where(RenderJob.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if job is None or not job.output_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render output not found")
    try:
        output_path = resolve_path_under_root(Path(job.output_storage_key), Path(settings.render_output_path))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid render output path") from exc
    if not output_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render file missing on disk")
    return FileResponse(
        path=output_path,
        media_type="video/mp4",
        filename=job.output_filename or output_path.name,
    )
