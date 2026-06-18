from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import (
    JobStatus,
    KeywordCategory,
    KeywordSource,
    Platform,
    ReferenceSourceType,
    ReferenceVideoStatus,
)
from app.schemas.common import APIModel


class KeywordCreate(APIModel):
    keyword: str = Field(min_length=1, max_length=256)
    language: str | None = None
    market: str | None = None
    category: KeywordCategory = KeywordCategory.PRODUCT
    priority: int = Field(default=50, ge=1, le=100)
    approved: bool = True
    locked: bool = False
    is_brand_term: bool = False
    is_competitor_term: bool = False


class KeywordUpdate(APIModel):
    keyword: str | None = Field(default=None, max_length=256)
    priority: int | None = Field(default=None, ge=1, le=100)
    approved: bool | None = None
    locked: bool | None = None
    is_brand_term: bool | None = None
    is_competitor_term: bool | None = None


class KeywordResponse(APIModel):
    id: UUID
    project_id: UUID
    keyword: str
    language: str
    market: str
    category: KeywordCategory
    priority: int
    source: KeywordSource
    approved: bool
    locked: bool
    is_brand_term: bool
    is_competitor_term: bool
    created_at: datetime


class KeywordGenerateResponse(APIModel):
    created_count: int
    keywords: list[KeywordResponse]


class TrendSearchRequest(APIModel):
    platform: Platform = Platform.YOUTUBE
    idempotency_key: str | None = None


class TrendSearchJobResponse(APIModel):
    id: UUID
    project_id: UUID
    platform: Platform
    status: JobStatus
    progress_percent: int
    stage: str | None
    error_message: str | None
    result_count: int
    created_at: datetime
    updated_at: datetime


class ManualReferenceRequest(APIModel):
    source_url: str = Field(min_length=8, max_length=512)
    title: str | None = None
    view_count: int | None = Field(default=None, ge=0)
    like_count: int | None = Field(default=None, ge=0)
    comment_count: int | None = Field(default=None, ge=0)
    manual_tags: list[str] = Field(default_factory=list)


class ReferenceVideoUpdate(APIModel):
    status: ReferenceVideoStatus | None = None
    manual_tags: list[str] | None = None


class ReferenceVideoResponse(APIModel):
    id: UUID
    project_id: UUID
    platform: Platform
    platform_video_id: str
    source_type: ReferenceSourceType
    source_url: str
    title: str
    description: str | None
    channel_id: str | None
    channel_name: str | None
    published_at: datetime | None
    duration_seconds: int | None
    thumbnail_url: str | None
    view_count: int
    like_count: int
    comment_count: int
    share_count: int
    follower_count: int
    keyword_matches: list[str]
    market: str
    language: str
    manual_tags: list[str]
    status: ReferenceVideoStatus
    view_velocity: float
    engagement_rate: float
    relevance_score: float
    trend_score: float
    collection_tags: list[str]
    risk_flags: list[str]
    captured_at: datetime
