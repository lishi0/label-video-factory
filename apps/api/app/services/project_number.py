from __future__ import annotations

import re
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Product, Project


def slug_code(value: str, max_len: int = 12) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", value.upper())
    return (cleaned or "ITEM")[:max_len]


async def generate_project_number(
    session: AsyncSession,
    brand: Brand,
    product: Product,
    *,
    on_date: date | None = None,
) -> str:
    today = on_date or date.today()
    date_part = today.strftime("%Y%m%d")
    brand_part = brand.brand_code
    product_part = product.product_code
    prefix = f"LP-{date_part}-{brand_part}-{product_part}-"

    result = await session.execute(
        select(func.count())
        .select_from(Project)
        .where(Project.organization_id == brand.organization_id)
        .where(Project.project_number.like(f"{prefix}%"))
    )
    sequence = int(result.scalar_one()) + 1
    return f"{prefix}{sequence:03d}"
