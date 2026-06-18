from __future__ import annotations

import mimetypes
import uuid
from pathlib import PurePosixPath
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import media_probe as media_probe_module
from app.media_probe import MediaProbeResult
from app.models import Asset, AssetSegment, AssetStatus, AssetType, Project, ProjectStatus, ShotTask
from app.services.asset_analysis import SegmentDraft, analyze_asset_segments, infer_tags_from_filename
from app.services.asset_number import generate_asset_number
from app.storage.base import StorageBackend

VIDEO_CONTENT_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/webm",
    "video/x-matroska",
}
IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def _detect_asset_type(content_type: str, filename: str) -> AssetType:
    guessed, _ = mimetypes.guess_type(filename)
    normalized = (content_type or guessed or "").split(";", 1)[0].strip().lower()
    if normalized in VIDEO_CONTENT_TYPES or normalized.startswith("video/"):
        return AssetType.VIDEO
    if normalized in IMAGE_CONTENT_TYPES or normalized.startswith("image/"):
        return AssetType.IMAGE
    raise ValueError(f"Unsupported file type: {content_type or filename}")


def _storage_key(organization_id: UUID, project_id: UUID, filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower() or ".bin"
    return f"orgs/{organization_id}/projects/{project_id}/{uuid.uuid4()}{suffix}"


async def upload_project_asset(
    session: AsyncSession,
    storage: StorageBackend,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    filename: str,
    content_type: str,
    data: bytes,
    manual_tags: list[str],
    shot_task_id: UUID | None = None,
    probe_fn=None,
) -> Asset:
    probe = probe_fn or media_probe_module.probe_media
    asset_type = _detect_asset_type(content_type, filename)
    if shot_task_id is not None:
        shot_task = (
            await session.execute(
                select(ShotTask)
                .where(ShotTask.id == shot_task_id)
                .where(ShotTask.project_id == project.id)
                .where(ShotTask.organization_id == organization_id)
                .where(ShotTask.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if shot_task is None:
            raise ValueError("Shot task not found for this project")

    asset_number = await generate_asset_number(session, project)
    storage_key = _storage_key(organization_id, project.id, filename)
    await storage.save(storage_key, data, content_type)

    inferred_tags = infer_tags_from_filename(filename, asset_type)
    asset = Asset(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project.id,
        shot_task_id=shot_task_id,
        asset_number=asset_number,
        asset_type=asset_type,
        original_filename=filename,
        content_type=content_type,
        file_size_bytes=len(data),
        storage_key=storage_key,
        manual_tags=manual_tags,
        inferred_tags=inferred_tags,
        status=AssetStatus.ANALYZING,
    )
    session.add(asset)
    await session.flush()

    try:
        await _analyze_asset(session, storage, asset, project, probe_fn=probe)
    except Exception as exc:
        asset.status = AssetStatus.FAILED
        asset.error_message = str(exc)
        await session.flush()

    if project.status in {ProjectStatus.TEMPLATE, ProjectStatus.ASSETS} or project.current_step < 7:
        project.status = ProjectStatus.ASSETS
        project.current_step = max(project.current_step, 7)

    await session.flush()
    await session.refresh(asset, attribute_names=["segments"])
    return asset


async def reanalyze_asset(
    session: AsyncSession,
    storage: StorageBackend,
    asset: Asset,
    *,
    probe_fn=None,
) -> Asset:
    probe = probe_fn or media_probe_module.probe_media
    project = (
        await session.execute(
            select(Project)
            .where(Project.id == asset.project_id)
            .where(Project.organization_id == asset.organization_id)
            .where(Project.deleted_at.is_(None))
        )
    ).scalar_one()
    asset.status = AssetStatus.ANALYZING
    asset.error_message = None
    await session.flush()
    try:
        await _analyze_asset(session, storage, asset, project, probe_fn=probe)
    except Exception as exc:
        asset.status = AssetStatus.FAILED
        asset.error_message = str(exc)
    await session.flush()
    await session.refresh(asset, attribute_names=["segments"])
    return asset


async def _analyze_asset(
    session: AsyncSession,
    storage: StorageBackend,
    asset: Asset,
    project: Project,
    *,
    probe_fn=None,
) -> None:
    probe = probe_fn or media_probe_module.probe_media
    existing_segments = (
        await session.execute(select(AssetSegment).where(AssetSegment.asset_id == asset.id))
    ).scalars().all()
    for segment in existing_segments:
        await session.delete(segment)
    await session.flush()

    local_path = storage.resolve_local_path(asset.storage_key)
    if asset.asset_type == AssetType.VIDEO:
        result: MediaProbeResult = probe(local_path)
        asset.duration_seconds = result.duration
        asset.width = result.width
        asset.height = result.height
        asset.fps = result.fps
        asset.has_audio = result.has_audio
        asset.codec = result.codec
        asset.orientation = result.orientation
        asset.probe_result = result.raw
        duration = result.duration
        orientation = result.orientation
    else:
        asset.duration_seconds = None
        asset.width = None
        asset.height = None
        asset.fps = None
        asset.has_audio = False
        asset.codec = None
        asset.orientation = "LANDSCAPE"
        asset.probe_result = {"asset_type": "IMAGE"}
        duration = 0.0
        orientation = "LANDSCAPE"

    shot_tasks = (
        await session.execute(
            select(ShotTask)
            .where(ShotTask.project_id == project.id)
            .where(ShotTask.organization_id == asset.organization_id)
            .where(ShotTask.deleted_at.is_(None))
        )
    ).scalars().all()

    linked_shot_type = None
    if asset.shot_task_id is not None:
        linked = next((task for task in shot_tasks if task.id == asset.shot_task_id), None)
        if linked is not None:
            linked_shot_type = linked.shot_type

    if asset.asset_type == AssetType.VIDEO:
        drafts = analyze_asset_segments(
            duration=duration,
            orientation=orientation,
            inferred_tags=asset.inferred_tags,
            shot_tasks=shot_tasks,
            linked_shot_type=linked_shot_type,
        )
    else:
        shot_type = linked_shot_type or (shot_tasks[0].shot_type if shot_tasks else "PRODUCT_HERO")
        tags = list(dict.fromkeys([shot_type, *asset.inferred_tags, "IMAGE"]))
        drafts = [
            SegmentDraft(
                order=0,
                start=0.0,
                end=0.0,
                duration=0.0,
                shot_type=shot_type,
                tags=tags,
                quality_score=0.7,
            )
        ]

    for draft in drafts:
        session.add(
            AssetSegment(
                organization_id=asset.organization_id,
                created_by=asset.created_by,
                updated_by=asset.updated_by,
                asset_id=asset.id,
                order=draft.order,
                start=draft.start,
                end=draft.end,
                duration=draft.duration,
                shot_type=draft.shot_type,
                tags=draft.tags,
                quality_score=draft.quality_score,
            )
        )

    asset.status = AssetStatus.READY
    asset.error_message = None
