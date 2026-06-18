from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rule_based import get_ai_provider
from app.models import AnalysisLevel, Project, ReferenceAnalysis, ReferenceVideo


async def analyze_reference_video(
    session: AsyncSession,
    *,
    video: ReferenceVideo,
    project: Project,
    organization_id,
    user_id,
) -> ReferenceAnalysis:
    provider = get_ai_provider()
    result = await provider.generate_structured_output(
        prompt_id="reference-analysis",
        payload={"video": video, "project": project},
        output_schema="ReferenceAnalysisResult",
    )
    existing = (
        await session.execute(
            select(ReferenceAnalysis).where(ReferenceAnalysis.reference_video_id == video.id)
        )
    ).scalar_one_or_none()
    if existing:
        existing.result = result
        existing.analysis_level = AnalysisLevel.METADATA_ONLY
        existing.model_name = "rule-based"
        existing.prompt_version = "1.0.0"
        existing.updated_by = user_id
        await session.flush()
        return existing

    analysis = ReferenceAnalysis(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        reference_video_id=video.id,
        analysis_level=AnalysisLevel.METADATA_ONLY,
        result=result,
        model_name="rule-based",
        prompt_version="1.0.0",
    )
    session.add(analysis)
    await session.flush()
    return analysis
