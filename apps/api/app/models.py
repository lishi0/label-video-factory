from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, UniqueConstraint, desc, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    type_annotation_map = {
        dict: JSON().with_variant(JSONB, "postgresql"),
        list: JSON().with_variant(JSONB, "postgresql"),
    }


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OrgScopedMixin(TimestampMixin):
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    BRAND_MANAGER = "BRAND_MANAGER"
    OPERATOR = "OPERATOR"
    REVIEWER = "REVIEWER"
    EDITOR = "EDITOR"
    VIEWER = "VIEWER"


class CampaignGoal(str, enum.Enum):
    AWARENESS = "AWARENESS"
    ENGAGEMENT = "ENGAGEMENT"
    PRODUCT_EDUCATION = "PRODUCT_EDUCATION"
    STORE_CLICK = "STORE_CLICK"
    LEAD_GENERATION = "LEAD_GENERATION"
    PURCHASE_CONVERSION = "PURCHASE_CONVERSION"
    REMARKETING = "REMARKETING"


class ContentTrack(str, enum.Enum):
    HOME_ORGANIZATION = "HOME_ORGANIZATION"
    SMALL_BUSINESS = "SMALL_BUSINESS"
    SHIPPING = "SHIPPING"
    RETAIL = "RETAIL"
    FOOD_DATE = "FOOD_DATE"
    JEWELRY = "JEWELRY"
    CLOTHING = "CLOTHING"
    CABLE_MANAGEMENT = "CABLE_MANAGEMENT"
    OFFICE = "OFFICE"
    SCHOOL = "SCHOOL"
    CRAFT = "CRAFT"
    INDUSTRIAL = "INDUSTRIAL"
    PRODUCT_REVIEW = "PRODUCT_REVIEW"
    PRODUCT_COMPARISON = "PRODUCT_COMPARISON"
    TUTORIAL = "TUTORIAL"
    TROUBLESHOOTING = "TROUBLESHOOTING"
    UNBOXING = "UNBOXING"
    PROMOTION = "PROMOTION"


class ProjectStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    TREND_SEARCH = "TREND_SEARCH"
    PATTERN = "PATTERN"
    SCRIPT = "SCRIPT"
    TEMPLATE = "TEMPLATE"
    ASSETS = "ASSETS"
    RENDER = "RENDER"
    REVIEW = "REVIEW"
    EXPORTED = "EXPORTED"


class ClaimType(str, enum.Enum):
    ALLOWED = "ALLOWED"
    FORBIDDEN = "FORBIDDEN"


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)

    members: Mapped[list[OrganizationMember]] = relationship(back_populates="organization")
    brands: Mapped[list[Brand]] = relationship(back_populates="organization")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    memberships: Mapped[list[OrganizationMember]] = relationship(back_populates="user")


class OrganizationMember(Base, TimestampMixin):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_org_user"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, native_enum=False, length=32), nullable=False, default=UserRole.VIEWER)

    organization: Mapped[Organization] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")


