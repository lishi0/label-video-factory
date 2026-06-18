from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import CampaignGoal, ContentTrack, ProjectStatus
from app.schemas.common import APIModel


PROJECT_STEPS = [
    {"step": 1, "key": "overview", "label": "项目设置"},
    {"step": 2, "key": "trends", "label": "热点搜索"},
    {"step": 3, "key": "patterns", "label": "内容模式"},
    {"step": 4, "key": "scripts", "label": "脚本"},
    {"step": 5, "key": "templates", "label": "模板"},
    {"step": 6, "key": "shot-list", "label": "拍摄清单"},
    {"step": 7, "key": "assets", "label": "素材"},
    {"step": 8, "key": "timeline", "label": "自动剪辑"},
    {"step": 9, "key": "review", "label": "审核"},
    {"step": 10, "key": "renders", "label": "导出"},
    {"step": 11, "key": "analytics", "label": "数据表现"},
]


class ProjectCreate(APIModel):
    brand_id: UUID
    product_id: UUID
    project_name: str = Field(min_length=1, max_length=128)
    platforms: list[str] = Field(default_factory=lambda: ["TIKTOK", "YOUTUBE_SHORTS"])
    target_market: str = "US"
    target_language: str = "en"
    content_track: ContentTrack
    campaign_goal: CampaignGoal = CampaignGoal.AWARENESS
    audience: str | None = None
    duration_min: int = Field(default=15, ge=5, le=120)
    duration_max: int = Field(default=35, ge=5, le=180)
    aspect_ratios: list[str] = Field(default_factory=lambda: ["9:16"])
    output_count: int = Field(default=4, ge=1, le=20)


class ProjectUpdate(APIModel):
    project_name: str | None = Field(default=None, max_length=128)
    platforms: list[str] | None = None
    target_market: str | None = None
    target_language: str | None = None
    content_track: ContentTrack | None = None
    campaign_goal: CampaignGoal | None = None
    audience: str | None = None
    duration_min: int | None = Field(default=None, ge=5, le=120)
    duration_max: int | None = Field(default=None, ge=5, le=180)
    aspect_ratios: list[str] | None = None
    output_count: int | None = Field(default=None, ge=1, le=20)
    status: ProjectStatus | None = None
    current_step: int | None = Field(default=None, ge=1, le=11)


class ProjectStepStatus(APIModel):
    step: int
    key: str
    label: str
    status: str
    blocked_reason: str | None = None


class ProjectResponse(APIModel):
    id: UUID
    organization_id: UUID
    project_number: str
    brand_id: UUID
    product_id: UUID
    project_name: str
    platforms: list[str]
    target_market: str
    target_language: str
    content_track: ContentTrack
    campaign_goal: CampaignGoal
    audience: str | None
    duration_min: int
    duration_max: int
    aspect_ratios: list[str]
    output_count: int
    status: ProjectStatus
    current_step: int
    steps: list[ProjectStepStatus]
    created_at: datetime
    updated_at: datetime
