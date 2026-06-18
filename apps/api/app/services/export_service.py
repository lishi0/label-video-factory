from __future__ import annotations

import json
import shutil
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import ExportPackage, JobStatus, Project, ProjectStatus, Timeline, VideoVersion, VideoVersionStatus
from app.services.srt import build_srt_from_timeline_segments

EXPORT_FORMATS = ("MP4", "SRT", "METADATA_JSON")


async def create_export_package(
    session: AsyncSession,
    *,
    video_version: VideoVersion,
    organization_id: UUID,
    user_id: UUID,
) -> ExportPackage:
    if video_version.status != VideoVersionStatus.APPROVED:
        raise ValueError("Only approved video versions can be exported")

    export_package = ExportPackage(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        video_version_id=video_version.id,
        status=JobStatus.RUNNING,
        formats=list(EXPORT_FORMATS),
    )
    session.add(export_package)
    await session.flush()

    try:
        manifest = await _build_export_files(session, video_version=video_version, export_package_id=export_package.id)
        export_package.manifest = manifest
        export_package.status = JobStatus.SUCCEEDED
        export_package.error_message = None

        video_version.status = VideoVersionStatus.EXPORTED
        video_version.updated_by = user_id

        project = (
            await session.execute(select(Project).where(Project.id == video_version.project_id))
        ).scalar_one()
        project.status = ProjectStatus.EXPORTED
        project.current_step = max(project.current_step, 10)
    except Exception as exc:
        export_package.status = JobStatus.FAILED
        export_package.error_message = str(exc)

    await session.flush()
    return export_package


async def _build_export_files(
    session: AsyncSession,
    *,
    video_version: VideoVersion,
    export_package_id: UUID,
) -> dict[str, str]:
    root = Path(settings.export_output_path)
    bundle_dir = root / str(video_version.project_id) / str(export_package_id)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    source_mp4 = Path(video_version.storage_key)
    if not source_mp4.exists():
        raise FileNotFoundError(f"Video file not found: {source_mp4}")

    mp4_path = bundle_dir / f"{video_version.version_code}.mp4"
    shutil.copy2(source_mp4, mp4_path)

    timeline = (
        await session.execute(
            select(Timeline)
            .options(selectinload(Timeline.segments))
            .where(Timeline.id == video_version.timeline_id)
        )
    ).scalar_one()
    srt_content = build_srt_from_timeline_segments(timeline.segments)
    srt_path = bundle_dir / f"{video_version.version_code}.srt"
    srt_path.write_text(srt_content, encoding="utf-8")

    metadata = {
        "version_code": video_version.version_code,
        "project_id": str(video_version.project_id),
        "platform": video_version.platform,
        "aspect_ratio": video_version.aspect_ratio,
        "duration_seconds": video_version.duration_seconds,
        "width": video_version.width,
        "height": video_version.height,
        "fps": video_version.fps,
        "has_watermark": video_version.has_watermark,
        "formats": list(EXPORT_FORMATS),
    }
    metadata_path = bundle_dir / f"{video_version.version_code}.metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "MP4": str(mp4_path),
        "SRT": str(srt_path),
        "METADATA_JSON": str(metadata_path),
    }
