from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import ScriptStatus, ShotTaskStatus, TemplateStatus
from app.schemas.common import APIModel


class ReferenceAnalysisResponse(APIModel):
    id: UUID
    reference_video_id: UUID
    analysis_level: str
    result: dict
    model_name: str | None
    prompt_version: str | None
    created_at: datetime


class PatternResponse(APIModel):
    id: UUID
    project_id: UUID
    name: str
    reference_video_ids: list[str]
    scenario: str
    hook_type: str
    story_structure: list[str]
    average_duration: float
    average_product_reveal_time: float
    common_selling_points: list[str]
    common_proof_types: list[str]
    trend_score: float
    brand_fit_score: float
    production_feasibility_score: float
    created_at: datetime


class PatternGenerateResponse(APIModel):
    created_count: int
    patterns: list[PatternResponse]


class ScriptSegmentResponse(APIModel):
    id: UUID
    order: int
    start: float
    end: float
    purpose: str
    voiceover: str
    visual_requirement: str
    subtitle: str


class ScriptResponse(APIModel):
    id: UUID
    project_id: UUID
    pattern_id: UUID | None
    title: str
    language: str
    duration: float
    hook: str
    cta: str
    claims_used: list[str]
    status: ScriptStatus
    validation_errors: list[str]
    validation_passed: bool
    segments: list[ScriptSegmentResponse]
    created_at: datetime


class ScriptUpdate(APIModel):
    title: str | None = Field(default=None, max_length=256)
    hook: str | None = None
    cta: str | None = Field(default=None, max_length=512)


class ScriptGenerateRequest(APIModel):
    pattern_id: UUID | None = None
    count: int = Field(default=3, ge=1, le=5)


class ScriptGenerateResponse(APIModel):
    created_count: int
    scripts: list[ScriptResponse]


class TemplateResponse(APIModel):
    id: UUID
    project_id: UUID
    pattern_id: UUID | None
    script_id: UUID | None
    template_code: str
    name: str
    version: int
    platform: str
    aspect_ratio: str
    target_duration: float
    fps: int
    width: int
    height: int
    segments: list[dict]
    audio: dict
    branding: dict
    status: TemplateStatus
    scores: dict
    created_at: datetime


class TemplateUpdate(APIModel):
    name: str | None = Field(default=None, max_length=128)
    status: TemplateStatus | None = None


class TemplateGenerateRequest(APIModel):
    script_id: UUID | None = None


class ShotTaskResponse(APIModel):
    id: UUID
    project_id: UUID
    template_id: UUID
    shot_type: str
    description: str
    orientation: str
    minimum_duration: float
    preferred_duration: float
    priority: int
    status: ShotTaskStatus
    created_at: datetime
