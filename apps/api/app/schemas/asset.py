from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import AssetStatus, AssetType
from app.schemas.common import APIModel


class AssetSegmentResponse(APIModel):
    id: UUID
    order: int
    start: float
    end: float
    duration: float
    shot_type: str
    tags: list[str]
    quality_score: float


class AssetResponse(APIModel):
    id: UUID
    project_id: UUID
    shot_task_id: UUID | None
    asset_number: str
    asset_type: AssetType
    original_filename: str
    content_type: str
    file_size_bytes: int
    storage_key: str
    duration_seconds: float | None
    width: int | None
    height: int | None
    fps: float | None
    has_audio: bool
    codec: str | None
    orientation: str
    manual_tags: list[str]
    inferred_tags: list[str]
    status: AssetStatus
    error_message: str | None
    segments: list[AssetSegmentResponse] = Field(default_factory=list)
    created_at: datetime


class AssetUpdate(APIModel):
    manual_tags: list[str] | None = None
    shot_task_id: UUID | None = None
