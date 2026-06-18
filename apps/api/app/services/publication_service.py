from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    PerformanceSnapshot,
    Project,
    PublicationRecord,
    PublicationStatus,
    Timeline,
    VideoVersion,
    VideoVersionStatus,
)
from app.services.performance_metrics import compute_engagement_rate


async def create_publication_record(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    video_version_id: UUID,
    platform: str,
    published_url: str,
    published_at: datetime | None = None,
    status: PublicationStatus = PublicationStatus.LIVE,
    notes: str | None = None,
) -> PublicationRecord:
    version = (
        await session.execute(
            select(VideoVersion)
            .where(VideoVersion.id == video_version_id)
            .where(VideoVersion.project_id == project.id)
            .where(VideoVersion.organization_id == organization_id)
            .where(VideoVersion.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if version is None:
        raise ValueError("Video version not found")
    if version.status != VideoVersionStatus.EXPORTED:
        raise ValueError("Only exported video versions can be published to platforms")

    timeline = (
        await session.execute(select(Timeline).where(Timeline.id == version.timeline_id))
    ).scalar_one()

    publication = PublicationRecord(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project.id,
        video_version_id=version.id,
        template_id=timeline.template_id,
        platform=platform,
        published_url=published_url,
        published_at=published_at or datetime.now(UTC),
        status=status,
        notes=notes,
    )
    session.add(publication)
    project.current_step = max(project.current_step, 11)
    await session.flush()
    return publication


async def add_performance_snapshot(
    session: AsyncSession,
    *,
    publication: PublicationRecord,
    organization_id: UUID,
    user_id: UUID,
    views: int,
    likes: int,
    comments: int,
    shares: int,
    link_clicks: int = 0,
    conversions: int = 0,
    completion_rate: float = 0.0,
) -> PerformanceSnapshot:
    engagement_rate = compute_engagement_rate(
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
    )
    snapshot = PerformanceSnapshot(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        publication_id=publication.id,
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
        link_clicks=link_clicks,
        conversions=conversions,
        completion_rate=max(0.0, min(completion_rate, 1.0)),
        engagement_rate=engagement_rate,
    )
    session.add(snapshot)
    await session.flush()
    return snapshot


async def get_latest_snapshots(
    session: AsyncSession,
    publications: list[PublicationRecord],
) -> list[PerformanceSnapshot]:
    latest: list[PerformanceSnapshot] = []
    for publication in publications:
        loaded = (
            await session.execute(
                select(PublicationRecord)
                .options(selectinload(PublicationRecord.performance_snapshots))
                .where(PublicationRecord.id == publication.id)
            )
        ).scalar_one()
        if loaded.performance_snapshots:
            latest.append(max(loaded.performance_snapshots, key=lambda item: item.captured_at))
    return latest
