from __future__ import annotations

import uuid
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.media.render import RenderClip, RenderPlan, RenderTarget, render_plan
from app.models import Asset, AssetType, JobStatus, Project, RenderJob, Timeline
from app.storage.base import StorageBackend


def _render_target_from_timeline(timeline: Timeline) -> RenderTarget:
    template = timeline.template
    width = template.width if template else 1080
    height = template.height if template else 1920
    fps = template.fps if template else 30
    return RenderTarget(width=width, height=height, fps=fps)


def _build_render_plan(
    timeline: Timeline,
    storage: StorageBackend,
    segment_assets: dict[UUID, Asset],
) -> RenderPlan:
    clips: list[RenderClip] = []
    for segment in sorted(timeline.segments, key=lambda item: item.order):
        if segment.asset_id is None:
            continue
        asset = segment_assets[segment.asset_id]
        if asset.asset_type == AssetType.IMAGE:
            # Image stills are not supported by the ffmpeg concat demuxer; skip safely.
            continue
        source_path = storage.resolve_local_path(asset.storage_key)
        clips.append(
            RenderClip(
                source=source_path,
                start=segment.source_start,
                end=segment.source_end,
            )
        )
    return RenderPlan(clips=clips)


async def execute_render_job(
    session: AsyncSession,
    storage: StorageBackend,
    *,
    render_job: RenderJob,
    timeline: Timeline,
    run_command=None,
) -> RenderJob:
    render_job.status = JobStatus.RUNNING
    render_job.stage = "building_plan"
    await session.flush()

    asset_ids = {segment.asset_id for segment in timeline.segments if segment.asset_id is not None}
    assets = (
        await session.execute(select(Asset).where(Asset.id.in_(asset_ids)))
    ).scalars().all()
    segment_assets = {asset.id: asset for asset in assets}

    plan = _build_render_plan(timeline, storage, segment_assets)
    if not plan.clips:
        render_job.status = JobStatus.FAILED
        render_job.error_message = "Timeline has no renderable clips"
        await session.flush()
        return render_job

    target = _render_target_from_timeline(timeline)
    output_root = Path(settings.render_output_path)
    output_root.mkdir(parents=True, exist_ok=True)
    output_filename = f"render-{render_job.id}.mp4"
    output_key = f"orgs/{render_job.organization_id}/projects/{render_job.project_id}/{uuid.uuid4()}.mp4"
    output_path = output_root / output_key.replace("/", "_")

    watermark = settings.render_watermark_text if settings.render_watermark_enabled else None
    render_job.stage = "ffmpeg_render"
    await session.flush()

    try:
        render_plan(
            plan,
            work_dir=output_root / f"work-{render_job.id}",
            output_file=output_path,
            target=target,
            watermark_text=watermark,
            run_command=run_command,
        )
    except Exception as exc:
        render_job.status = JobStatus.FAILED
        render_job.error_message = str(exc)
        render_job.stage = "failed"
        await session.flush()
        return render_job

    render_job.status = JobStatus.SUCCEEDED
    render_job.output_storage_key = str(output_path)
    render_job.output_filename = output_filename
    render_job.width = target.width
    render_job.height = target.height
    render_job.fps = target.fps
    render_job.duration_seconds = plan.duration
    render_job.file_size_bytes = output_path.stat().st_size
    render_job.watermark_applied = watermark is not None
    render_job.stage = "completed"
    render_job.error_message = None
    await session.flush()
    return render_job


async def create_and_run_render(
    session: AsyncSession,
    storage: StorageBackend,
    *,
    timeline: Timeline,
    organization_id: UUID,
    user_id: UUID,
    run_command=None,
) -> RenderJob:
    timeline_loaded = (
        await session.execute(
            select(Timeline)
            .options(selectinload(Timeline.template), selectinload(Timeline.segments))
            .where(Timeline.id == timeline.id)
        )
    ).scalar_one()
    template = timeline_loaded.template

    render_job = RenderJob(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=timeline_loaded.project_id,
        timeline_id=timeline_loaded.id,
        status=JobStatus.QUEUED,
        width=template.width if template else 1080,
        height=template.height if template else 1920,
        fps=template.fps if template else 30,
    )
    session.add(render_job)
    await session.flush()

    render_job = await execute_render_job(
        session,
        storage,
        render_job=render_job,
        timeline=timeline_loaded,
        run_command=run_command,
    )

    if render_job.status == JobStatus.SUCCEEDED:
        project_model = (
            await session.execute(select(Project).where(Project.id == timeline_loaded.project_id))
        ).scalar_one()
        project_model.current_step = max(project_model.current_step, 10)
        await session.flush()

    return render_job
