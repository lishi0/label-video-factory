from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models import ClaimType
from app.schemas.common import APIModel


class ProductClaimInput(APIModel):
    claim_text: str = Field(min_length=1, max_length=512)
    claim_type: ClaimType
    approved: bool = False


class ProductCreate(APIModel):
    brand_id: UUID
    model_name: str = Field(min_length=1, max_length=64)
    product_code: str | None = Field(default=None, max_length=32)
    product_category: str = Field(min_length=1, max_length=64)
    sku: str | None = None
    key_features: list[str] = Field(default_factory=list)
    customer_pain_points: list[str] = Field(default_factory=list)
    target_scenarios: list[str] = Field(default_factory=list)
    claims: list[ProductClaimInput] = Field(default_factory=list)


class ProductUpdate(APIModel):
    model_name: str | None = Field(default=None, max_length=64)
    product_category: str | None = Field(default=None, max_length=64)
    sku: str | None = None
    key_features: list[str] | None = None
    customer_pain_points: list[str] | None = None
    target_scenarios: list[str] | None = None


class ProductClaimResponse(APIModel):
    id: UUID
    claim_text: str
    claim_type: ClaimType
    approved: bool


class ProductResponse(APIModel):
    id: UUID
    organization_id: UUID
    brand_id: UUID
    model_name: str
    product_code: str
    product_category: str
    sku: str | None
    key_features: list[str]
    customer_pain_points: list[str]
    target_scenarios: list[str]
    claims: list[ProductClaimResponse]
    created_at: datetime
    updated_at: datetime
