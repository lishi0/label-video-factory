from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import CommentSeverity, JobStatus, VideoVersionStatus
from app.schemas.common import APIModel


class ReviewCommentCreate(APIModel):
    timestamp_seconds: float = Field(ge=0)
    body: str = Field(min_length=1, max_length=2000)
    severity: CommentSeverity = CommentSeverity.INFO


class ReviewCommentUpdate(APIModel):
    resolved: bool | None = None
    body: str | None = Field(default=None, max_length=2000)


class ReviewCommentResponse(APIModel):
    id: UUID
    video_version_id: UUID
    author_user_id: UUID
    timestamp_seconds: float
    body: str
    severity: CommentSeverity
    resolved: bool
    created_at: datetime


class VideoVersionResponse(APIModel):
    id: UUID
    project_id: UUID
    render_job_id: UUID
    timeline_id: UUID
    version_number: int
    version_code: str
    status: VideoVersionStatus
    platform: str
    aspect_ratio: str
    storage_key: str
    duration_seconds: float | None
    file_size_bytes: int | None
    width: int
    height: int
    fps: int
    has_watermark: bool
    approved_by: UUID | None
    approved_at: datetime | None
    rejection_reason: str | None
    comments: list[ReviewCommentResponse] = Field(default_factory=list)
    created_at: datetime


class VideoVersionRejectRequest(APIModel):
    reason: str = Field(min_length=1, max_length=2000)


class ExportPackageResponse(APIModel):
    id: UUID
    video_version_id: UUID
    status: JobStatus
    formats: list[str]
    manifest: dict[str, str]
    error_message: str | None
    created_at: datetime
