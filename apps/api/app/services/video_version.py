from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    JobStatus,
    Project,
    ProjectStatus,
    RenderJob,
    Template,
    Timeline,
    VideoVersion,
    VideoVersionStatus,
)


async def generate_version_code(session: AsyncSession, project: Project) -> tuple[int, str]:
    result = await session.execute(
        select(func.count())
        .select_from(VideoVersion)
        .where(VideoVersion.project_id == project.id)
        .where(VideoVersion.organization_id == project.organization_id)
    )
    version_number = int(result.scalar_one()) + 1
    version_code = f"{project.project_number}-V{version_number:03d}"
    return version_number, version_code


async def publish_render_as_video_version(
    session: AsyncSession,
    *,
    render_job: RenderJob,
    organization_id: UUID,
    user_id: UUID,
) -> VideoVersion:
    if render_job.status != JobStatus.SUCCEEDED:
        raise ValueError("Only succeeded render jobs can be published")
    if not render_job.output_storage_key:
        raise ValueError("Render output is missing")

    existing = (
        await session.execute(
            select(VideoVersion).where(VideoVersion.render_job_id == render_job.id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ValueError("Render job already published as a video version")

    project = (
        await session.execute(
            select(Project).where(Project.id == render_job.project_id).where(Project.organization_id == organization_id)
        )
    ).scalar_one()

    timeline = (
        await session.execute(
            select(Timeline)
            .options(selectinload(Timeline.template))
            .where(Timeline.id == render_job.timeline_id)
        )
    ).scalar_one()
    template: Template | None = timeline.template
    version_number, version_code = await generate_version_code(session, project)

    video_version = VideoVersion(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project.id,
        render_job_id=render_job.id,
        timeline_id=render_job.timeline_id,
        version_number=version_number,
        version_code=version_code,
        status=VideoVersionStatus.DRAFT,
        platform=template.platform if template else "TIKTOK",
        aspect_ratio=template.aspect_ratio if template else "9:16",
        storage_key=render_job.output_storage_key,
        duration_seconds=render_job.duration_seconds,
        file_size_bytes=render_job.file_size_bytes,
        width=render_job.width,
        height=render_job.height,
        fps=render_job.fps,
        has_watermark=render_job.watermark_applied,
    )
    session.add(video_version)
    project.status = ProjectStatus.REVIEW
    project.current_step = max(project.current_step, 9)
    await session.flush()
    return video_version


async def submit_video_version_for_review(
    session: AsyncSession,
    video_version: VideoVersion,
    *,
    user_id: UUID,
) -> VideoVersion:
    if video_version.status not in {VideoVersionStatus.DRAFT, VideoVersionStatus.REJECTED}:
        raise ValueError("Only draft or rejected versions can be submitted for review")
    video_version.status = VideoVersionStatus.IN_REVIEW
    video_version.rejection_reason = None
    video_version.updated_by = user_id
    await session.flush()
    return video_version


async def approve_video_version(
    session: AsyncSession,
    video_version: VideoVersion,
    *,
    user_id: UUID,
) -> VideoVersion:
    if video_version.status != VideoVersionStatus.IN_REVIEW:
        raise ValueError("Only versions in review can be approved")
    video_version.status = VideoVersionStatus.APPROVED
    video_version.approved_by = user_id
    video_version.approved_at = datetime.now(UTC)
    video_version.rejection_reason = None
    video_version.updated_by = user_id
    await session.flush()
    return video_version


async def reject_video_version(
    session: AsyncSession,
    video_version: VideoVersion,
    *,
    user_id: UUID,
    reason: str,
) -> VideoVersion:
    if video_version.status != VideoVersionStatus.IN_REVIEW:
        raise ValueError("Only versions in review can be rejected")
    video_version.status = VideoVersionStatus.REJECTED
    video_version.rejection_reason = reason
    video_version.approved_by = None
    video_version.approved_at = None
    video_version.updated_by = user_id
    await session.flush()
    return video_version
