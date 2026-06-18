from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import (
    KeywordSource,
    Platform,
    Project,
    ProjectKeyword,
    ReferenceSourceType,
    ReferenceVideo,
    ReferenceVideoStatus,
    TrendSearchJob,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.trend import (
    KeywordCreate,
    KeywordGenerateResponse,
    KeywordResponse,
    KeywordUpdate,
    ManualReferenceRequest,
    ReferenceVideoResponse,
    ReferenceVideoUpdate,
    TrendSearchJobResponse,
    TrendSearchRequest,
)
from app.services.trend_search import run_trend_search_job
from app.trend.keywords import generate_project_keywords
from app.trend.scoring import score_reference
from app.trend.sources.youtube import extract_youtube_video_id, fetch_manual_youtube_video
from app.trend.types import SearchResult

router = APIRouter(tags=["trends"])


async def _get_project(session: AsyncSession, org_id: UUID, project_id: UUID) -> Project:
    project = (
        await session.execute(
            select(Project)
            .options(selectinload(Project.product))
            .where(Project.id == project_id)
            .where(Project.organization_id == org_id)
            .where(Project.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.get("/projects/{project_id}/keywords", response_model=PaginatedResponse[KeywordResponse])
async def list_keywords(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[KeywordResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(ProjectKeyword)
        .where(ProjectKeyword.project_id == project_id)
        .where(ProjectKeyword.organization_id == auth.membership.organization_id)
        .where(ProjectKeyword.deleted_at.is_(None))
    )
    total = int((await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one())
    result = await session.execute(base.order_by(ProjectKeyword.priority.desc(), ProjectKeyword.created_at.asc()))
    items = [KeywordResponse.model_validate(item) for item in result.scalars().all()]
    return PaginatedResponse(items=items, total=total, page=1, page_size=total or 1)


@router.post("/projects/{project_id}/keywords", response_model=KeywordResponse, status_code=status.HTTP_201_CREATED)
async def create_keyword(
    project_id: UUID,
    payload: KeywordCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> KeywordResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    keyword = ProjectKeyword(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        project_id=project.id,
        keyword=payload.keyword,
        language=payload.language or project.target_language,
        market=payload.market or project.target_market,
        category=payload.category,
        priority=payload.priority,
        source=KeywordSource.MANUAL,
        approved=payload.approved,
        locked=payload.locked,
        is_brand_term=payload.is_brand_term,
        is_competitor_term=payload.is_competitor_term,
    )
    session.add(keyword)
    await session.commit()
    await session.refresh(keyword)
    return KeywordResponse.model_validate(keyword)


@router.post("/projects/{project_id}/keywords/generate", response_model=KeywordGenerateResponse)
async def generate_keywords(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> KeywordGenerateResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    created = await generate_project_keywords(session, project)
    await session.commit()
    for item in created:
        await session.refresh(item)
    return KeywordGenerateResponse(
        created_count=len(created),
        keywords=[KeywordResponse.model_validate(item) for item in created],
    )


@router.patch("/keywords/{keyword_id}", response_model=KeywordResponse)
async def update_keyword(
    keyword_id: UUID,
    payload: KeywordUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> KeywordResponse:
    result = await session.execute(
        select(ProjectKeyword)
        .where(ProjectKeyword.id == keyword_id)
        .where(ProjectKeyword.organization_id == auth.membership.organization_id)
        .where(ProjectKeyword.deleted_at.is_(None))
    )
    keyword = result.scalar_one_or_none()
    if keyword is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Keyword not found")
    if keyword.locked and payload.keyword is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Keyword is locked")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(keyword, field, value)
    keyword.updated_by = auth.user.id
    await session.commit()
    await session.refresh(keyword)
    return KeywordResponse.model_validate(keyword)


@router.delete("/keywords/{keyword_id}", response_model=MessageResponse)
async def delete_keyword(
    keyword_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    result = await session.execute(
        select(ProjectKeyword)
        .where(ProjectKeyword.id == keyword_id)
        .where(ProjectKeyword.organization_id == auth.membership.organization_id)
        .where(ProjectKeyword.deleted_at.is_(None))
    )
    keyword = result.scalar_one_or_none()
    if keyword is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Keyword not found")
    if keyword.locked:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Keyword is locked")
    from datetime import UTC, datetime

    keyword.deleted_at = datetime.now(UTC)
    await session.commit()
    return MessageResponse(message="Keyword deleted")


@router.post("/projects/{project_id}/trend-search", response_model=TrendSearchJobResponse)
async def start_trend_search(
    project_id: UUID,
    payload: TrendSearchRequest,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TrendSearchJobResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    if payload.idempotency_key:
        existing = await session.execute(
            select(TrendSearchJob)
            .where(TrendSearchJob.project_id == project.id)
            .where(TrendSearchJob.idempotency_key == payload.idempotency_key)
            .where(TrendSearchJob.deleted_at.is_(None))
        )
        job = existing.scalar_one_or_none()
        if job:
            return TrendSearchJobResponse.model_validate(job)

    job = TrendSearchJob(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        project_id=project.id,
        platform=payload.platform,
        idempotency_key=payload.idempotency_key,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    job = await run_trend_search_job(session, job.id)
    return TrendSearchJobResponse.model_validate(job)


@router.get("/trend-search-jobs/{job_id}", response_model=TrendSearchJobResponse)
async def get_trend_search_job(
    job_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TrendSearchJobResponse:
    result = await session.execute(
        select(TrendSearchJob)
        .where(TrendSearchJob.id == job_id)
        .where(TrendSearchJob.organization_id == auth.membership.organization_id)
        .where(TrendSearchJob.deleted_at.is_(None))
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return TrendSearchJobResponse.model_validate(job)


@router.get("/projects/{project_id}/reference-videos", response_model=PaginatedResponse[ReferenceVideoResponse])
async def list_reference_videos(
    project_id: UUID,
    status_filter: ReferenceVideoStatus | None = Query(default=None, alias="status"),
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ReferenceVideoResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(ReferenceVideo)
        .where(ReferenceVideo.project_id == project_id)
        .where(ReferenceVideo.organization_id == auth.membership.organization_id)
        .where(ReferenceVideo.deleted_at.is_(None))
    )
    if status_filter:
        base = base.where(ReferenceVideo.status == status_filter)
    total = int((await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one())
    result = await session.execute(base.order_by(ReferenceVideo.trend_score.desc()))
    items = [ReferenceVideoResponse.model_validate(item) for item in result.scalars().all()]
    return PaginatedResponse(items=items, total=total, page=1, page_size=total or 1)


@router.post(
    "/projects/{project_id}/reference-videos/manual",
    response_model=ReferenceVideoResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_manual_reference(
    project_id: UUID,
    payload: ManualReferenceRequest,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ReferenceVideoResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    product = project.product
    video_id = extract_youtube_video_id(payload.source_url)
    if not video_id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Only YouTube URLs are supported in MVP")

    try:
        fetched = await fetch_manual_youtube_video(payload.source_url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    result = SearchResult(
        platform_video_id=video_id,
        source_url=payload.source_url,
        title=payload.title or fetched.title,
        description=fetched.description,
        channel_id=fetched.channel_id,
        channel_name=fetched.channel_name,
        published_at=fetched.published_at,
        duration_seconds=fetched.duration_seconds,
        thumbnail_url=fetched.thumbnail_url,
        view_count=payload.view_count if payload.view_count is not None else fetched.view_count,
        like_count=payload.like_count if payload.like_count is not None else fetched.like_count,
        comment_count=payload.comment_count if payload.comment_count is not None else fetched.comment_count,
        follower_count=fetched.follower_count,
        keyword_matches=fetched.keyword_matches,
    )
    keywords = (
        await session.execute(
            select(ProjectKeyword.keyword)
            .where(ProjectKeyword.project_id == project.id)
            .where(ProjectKeyword.approved.is_(True))
            .where(ProjectKeyword.deleted_at.is_(None))
        )
    ).scalars().all()
    scores = score_reference(result, project=project, product=product, keywords=list(keywords))

    video = ReferenceVideo(
        organization_id=auth.membership.organization_id,
        created_by=auth.user.id,
        updated_by=auth.user.id,
        project_id=project.id,
        platform=Platform.YOUTUBE,
        platform_video_id=video_id,
        source_type=ReferenceSourceType.MANUAL_URL,
        source_url=payload.source_url,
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
        follower_count=result.follower_count,
        keyword_matches=result.keyword_matches,
        market=project.target_market,
        language=project.target_language,
        manual_tags=payload.manual_tags,
        view_velocity=float(scores["view_velocity"]),  # type: ignore[arg-type]
        engagement_rate=float(scores["engagement_rate"]),  # type: ignore[arg-type]
        relevance_score=float(scores["relevance_score"]),  # type: ignore[arg-type]
        trend_score=float(scores["trend_score"]),  # type: ignore[arg-type]
        collection_tags=list(scores["collection_tags"]),  # type: ignore[arg-type]
        risk_flags=list(scores["risk_flags"]),  # type: ignore[arg-type]
    )
    session.add(video)
    await session.commit()
    await session.refresh(video)
    return ReferenceVideoResponse.model_validate(video)


@router.patch("/reference-videos/{video_id}", response_model=ReferenceVideoResponse)
async def update_reference_video(
    video_id: UUID,
    payload: ReferenceVideoUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ReferenceVideoResponse:
    result = await session.execute(
        select(ReferenceVideo)
        .where(ReferenceVideo.id == video_id)
        .where(ReferenceVideo.organization_id == auth.membership.organization_id)
        .where(ReferenceVideo.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference video not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(video, field, value)
    video.updated_by = auth.user.id
    await session.commit()
    await session.refresh(video)
    return ReferenceVideoResponse.model_validate(video)
