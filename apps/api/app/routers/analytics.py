from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import PerformanceSnapshot, Project, PublicationRecord, TemplateInsight
from app.schemas.analytics import (
    AnalyticsSummaryResponse,
    PerformanceSnapshotCreate,
    PerformanceSnapshotResponse,
    PublicationCreate,
    PublicationResponse,
    TemplateInsightResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.insight_generation import generate_template_insights
from app.services.publication_service import add_performance_snapshot, create_publication_record

router = APIRouter(tags=["analytics"])


def _metrics_response(snapshot: PerformanceSnapshot) -> PerformanceSnapshotResponse:
    return PerformanceSnapshotResponse(
        id=snapshot.id,
        publication_id=snapshot.publication_id,
        captured_at=snapshot.captured_at,
        views=snapshot.views,
        likes=snapshot.likes,
        comments=snapshot.comments,
        shares=snapshot.shares,
        link_clicks=snapshot.link_clicks,
        conversions=snapshot.conversions,
        completion_rate=snapshot.completion_rate,
        engagement_rate=snapshot.engagement_rate,
        source=snapshot.source,
        created_at=snapshot.created_at,
    )


def _latest_snapshot(publication: PublicationRecord) -> PerformanceSnapshot | None:
    if not publication.performance_snapshots:
        return None
    return max(publication.performance_snapshots, key=lambda item: item.captured_at)


def _publication_response(publication: PublicationRecord) -> PublicationResponse:
    latest = _latest_snapshot(publication)
    return PublicationResponse(
        id=publication.id,
        project_id=publication.project_id,
        video_version_id=publication.video_version_id,
        template_id=publication.template_id,
        platform=publication.platform,
        published_url=publication.published_url,
        published_at=publication.published_at,
        status=publication.status,
        notes=publication.notes,
        latest_metrics=_metrics_response(latest) if latest else None,
        created_at=publication.created_at,
    )


def _insight_response(insight: TemplateInsight) -> TemplateInsightResponse:
    return TemplateInsightResponse(
        id=insight.id,
        project_id=insight.project_id,
        template_id=insight.template_id,
        insight_type=insight.insight_type,
        title=insight.title,
        recommendation=insight.recommendation,
        confidence_score=insight.confidence_score,
        metrics_snapshot=insight.metrics_snapshot,
        publication_ids=insight.publication_ids,
        created_at=insight.created_at,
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


async def _get_publication(session: AsyncSession, org_id: UUID, publication_id: UUID) -> PublicationRecord:
    publication = (
        await session.execute(
            select(PublicationRecord)
            .options(selectinload(PublicationRecord.performance_snapshots))
            .where(PublicationRecord.id == publication_id)
            .where(PublicationRecord.organization_id == org_id)
            .where(PublicationRecord.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if publication is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Publication not found")
    return publication


@router.post("/projects/{project_id}/publications", response_model=PublicationResponse, status_code=status.HTTP_201_CREATED)
async def create_publication(
    project_id: UUID,
    payload: PublicationCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PublicationResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    try:
        publication = await create_publication_record(
            session,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
            video_version_id=payload.video_version_id,
            platform=payload.platform,
            published_url=str(payload.published_url),
            published_at=payload.published_at,
            status=payload.status,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    publication = await _get_publication(session, auth.membership.organization_id, publication.id)
    return _publication_response(publication)


@router.get("/projects/{project_id}/publications", response_model=PaginatedResponse[PublicationResponse])
async def list_publications(
    project_id: UUID,
    page: int = 1,
    page_size: int = 20,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PublicationResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(PublicationRecord)
        .options(selectinload(PublicationRecord.performance_snapshots))
        .where(PublicationRecord.project_id == project_id)
        .where(PublicationRecord.organization_id == auth.membership.organization_id)
        .where(PublicationRecord.deleted_at.is_(None))
    )
    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
    items = (
        await session.execute(
            base.order_by(PublicationRecord.published_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return PaginatedResponse(
        items=[_publication_response(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/publications/{publication_id}/metrics",
    response_model=PerformanceSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_metrics(
    publication_id: UUID,
    payload: PerformanceSnapshotCreate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PerformanceSnapshotResponse:
    publication = await _get_publication(session, auth.membership.organization_id, publication_id)
    snapshot = await add_performance_snapshot(
        session,
        publication=publication,
        organization_id=auth.membership.organization_id,
        user_id=auth.user.id,
        views=payload.views,
        likes=payload.likes,
        comments=payload.comments,
        shares=payload.shares,
        link_clicks=payload.link_clicks,
        conversions=payload.conversions,
        completion_rate=payload.completion_rate,
    )
    await session.commit()
    return _metrics_response(snapshot)


@router.get("/projects/{project_id}/analytics/summary", response_model=AnalyticsSummaryResponse)
async def analytics_summary(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> AnalyticsSummaryResponse:
    await _get_project(session, auth.membership.organization_id, project_id)
    publications = (
        await session.execute(
            select(PublicationRecord)
            .options(selectinload(PublicationRecord.performance_snapshots))
            .where(PublicationRecord.project_id == project_id)
            .where(PublicationRecord.organization_id == auth.membership.organization_id)
            .where(PublicationRecord.deleted_at.is_(None))
        )
    ).scalars().all()

    snapshots = [_latest_snapshot(pub) for pub in publications]
    snapshots = [snap for snap in snapshots if snap is not None]
    total_views = sum(snap.views for snap in snapshots)
    avg_engagement = sum(snap.engagement_rate for snap in snapshots) / len(snapshots) if snapshots else 0.0
    avg_completion = sum(snap.completion_rate for snap in snapshots) / len(snapshots) if snapshots else 0.0
    total_clicks = sum(snap.link_clicks for snap in snapshots)
    avg_click_rate = total_clicks / total_views if total_views else 0.0

    insight_count = (
        await session.execute(
            select(func.count())
            .select_from(TemplateInsight)
            .where(TemplateInsight.project_id == project_id)
            .where(TemplateInsight.organization_id == auth.membership.organization_id)
            .where(TemplateInsight.deleted_at.is_(None))
        )
    ).scalar_one()

    return AnalyticsSummaryResponse(
        publication_count=len(publications),
        total_views=total_views,
        avg_engagement_rate=round(avg_engagement, 4),
        avg_completion_rate=round(avg_completion, 4),
        avg_click_rate=round(avg_click_rate, 4),
        insight_count=int(insight_count),
    )


@router.post("/projects/{project_id}/analytics/insights/generate", response_model=PaginatedResponse[TemplateInsightResponse])
async def generate_insights(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TemplateInsightResponse]:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    try:
        insights = await generate_template_insights(
            session,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await session.commit()
    items = [_insight_response(insight) for insight in insights]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)


@router.get("/projects/{project_id}/analytics/insights", response_model=PaginatedResponse[TemplateInsightResponse])
async def list_insights(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TemplateInsightResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    base = (
        select(TemplateInsight)
        .where(TemplateInsight.project_id == project_id)
        .where(TemplateInsight.organization_id == auth.membership.organization_id)
        .where(TemplateInsight.deleted_at.is_(None))
        .order_by(TemplateInsight.confidence_score.desc())
    )
    items = (await session.execute(base)).scalars().all()
    return PaginatedResponse(
        items=[_insight_response(item) for item in items],
        total=len(items),
        page=1,
        page_size=len(items) or 1,
    )
