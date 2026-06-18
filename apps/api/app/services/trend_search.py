from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    JobStatus,
    Platform,
    Product,
    Project,
    ProjectKeyword,
    ProjectStatus,
    ReferenceSourceType,
    ReferenceVideo,
    TrendSearchJob,
)
from app.trend.keywords import build_search_input
from app.trend.scoring import score_reference
from app.trend.sources.youtube import YouTubeSource
from app.trend.types import SearchResult


class FakeYouTubeSource(YouTubeSource):
    async def search_videos(self, input):  # type: ignore[override]
        keyword = input.keywords[0] if input.keywords else "label printer"
        return [
            SearchResult(
                platform_video_id="demo-video-1",
                source_url="https://www.youtube.com/watch?v=demo-video-1",
                title=f"{keyword} organization demo",
                description="Portable label printer for home organization and pantry labels.",
                channel_id="channel-1",
                channel_name="Label Tips",
                published_at=None,
                duration_seconds=28,
                thumbnail_url="https://i.ytimg.com/vi/demo-video-1/hqdefault.jpg",
                view_count=120_000,
                like_count=4_500,
                comment_count=320,
                follower_count=25_000,
                keyword_matches=[keyword],
            ),
            SearchResult(
                platform_video_id="demo-video-2",
                source_url="https://www.youtube.com/watch?v=demo-video-2",
                title="Random cooking video",
                description="Kitchen recipe without label printer.",
                channel_id="channel-2",
                channel_name="Cooking Daily",
                published_at=None,
                duration_seconds=60,
                thumbnail_url=None,
                view_count=900_000,
                like_count=2_000,
                comment_count=100,
                follower_count=500_000,
                keyword_matches=[],
            ),
        ]


def get_youtube_source() -> YouTubeSource:
    source = YouTubeSource()
    if source.api_key:
        return source
    return FakeYouTubeSource()


async def run_trend_search_job(session: AsyncSession, job_id: UUID) -> TrendSearchJob:
    job = (
        await session.execute(select(TrendSearchJob).where(TrendSearchJob.id == job_id))
    ).scalar_one()
    project = (
        await session.execute(select(Project).where(Project.id == job.project_id))
    ).scalar_one()
    product = (
        await session.execute(select(Product).where(Product.id == project.product_id))
    ).scalar_one()
    keywords = (
        await session.execute(
            select(ProjectKeyword)
            .where(ProjectKeyword.project_id == project.id)
            .where(ProjectKeyword.approved.is_(True))
            .where(ProjectKeyword.deleted_at.is_(None))
        )
    ).scalars().all()

    job.status = JobStatus.RUNNING
    job.stage = "searching"
    job.progress_percent = 10
    await session.commit()

    try:
        source = get_youtube_source()
        search_input = build_search_input(project, keywords)
        results = await source.search_videos(search_input)

        job.stage = "scoring"
        job.progress_percent = 60
        await session.commit()

        saved = 0
        for result in results:
            existing = await session.execute(
                select(ReferenceVideo)
                .where(ReferenceVideo.project_id == project.id)
                .where(ReferenceVideo.platform == Platform.YOUTUBE)
                .where(ReferenceVideo.platform_video_id == result.platform_video_id)
                .where(ReferenceVideo.deleted_at.is_(None))
            )
            if existing.scalar_one_or_none():
                continue

            scores = score_reference(
                result,
                project=project,
                product=product,
                keywords=[kw.keyword for kw in keywords],
            )
            if scores.get("risk_flags") and "LOW_DEVICE_RELEVANCE" in scores["risk_flags"] and scores["trend_score"] < 0.35:  # type: ignore[operator]
                continue

            video = ReferenceVideo(
                organization_id=project.organization_id,
                project_id=project.id,
                platform=Platform.YOUTUBE,
                platform_video_id=result.platform_video_id,
                source_type=ReferenceSourceType.YOUTUBE_SEARCH,
                source_url=result.source_url,
                title=result.title,
                description=result.description,
                channel_id=result.channel_id,
                channel_name=result.channel_name,
                published_at=result.published_at,
                duration_seconds=result.duration_seconds,
                thumbnail_url=result.thumbnail_url,
                view_count=result.view_count,
                like_count=result.like_count,
                comment_count=result.comment_count,
                share_count=result.share_count,
                follower_count=result.follower_count,
                keyword_matches=result.keyword_matches,
                market=project.target_market,
                language=project.target_language,
                view_velocity=float(scores["view_velocity"]),  # type: ignore[arg-type]
                engagement_rate=float(scores["engagement_rate"]),  # type: ignore[arg-type]
                relevance_score=float(scores["relevance_score"]),  # type: ignore[arg-type]
                trend_score=float(scores["trend_score"]),  # type: ignore[arg-type]
                collection_tags=list(scores["collection_tags"]),  # type: ignore[arg-type]
                risk_flags=list(scores["risk_flags"]),  # type: ignore[arg-type]
            )
            session.add(video)
            saved += 1

        project.current_step = max(project.current_step, 2)
        if project.status == ProjectStatus.DRAFT:
            project.status = ProjectStatus.TREND_SEARCH

        job.status = JobStatus.SUCCEEDED
        job.stage = "completed"
        job.progress_percent = 100
        job.result_count = saved
        job.error_message = None
        await session.commit()
        await session.refresh(job)
        return job
    except Exception as exc:  # noqa: BLE001
        job.status = JobStatus.FAILED
        job.stage = "failed"
        job.error_message = str(exc)
        await session.commit()
        await session.refresh(job)
        return job