class Brand(OrgScopedMixin, Base):
    __tablename__ = "brands"

    brand_code: Mapped[str] = mapped_column(String(32), nullable=False)
    brand_name: Mapped[str] = mapped_column(String(128), nullable=False)
    brand_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_market: Mapped[str] = mapped_column(String(16), default="US", nullable=False)
    default_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    supported_languages: Mapped[list] = mapped_column(default=list, nullable=False)
    brand_tone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_audiences: Mapped[list] = mapped_column(default=list, nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    forbidden_words: Mapped[list] = mapped_column(default=list, nullable=False)
    allowed_claims: Mapped[list] = mapped_column(default=list, nullable=False)
    forbidden_claims: Mapped[list] = mapped_column(default=list, nullable=False)
    default_cta: Mapped[str | None] = mapped_column(String(256), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="brands")
    products: Mapped[list[Product]] = relationship(back_populates="brand")

    __table_args__ = (
        UniqueConstraint("organization_id", "brand_code", name="uq_org_brand_code"),
    )


class Product(OrgScopedMixin, Base):
    __tablename__ = "products"

    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brands.id"), index=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    product_code: Mapped[str] = mapped_column(String(32), nullable=False)
    product_category: Mapped[str] = mapped_column(String(64), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(64), nullable=True)
    key_features: Mapped[list] = mapped_column(default=list, nullable=False)
    customer_pain_points: Mapped[list] = mapped_column(default=list, nullable=False)
    target_scenarios: Mapped[list] = mapped_column(default=list, nullable=False)

    brand: Mapped[Brand] = relationship(back_populates="products")
    claims: Mapped[list[ProductClaim]] = relationship(back_populates="product")
    projects: Mapped[list[Project]] = relationship(back_populates="product")

    __table_args__ = (
        UniqueConstraint("organization_id", "brand_id", "product_code", name="uq_org_brand_product_code"),
    )


class ProductClaim(OrgScopedMixin, Base):
    __tablename__ = "product_claims"

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    claim_text: Mapped[str] = mapped_column(String(512), nullable=False)
    claim_type: Mapped[ClaimType] = mapped_column(Enum(ClaimType, native_enum=False, length=16), nullable=False)
    approved: Mapped[bool] = mapped_column(default=False, nullable=False)

    product: Mapped[Product] = relationship(back_populates="claims")


class Project(OrgScopedMixin, Base):
    __tablename__ = "projects"

    project_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brands.id"), index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"), index=True)
    project_name: Mapped[str] = mapped_column(String(128), nullable=False)
    platforms: Mapped[list] = mapped_column(default=list, nullable=False)
    target_market: Mapped[str] = mapped_column(String(16), default="US", nullable=False)
    target_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    content_track: Mapped[ContentTrack] = mapped_column(Enum(ContentTrack, native_enum=False, length=32), nullable=False)
    campaign_goal: Mapped[CampaignGoal] = mapped_column(Enum(CampaignGoal, native_enum=False, length=32), nullable=False)
    audience: Mapped[str | None] = mapped_column(String(256), nullable=True)
    duration_min: Mapped[int] = mapped_column(default=15, nullable=False)
    duration_max: Mapped[int] = mapped_column(default=35, nullable=False)
    aspect_ratios: Mapped[list] = mapped_column(default=lambda: ["9:16"], nullable=False)
    output_count: Mapped[int] = mapped_column(default=4, nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(Enum(ProjectStatus, native_enum=False, length=32), default=ProjectStatus.DRAFT, nullable=False)
    current_step: Mapped[int] = mapped_column(default=1, nullable=False)

    brand: Mapped[Brand] = relationship()
    product: Mapped[Product] = relationship(back_populates="projects")
    keywords: Mapped[list[ProjectKeyword]] = relationship(back_populates="project")
    reference_videos: Mapped[list[ReferenceVideo]] = relationship(back_populates="project")
    trend_search_jobs: Mapped[list[TrendSearchJob]] = relationship(back_populates="project")
    content_patterns: Mapped[list[ContentPattern]] = relationship(back_populates="project")
    scripts: Mapped[list[Script]] = relationship(back_populates="project")
    templates: Mapped[list[Template]] = relationship(back_populates="project")
    shot_tasks: Mapped[list[ShotTask]] = relationship(back_populates="project")
    assets: Mapped[list[Asset]] = relationship(back_populates="project")
    timelines: Mapped[list[Timeline]] = relationship(back_populates="project")
    render_jobs: Mapped[list[RenderJob]] = relationship(back_populates="project")
    video_versions: Mapped[list[VideoVersion]] = relationship(back_populates="project")
    publications: Mapped[list[PublicationRecord]] = relationship(back_populates="project")
    template_insights: Mapped[list[TemplateInsight]] = relationship(back_populates="project")


class JobStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RETRYING = "RETRYING"


class Platform(str, enum.Enum):
    YOUTUBE = "YOUTUBE"
    YOUTUBE_SHORTS = "YOUTUBE_SHORTS"
    TIKTOK = "TIKTOK"
    MANUAL = "MANUAL"


class KeywordSource(str, enum.Enum):
    AI_EXPANSION = "AI_EXPANSION"
    MANUAL = "MANUAL"
    PRODUCT_FIELD = "PRODUCT_FIELD"


class KeywordCategory(str, enum.Enum):
    PRODUCT = "PRODUCT"
    SCENARIO = "SCENARIO"
    PAIN_POINT = "PAIN_POINT"
    COMPETITOR = "COMPETITOR"
    TUTORIAL = "TUTORIAL"


class ReferenceVideoStatus(str, enum.Enum):
    CANDIDATE = "CANDIDATE"
    SELECTED = "SELECTED"
    EXCLUDED = "EXCLUDED"


class ReferenceSourceType(str, enum.Enum):
    YOUTUBE_SEARCH = "YOUTUBE_SEARCH"
    MANUAL_URL = "MANUAL_URL"


class ProjectKeyword(OrgScopedMixin, Base):
    __tablename__ = "project_keywords"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    keyword: Mapped[str] = mapped_column(String(256), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False)
    market: Mapped[str] = mapped_column(String(16), nullable=False)
    category: Mapped[KeywordCategory] = mapped_column(
        Enum(KeywordCategory, native_enum=False, length=32), nullable=False
    )
    priority: Mapped[int] = mapped_column(default=50, nullable=False)
    source: Mapped[KeywordSource] = mapped_column(
        Enum(KeywordSource, native_enum=False, length=32), nullable=False
    )
    approved: Mapped[bool] = mapped_column(default=True, nullable=False)
    locked: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_brand_term: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_competitor_term: Mapped[bool] = mapped_column(default=False, nullable=False)

    project: Mapped[Project] = relationship(back_populates="keywords")


class TrendSearchJob(OrgScopedMixin, Base):
    __tablename__ = "trend_search_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    platform: Mapped[Platform] = mapped_column(Enum(Platform, native_enum=False, length=32), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=32), default=JobStatus.QUEUED, nullable=False
    )
    progress_percent: Mapped[int] = mapped_column(default=0, nullable=False)
    stage: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    result_count: Mapped[int] = mapped_column(default=0, nullable=False)

    project: Mapped[Project] = relationship(back_populates="trend_search_jobs")


