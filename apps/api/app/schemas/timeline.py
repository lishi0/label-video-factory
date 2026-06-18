from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import JobStatus, TimelineStatus
from app.schemas.common import APIModel


class TimelineSegmentResponse(APIModel):
    id: UUID
    order: int
    template_segment_id: str
    purpose: str
    target_duration: float
    asset_id: UUID | None
    asset_segment_id: UUID | None
    source_start: float
    source_end: float
    output_duration: float
    subtitle_text: str | None
    match_score: float
    match_reason: str | None
    warnings: list[str]


class TimelineResponse(APIModel):
    id: UUID
    project_id: UUID
    template_id: UUID
    version: int
    status: TimelineStatus
    total_duration: float
    average_match_score: float
    warnings: list[str]
    segments: list[TimelineSegmentResponse] = Field(default_factory=list)
    created_at: datetime


class TimelineGenerateRequest(APIModel):
    template_id: UUID | None = None


class RenderJobResponse(APIModel):
    id: UUID
    project_id: UUID
    timeline_id: UUID
    status: JobStatus
    output_storage_key: str | None
    output_filename: str | None
    width: int
    height: int
    fps: int
    duration_seconds: float | None
    file_size_bytes: int | None
    watermark_applied: bool
    stage: str | None
    error_message: str | None
    created_at: datetime
