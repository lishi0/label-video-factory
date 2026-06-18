from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel


class BrandCreate(APIModel):
    brand_name: str = Field(min_length=1, max_length=128)
    brand_code: str | None = Field(default=None, max_length=32)
    brand_description: str | None = None
    primary_market: str = "US"
    default_language: str = "en"
    supported_languages: list[str] = Field(default_factory=list)
    brand_tone: str | None = None
    target_audiences: list[str] = Field(default_factory=list)
    website_url: str | None = None
    forbidden_words: list[str] = Field(default_factory=list)
    allowed_claims: list[str] = Field(default_factory=list)
    forbidden_claims: list[str] = Field(default_factory=list)
    default_cta: str | None = None


class BrandUpdate(APIModel):
    brand_name: str | None = Field(default=None, max_length=128)
    brand_description: str | None = None
    primary_market: str | None = None
    default_language: str | None = None
    supported_languages: list[str] | None = None
    brand_tone: str | None = None
    target_audiences: list[str] | None = None
    website_url: str | None = None
    forbidden_words: list[str] | None = None
    allowed_claims: list[str] | None = None
    forbidden_claims: list[str] | None = None
    default_cta: str | None = None


class BrandResponse(APIModel):
    id: UUID
    organization_id: UUID
    brand_code: str
    brand_name: str
    brand_description: str | None
    primary_market: str
    default_language: str
    supported_languages: list[str]
    brand_tone: str | None
    target_audiences: list[str]
    website_url: str | None
    forbidden_words: list[str]
    allowed_claims: list[str]
    forbidden_claims: list[str]
    default_cta: str | None
    created_at: datetime
    updated_at: datetime
