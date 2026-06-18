from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field, HttpUrl

from app.models import InsightType, MetricSource, PublicationStatus
from app.schemas.common import APIModel


class PublicationCreate(APIModel):
    video_version_id: UUID
    platform: str = Field(min_length=1, max_length=32)
    published_url: HttpUrl
    published_at: datetime | None = None
    status: PublicationStatus = PublicationStatus.LIVE
    notes: str | None = Field(default=None, max_length=2000)


class PerformanceSnapshotCreate(APIModel):
    views: int = Field(ge=0)
    likes: int = Field(ge=0)
    comments: int = Field(ge=0)
    shares: int = Field(ge=0)
    link_clicks: int = Field(default=0, ge=0)
    conversions: int = Field(default=0, ge=0)
    completion_rate: float = Field(default=0.0, ge=0.0, le=1.0)


class PerformanceSnapshotResponse(APIModel):
    id: UUID
    publication_id: UUID
    captured_at: datetime
    views: int
    likes: int
    comments: int
    shares: int
    link_clicks: int
    conversions: int
    completion_rate: float
    engagement_rate: float
    source: MetricSource
    created_at: datetime


class PublicationResponse(APIModel):
    id: UUID
    project_id: UUID
    video_version_id: UUID
    template_id: UUID
    platform: str
    published_url: str
    published_at: datetime
    status: PublicationStatus
    notes: str | None
    latest_metrics: PerformanceSnapshotResponse | None = None
    created_at: datetime


class TemplateInsightResponse(APIModel):
    id: UUID
    project_id: UUID
    template_id: UUID
    insight_type: InsightType
    title: str
    recommendation: str
    confidence_score: float
    metrics_snapshot: dict
    publication_ids: list[str]
    created_at: datetime


class AnalyticsSummaryResponse(APIModel):
    publication_count: int
    total_views: int
    avg_engagement_rate: float
    avg_completion_rate: float
    avg_click_rate: float
    insight_count: int