class ReferenceVideo(OrgScopedMixin, Base):
    __tablename__ = "reference_videos"
    __table_args__ = (
        UniqueConstraint("project_id", "platform", "platform_video_id", name="uq_project_platform_video"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    platform: Mapped[Platform] = mapped_column(Enum(Platform, native_enum=False, length=32), nullable=False)
    platform_video_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_type: Mapped[ReferenceSourceType] = mapped_column(
        Enum(ReferenceSourceType, native_enum=False, length=32), nullable=False
    )
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    channel_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    view_count: Mapped[int] = mapped_column(default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(default=0, nullable=False)
    share_count: Mapped[int] = mapped_column(default=0, nullable=False)
    follower_count: Mapped[int] = mapped_column(default=0, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    keyword_matches: Mapped[list] = mapped_column(default=list, nullable=False)
    market: Mapped[str] = mapped_column(String(16), default="US", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    manual_tags: Mapped[list] = mapped_column(default=list, nullable=False)
    status: Mapped[ReferenceVideoStatus] = mapped_column(
        Enum(ReferenceVideoStatus, native_enum=False, length=32),
        default=ReferenceVideoStatus.CANDIDATE,
        nullable=False,
    )
    view_velocity: Mapped[float] = mapped_column(default=0.0, nullable=False)
    engagement_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    relevance_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    trend_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    collection_tags: Mapped[list] = mapped_column(default=list, nullable=False)
    risk_flags: Mapped[list] = mapped_column(default=list, nullable=False)

    project: Mapped[Project] = relationship(back_populates="reference_videos")
    analysis: Mapped[ReferenceAnalysis | None] = relationship(back_populates="reference_video", uselist=False)


class AnalysisLevel(str, enum.Enum):
    METADATA_ONLY = "METADATA_ONLY"
    TRANSCRIPT_ANALYSIS = "TRANSCRIPT_ANALYSIS"
    FULL_VIDEO_ANALYSIS = "FULL_VIDEO_ANALYSIS"


class ScriptStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class TemplateStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    AI_GENERATED = "AI_GENERATED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ARCHIVED = "ARCHIVED"


class ShotTaskStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"


class ReferenceAnalysis(OrgScopedMixin, Base):
    __tablename__ = "reference_analyses"

    reference_video_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reference_videos.id"), unique=True, index=True
    )
    analysis_level: Mapped[AnalysisLevel] = mapped_column(
        Enum(AnalysisLevel, native_enum=False, length=32), nullable=False
    )
    result: Mapped[dict] = mapped_column(default=dict, nullable=False)
    model_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)

    reference_video: Mapped[ReferenceVideo] = relationship(back_populates="analysis")


class ContentPattern(OrgScopedMixin, Base):
    __tablename__ = "content_patterns"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    reference_video_ids: Mapped[list] = mapped_column(default=list, nullable=False)
    scenario: Mapped[str] = mapped_column(String(32), nullable=False)
    hook_type: Mapped[str] = mapped_column(String(32), nullable=False)
    story_structure: Mapped[list] = mapped_column(default=list, nullable=False)
    average_duration: Mapped[float] = mapped_column(default=30.0, nullable=False)
    average_product_reveal_time: Mapped[float] = mapped_column(default=8.0, nullable=False)
    common_selling_points: Mapped[list] = mapped_column(default=list, nullable=False)
    common_proof_types: Mapped[list] = mapped_column(default=list, nullable=False)
    trend_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    brand_fit_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    production_feasibility_score: Mapped[float] = mapped_column(default=0.0, nullable=False)

    project: Mapped[Project] = relationship(back_populates="content_patterns")
    scripts: Mapped[list[Script]] = relationship(back_populates="pattern")
    templates: Mapped[list[Template]] = relationship(back_populates="pattern")


class Script(OrgScopedMixin, Base):
    __tablename__ = "scripts"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    pattern_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("content_patterns.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False)
    duration: Mapped[float] = mapped_column(default=30.0, nullable=False)
    hook: Mapped[str] = mapped_column(Text, nullable=False)
    cta: Mapped[str] = mapped_column(String(512), nullable=False)
    claims_used: Mapped[list] = mapped_column(default=list, nullable=False)
    status: Mapped[ScriptStatus] = mapped_column(
        Enum(ScriptStatus, native_enum=False, length=32), default=ScriptStatus.DRAFT, nullable=False
    )
    validation_errors: Mapped[list] = mapped_column(default=list, nullable=False)
    validation_passed: Mapped[bool] = mapped_column(default=False, nullable=False)

    project: Mapped[Project] = relationship(back_populates="scripts")
    pattern: Mapped[ContentPattern | None] = relationship(back_populates="scripts")
    segments: Mapped[list[ScriptSegment]] = relationship(back_populates="script", order_by="ScriptSegment.order")


class ScriptSegment(OrgScopedMixin, Base):
    __tablename__ = "script_segments"

    script_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("scripts.id"), index=True)
    order: Mapped[int] = mapped_column(nullable=False)
    start: Mapped[float] = mapped_column(nullable=False)
    end: Mapped[float] = mapped_column(nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    voiceover: Mapped[str] = mapped_column(Text, nullable=False)
    visual_requirement: Mapped[str] = mapped_column(Text, nullable=False)
    subtitle: Mapped[str] = mapped_column(String(512), nullable=False)

    script: Mapped[Script] = relationship(back_populates="segments")


class Template(OrgScopedMixin, Base):
    __tablename__ = "templates"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    pattern_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("content_patterns.id"), nullable=True)
    script_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("scripts.id"), nullable=True)
    template_code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    target_duration: Mapped[float] = mapped_column(default=30.0, nullable=False)
    fps: Mapped[int] = mapped_column(default=30, nullable=False)
    width: Mapped[int] = mapped_column(default=1080, nullable=False)
    height: Mapped[int] = mapped_column(default=1920, nullable=False)
    segments: Mapped[list] = mapped_column(default=list, nullable=False)
    audio: Mapped[dict] = mapped_column(default=dict, nullable=False)
    branding: Mapped[dict] = mapped_column(default=dict, nullable=False)
    status: Mapped[TemplateStatus] = mapped_column(
        Enum(TemplateStatus, native_enum=False, length=32), default=TemplateStatus.AI_GENERATED, nullable=False
    )
    scores: Mapped[dict] = mapped_column(default=dict, nullable=False)

    project: Mapped[Project] = relationship(back_populates="templates")
    pattern: Mapped[ContentPattern | None] = relationship(back_populates="templates")
    shot_tasks: Mapped[list[ShotTask]] = relationship(back_populates="template")
    timelines: Mapped[list[Timeline]] = relationship(back_populates="template")


class ShotTask(OrgScopedMixin, Base):
    __tablename__ = "shot_tasks"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("templates.id"), index=True)
    shot_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    orientation: Mapped[str] = mapped_column(String(16), default="PORTRAIT", nullable=False)
    minimum_duration: Mapped[float] = mapped_column(default=5.0, nullable=False)
    preferred_duration: Mapped[float] = mapped_column(default=8.0, nullable=False)
    priority: Mapped[int] = mapped_column(default=50, nullable=False)
    status: Mapped[ShotTaskStatus] = mapped_column(
        Enum(ShotTaskStatus, native_enum=False, length=32), default=ShotTaskStatus.PENDING, nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="shot_tasks")
    template: Mapped[Template] = relationship(back_populates="shot_tasks")
    assets: Mapped[list[Asset]] = relationship(back_populates="shot_task")


class AssetType(str, enum.Enum):
    VIDEO = "VIDEO"
    IMAGE = "IMAGE"


class AssetStatus(str, enum.Enum):
    UPLOADING = "UPLOADING"
    ANALYZING = "ANALYZING"
    READY = "READY"
    FAILED = "FAILED"


class Asset(OrgScopedMixin, Base):
    __tablename__ = "assets"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    shot_task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("shot_tasks.id"), nullable=True, index=True)
    asset_number: Mapped[str] = mapped_column(String(96), nullable=False, unique=True)
    asset_type: Mapped[AssetType] = mapped_column(Enum(AssetType, native_enum=False, length=16), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    width: Mapped[int | None] = mapped_column(nullable=True)
    height: Mapped[int | None] = mapped_column(nullable=True)
    fps: Mapped[float | None] = mapped_column(nullable=True)
    has_audio: Mapped[bool] = mapped_column(default=False, nullable=False)
    codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    orientation: Mapped[str] = mapped_column(String(16), default="LANDSCAPE", nullable=False)
    manual_tags: Mapped[list] = mapped_column(default=list, nullable=False)
    inferred_tags: Mapped[list] = mapped_column(default=list, nullable=False)
    status: Mapped[AssetStatus] = mapped_column(
        Enum(AssetStatus, native_enum=False, length=16), default=AssetStatus.UPLOADING, nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    probe_result: Mapped[dict] = mapped_column(default=dict, nullable=False)

    project: Mapped[Project] = relationship(back_populates="assets")
    shot_task: Mapped[ShotTask | None] = relationship(back_populates="assets")
    segments: Mapped[list[AssetSegment]] = relationship(back_populates="asset", order_by="AssetSegment.order")


class AssetSegment(OrgScopedMixin, Base):
    __tablename__ = "asset_segments"

    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assets.id"), index=True)
    order: Mapped[int] = mapped_column(nullable=False)
    start: Mapped[float] = mapped_column(nullable=False)
    end: Mapped[float] = mapped_column(nullable=False)
    duration: Mapped[float] = mapped_column(nullable=False)
    shot_type: Mapped[str] = mapped_column(String(64), nullable=False)
    tags: Mapped[list] = mapped_column(default=list, nullable=False)
    quality_score: Mapped[float] = mapped_column(default=0.0, nullable=False)

    asset: Mapped[Asset] = relationship(back_populates="segments")


class TimelineStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    MATCHED = "MATCHED"
    LOCKED = "LOCKED"


class Timeline(OrgScopedMixin, Base):
    __tablename__ = "timelines"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("templates.id"), index=True)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    status: Mapped[TimelineStatus] = mapped_column(
        Enum(TimelineStatus, native_enum=False, length=16), default=TimelineStatus.MATCHED, nullable=False
    )
    total_duration: Mapped[float] = mapped_column(default=0.0, nullable=False)
    average_match_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    warnings: Mapped[list] = mapped_column(default=list, nullable=False)

    project: Mapped[Project] = relationship(back_populates="timelines")
    template: Mapped[Template] = relationship(back_populates="timelines")
    segments: Mapped[list[TimelineSegment]] = relationship(back_populates="timeline", order_by="TimelineSegment.order")
    render_jobs: Mapped[list[RenderJob]] = relationship(back_populates="timeline")


class TimelineSegment(OrgScopedMixin, Base):
    __tablename__ = "timeline_segments"

    timeline_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("timelines.id"), index=True)
    order: Mapped[int] = mapped_column(nullable=False)
    template_segment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    target_duration: Mapped[float] = mapped_column(nullable=False)
    asset_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assets.id"), nullable=True)
    asset_segment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("asset_segments.id"), nullable=True)
    source_start: Mapped[float] = mapped_column(default=0.0, nullable=False)
    source_end: Mapped[float] = mapped_column(default=0.0, nullable=False)
    output_duration: Mapped[float] = mapped_column(default=0.0, nullable=False)
    subtitle_text: Mapped[str | None] = mapped_column(String(512), nullable=True)
    match_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    match_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    warnings: Mapped[list] = mapped_column(default=list, nullable=False)

    timeline: Mapped[Timeline] = relationship(back_populates="segments")
    asset: Mapped[Asset | None] = relationship()
    asset_segment: Mapped[AssetSegment | None] = relationship()


