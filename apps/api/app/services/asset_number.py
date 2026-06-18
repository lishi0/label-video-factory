from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asset, Project


async def generate_asset_number(
    session: AsyncSession,
    project: Project,
    *,
    on_date: date | None = None,
) -> str:
    today = on_date or date.today()
    date_part = today.strftime("%Y%m%d")
    prefix = f"AST-{date_part}-{project.project_number}-"

    result = await session.execute(
        select(func.count())
        .select_from(Asset)
        .where(Asset.organization_id == project.organization_id)
        .where(Asset.asset_number.like(f"{prefix}%"))
    )
    sequence = int(result.scalar_one()) + 1
    return f"{prefix}{sequence:03d}"
