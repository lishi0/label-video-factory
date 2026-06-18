from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.rule_based import get_ai_provider
from app.models import Brand, ContentPattern, Product, Project, Script
from app.services.script_validation import build_script_entities, validate_script


async def generate_scripts_for_project(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    pattern_id: UUID | None = None,
    count: int = 3,
) -> list[Script]:
    brand = (
        await session.execute(select(Brand).where(Brand.id == project.brand_id))
    ).scalar_one()
    product = (
        await session.execute(
            select(Product).options(selectinload(Product.claims)).where(Product.id == project.product_id)
        )
    ).scalar_one()

    patterns: list[ContentPattern]
    if pattern_id:
        pattern = (
            await session.execute(
                select(ContentPattern)
                .where(ContentPattern.id == pattern_id)
                .where(ContentPattern.project_id == project.id)
            )
        ).scalar_one_or_none()
        patterns = [pattern] if pattern else []
    else:
        patterns = (
            await session.execute(
                select(ContentPattern)
                .where(ContentPattern.project_id == project.id)
                .where(ContentPattern.deleted_at.is_(None))
                .limit(count)
            )
        ).scalars().all()

    if not patterns:
        raise ValueError("No content patterns available. Generate patterns first.")

    provider = get_ai_provider()
    allowed_claims = list(dict.fromkeys(brand.allowed_claims + [c.claim_text for c in product.claims if c.approved]))
    created: list[Script] = []

    for pattern in patterns[:count]:
        draft = await provider.generate_structured_output(
            prompt_id="script-generation",
            payload={
                "project": project,
                "product": product,
                "brand": brand,
                "pattern": pattern,
                "allowed_claims": allowed_claims,
            },
            output_schema="ScriptDraft",
        )
        errors = validate_script(
            script_data=draft,
            brand=brand,
            product=product,
            duration_min=float(project.duration_min),
            duration_max=float(project.duration_max),
        )
        script = build_script_entities(
            script_data=draft,
            project_id=project.id,
            organization_id=organization_id,
            user_id=user_id,
            pattern_id=pattern.id,
            validation_errors=errors,
        )
        session.add(script)
        created.append(script)

    project.current_step = max(project.current_step, 4)
    await session.flush()
    return created
