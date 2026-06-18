from __future__ import annotations

from collections import Counter
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ContentPattern, Project, ReferenceVideo, ReferenceVideoStatus
from app.services.reference_analysis import analyze_reference_video


async def generate_content_patterns(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    max_patterns: int = 3,
) -> list[ContentPattern]:
    selected = (
        await session.execute(
            select(ReferenceVideo)
            .where(ReferenceVideo.project_id == project.id)
            .where(ReferenceVideo.status == ReferenceVideoStatus.SELECTED)
            .where(ReferenceVideo.deleted_at.is_(None))
        )
    ).scalars().all()

    if not selected:
        selected = (
            await session.execute(
                select(ReferenceVideo)
                .where(ReferenceVideo.project_id == project.id)
                .where(ReferenceVideo.deleted_at.is_(None))
                .order_by(ReferenceVideo.trend_score.desc())
                .limit(5)
            )
        ).scalars().all()

    if not selected:
        return []

    analyses: list[tuple[ReferenceVideo, dict]] = []
    for video in selected:
        analysis = await analyze_reference_video(
            session,
            video=video,
            project=project,
            organization_id=organization_id,
            user_id=user_id,
        )
        analyses.append((video, analysis.result))

    hook_counter = Counter(item[1].get("hook", {}).get("type", "PAIN_POINT") for item in analyses)
    structure_counter = Counter(tuple(item[1].get("story_structure", [])) for item in analyses)
    top_structure = list(structure_counter.most_common(1)[0][0]) if structure_counter else []

    patterns: list[ContentPattern] = []
    for idx, (hook_type, _) in enumerate(hook_counter.most_common(max_patterns)):
        matched_videos = [
            video.id for video, result in analyses if result.get("hook", {}).get("type") == hook_type
        ]
        selling_points: list[str] = []
        proof_types: list[str] = []
        for _, result in analyses:
            selling_points.extend(result.get("selling_points", []))
            proof_types.extend(result.get("proof_types", []))
        avg_trend = sum(v.trend_score for v in selected if v.id in matched_videos) / max(len(matched_videos), 1)

        pattern = ContentPattern(
            organization_id=organization_id,
            created_by=user_id,
            updated_by=user_id,
            project_id=project.id,
            name=f"{project.content_track.value}-{hook_type}-{idx + 1}",
            reference_video_ids=[str(vid) for vid in matched_videos],
            scenario=project.content_track.value,
            hook_type=hook_type,
            story_structure=top_structure or ["PROBLEM", "PRODUCT_REVEAL", "PRINT_PROCESS", "CTA"],
            average_duration=float(project.duration_max),
            average_product_reveal_time=8.0,
            common_selling_points=list(dict.fromkeys(selling_points))[:5],
            common_proof_types=list(dict.fromkeys(proof_types))[:3],
            trend_score=avg_trend,
            brand_fit_score=0.75,
            production_feasibility_score=0.8,
        )
        session.add(pattern)
        patterns.append(pattern)

    project.current_step = max(project.current_step, 3)
    await session.flush()
    return patterns
