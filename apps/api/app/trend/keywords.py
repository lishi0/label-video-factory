from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Brand,
    KeywordCategory,
    KeywordSource,
    Product,
    Project,
    ProjectKeyword,
)
from app.trend.types import SearchInput


TRACK_KEYWORDS: dict[str, list[str]] = {
    "HOME_ORGANIZATION": ["home organization labels", "pantry labels", "storage labels"],
    "SMALL_BUSINESS": ["small business packaging", "product labels", "logo labels"],
    "SHIPPING": ["shipping labels", "barcode labels", "warehouse labels"],
    "PRODUCT_REVIEW": ["label printer review", "label maker review"],
    "TUTORIAL": ["label printer tutorial", "how to use label maker"],
}


async def generate_project_keywords(session: AsyncSession, project: Project) -> list[ProjectKeyword]:
    product = (
        await session.execute(select(Product).where(Product.id == project.product_id))
    ).scalar_one()
    brand = (
        await session.execute(select(Brand).where(Brand.id == project.brand_id))
    ).scalar_one_or_none()

    seeds: list[tuple[str, KeywordCategory, int, KeywordSource]] = []
    seeds.append((product.model_name, KeywordCategory.PRODUCT, 95, KeywordSource.PRODUCT_FIELD))
    seeds.append((product.product_category.replace("_", " "), KeywordCategory.PRODUCT, 85, KeywordSource.PRODUCT_FIELD))
    for feature in product.key_features[:5]:
        seeds.append((feature, KeywordCategory.PRODUCT, 75, KeywordSource.PRODUCT_FIELD))
    for pain in product.customer_pain_points[:3]:
        seeds.append((pain, KeywordCategory.PAIN_POINT, 70, KeywordSource.AI_EXPANSION))
    for scenario in TRACK_KEYWORDS.get(project.content_track.value, []):
        seeds.append((scenario, KeywordCategory.SCENARIO, 80, KeywordSource.AI_EXPANSION))
    if brand:
        seeds.append((brand.brand_name, KeywordCategory.PRODUCT, 90, KeywordSource.PRODUCT_FIELD))

    if project.target_language.startswith("zh"):
        seeds.extend(
            [
                ("标签打印机", KeywordCategory.PRODUCT, 90, KeywordSource.AI_EXPANSION),
                ("便携标签机", KeywordCategory.PRODUCT, 85, KeywordSource.AI_EXPANSION),
                ("标签机教程", KeywordCategory.TUTORIAL, 75, KeywordSource.AI_EXPANSION),
            ]
        )
    else:
        seeds.extend(
            [
                ("portable label printer", KeywordCategory.PRODUCT, 90, KeywordSource.AI_EXPANSION),
                ("thermal label printer", KeywordCategory.PRODUCT, 85, KeywordSource.AI_EXPANSION),
                ("label maker tutorial", KeywordCategory.TUTORIAL, 75, KeywordSource.AI_EXPANSION),
            ]
        )

    existing = await session.execute(
        select(ProjectKeyword.keyword)
        .where(ProjectKeyword.project_id == project.id)
        .where(ProjectKeyword.deleted_at.is_(None))
    )
    existing_keywords = {row[0].lower() for row in existing.all()}

    created: list[ProjectKeyword] = []
    for keyword, category, priority, source in seeds:
        normalized = keyword.strip()
        if not normalized or normalized.lower() in existing_keywords:
            continue
        item = ProjectKeyword(
            organization_id=project.organization_id,
            project_id=project.id,
            keyword=normalized,
            language=project.target_language,
            market=project.target_market,
            category=category,
            priority=priority,
            source=source,
            approved=True,
        )
        session.add(item)
        created.append(item)
        existing_keywords.add(normalized.lower())

    await session.flush()
    return created


def build_search_input(project: Project, keywords: list[ProjectKeyword], *, max_results: int = 25) -> SearchInput:
    approved = [kw.keyword for kw in keywords if kw.approved]
    approved.sort(key=lambda item: next((k.priority for k in keywords if k.keyword == item), 0), reverse=True)
    return SearchInput(
        platform="YOUTUBE",
        keywords=approved[:10],
        region=project.target_market,
        language=project.target_language,
        max_results=max_results,
    )