class RenderJob(OrgScopedMixin, Base):
    __tablename__ = "render_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    timeline_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("timelines.id"), index=True)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=32), default=JobStatus.QUEUED, nullable=False
    )
    output_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    output_filename: Mapped[str | None] = mapped_column(String(256), nullable=True)
    width: Mapped[int] = mapped_column(default=1080, nullable=False)
    height: Mapped[int] = mapped_column(default=1920, nullable=False)
    fps: Mapped[int] = mapped_column(default=30, nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    watermark_applied: Mapped[bool] = mapped_column(default=False, nullable=False)
    stage: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped[Project] = relationship(back_populates="render_jobs")
    timeline: Mapped[Timeline] = relationship(back_populates="render_jobs")
    video_version: Mapped[VideoVersion | None] = relationship(back_populates="render_job", uselist=False)


class VideoVersionStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPORTED = "EXPORTED"


class CommentSeverity(str, enum.Enum):
    INFO = "INFO"
    CHANGE_REQUEST = "CHANGE_REQUEST"
    BLOCKER = "BLOCKER"


class VideoVersion(OrgScopedMixin, Base):
    __tablename__ = "video_versions"
    __table_args__ = (UniqueConstraint("render_job_id", name="uq_video_version_render_job"),)

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    render_job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("render_jobs.id"), nullable=False)
    timeline_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("timelines.id"), index=True)
    version_number: Mapped[int] = mapped_column(nullable=False)
    version_code: Mapped[str] = mapped_column(String(96), nullable=False, unique=True)
    status: Mapped[VideoVersionStatus] = mapped_column(
        Enum(VideoVersionStatus, native_enum=False, length=16), default=VideoVersionStatus.DRAFT, nullable=False
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    width: Mapped[int] = mapped_column(default=1080, nullable=False)
    height: Mapped[int] = mapped_column(default=1920, nullable=False)
    fps: Mapped[int] = mapped_column(default=30, nullable=False)
    has_watermark: Mapped[bool] = mapped_column(default=True, nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped[Project] = relationship(back_populates="video_versions")
    render_job: Mapped[RenderJob] = relationship(back_populates="video_version")
    timeline: Mapped[Timeline] = relationship()
    comments: Mapped[list[ReviewComment]] = relationship(back_populates="video_version", order_by="ReviewComment.timestamp_seconds")
    export_packages: Mapped[list[ExportPackage]] = relationship(back_populates="video_version")
    publications: Mapped[list[PublicationRecord]] = relationship(back_populates="video_version")


class PublicationStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    LIVE = "LIVE"
    REMOVED = "REMOVED"


class MetricSource(str, enum.Enum):
    MANUAL = "MANUAL"
    IMPORT = "IMPORT"


class InsightType(str, enum.Enum):
    HOOK_STRENGTH = "HOOK_STRENGTH"
    DURATION_FIT = "DURATION_FIT"
    CTA_PERFORMANCE = "CTA_PERFORMANCE"
    ENGAGEMENT_TREND = "ENGAGEMENT_TREND"
    RETENTION = "RETENTION"


class PublicationRecord(OrgScopedMixin, Base):
    __tablename__ = "publication_records"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    video_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_versions.id"), index=True)
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("templates.id"), index=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    published_url: Mapped[str] = mapped_column(String(512), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[PublicationStatus] = mapped_column(
        Enum(PublicationStatus, native_enum=False, length=16), default=PublicationStatus.LIVE, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped[Project] = relationship(back_populates="publications")
    video_version: Mapped[VideoVersion] = relationship(back_populates="publications")
    template: Mapped[Template] = relationship()
    performance_snapshots: Mapped[list[PerformanceSnapshot]] = relationship(
        back_populates="publication",
        order_by=lambda: desc(PerformanceSnapshot.captured_at),
    )


class PerformanceSnapshot(OrgScopedMixin, Base):
    __tablename__ = "performance_snapshots"

    publication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("publication_records.id"), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    views: Mapped[int] = mapped_column(default=0, nullable=False)
    likes: Mapped[int] = mapped_column(default=0, nullable=False)
    comments: Mapped[int] = mapped_column(default=0, nullable=False)
    shares: Mapped[int] = mapped_column(default=0, nullable=False)
    link_clicks: Mapped[int] = mapped_column(default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(default=0, nullable=False)
    completion_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    engagement_rate: Mapped[float] = mapped_column(default=0.0, nullable=False)
    source: Mapped[MetricSource] = mapped_column(
        Enum(MetricSource, native_enum=False, length=16), default=MetricSource.MANUAL, nullable=False
    )

    publication: Mapped[PublicationRecord] = relationship(back_populates="performance_snapshots")


class TemplateInsight(OrgScopedMixin, Base):
    __tablename__ = "template_insights"

    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("templates.id"), index=True)
    insight_type: Mapped[InsightType] = mapped_column(Enum(InsightType, native_enum=False, length=32), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_score: Mapped[float] = mapped_column(default=0.0, nullable=False)
    metrics_snapshot: Mapped[dict] = mapped_column(default=dict, nullable=False)
    publication_ids: Mapped[list] = mapped_column(default=list, nullable=False)

    project: Mapped[Project] = relationship(back_populates="template_insights")
    template: Mapped[Template] = relationship()


class ReviewComment(OrgScopedMixin, Base):
    __tablename__ = "review_comments"

    video_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_versions.id"), index=True)
    author_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    timestamp_seconds: Mapped[float] = mapped_column(nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[CommentSeverity] = mapped_column(
        Enum(CommentSeverity, native_enum=False, length=16), default=CommentSeverity.INFO, nullable=False
    )
    resolved: Mapped[bool] = mapped_column(default=False, nullable=False)

    video_version: Mapped[VideoVersion] = relationship(back_populates="comments")


class ExportPackage(OrgScopedMixin, Base):
    __tablename__ = "export_packages"

    video_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_versions.id"), index=True)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=32), default=JobStatus.QUEUED, nullable=False
    )
    formats: Mapped[list] = mapped_column(default=list, nullable=False)
    manifest: Mapped[dict] = mapped_column(default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    video_version: Mapped[VideoVersion] = relationship(back_populates="export_packages")
