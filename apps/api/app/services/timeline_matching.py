from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Asset,
    AssetSegment,
    AssetStatus,
    AssetType,
    Project,
    ProjectStatus,
    Template,
    TemplateStatus,
    Timeline,
    TimelineSegment,
    TimelineStatus,
)


@dataclass(frozen=True)
class MatchCandidate:
    asset: Asset
    segment: AssetSegment
    score: float
    reason: str


def _segment_tags(asset: Asset, segment: AssetSegment) -> set[str]:
    return {tag.upper() for tag in [*segment.tags, *asset.manual_tags, *asset.inferred_tags, segment.shot_type]}


def score_match(
    required_tags: list[str],
    required_orientation: str | None,
    asset: Asset,
    segment: AssetSegment,
) -> MatchCandidate:
    tag_set = _segment_tags(asset, segment)
    required = {tag.upper() for tag in required_tags}
    overlap = len(required & tag_set)
    tag_score = overlap / max(len(required), 1)
    shot_score = 1.0 if segment.shot_type.upper() in required else 0.0
    orientation_score = 1.0 if not required_orientation or asset.orientation == required_orientation else 0.5
    quality_score = segment.quality_score
    total = tag_score * 0.45 + shot_score * 0.25 + quality_score * 0.2 + orientation_score * 0.1
    reason = f"tags={overlap}/{len(required)}, shot={segment.shot_type}, quality={quality_score:.2f}"
    return MatchCandidate(asset=asset, segment=segment, score=round(total, 3), reason=reason)


async def generate_timeline_for_project(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    template_id: UUID | None = None,
) -> Timeline:
    template_query = (
        select(Template)
        .where(Template.project_id == project.id)
        .where(Template.organization_id == organization_id)
        .where(Template.deleted_at.is_(None))
        .where(Template.status == TemplateStatus.APPROVED)
        .order_by(Template.created_at.desc())
    )
    if template_id is not None:
        template_query = template_query.where(Template.id == template_id)
    template = (await session.execute(template_query)).scalars().first()
    if template is None:
        raise ValueError("Approved template required before timeline generation")

    assets = (
        await session.execute(
            select(Asset)
            .options(selectinload(Asset.segments))
            .where(Asset.project_id == project.id)
            .where(Asset.organization_id == organization_id)
            .where(Asset.deleted_at.is_(None))
            .where(Asset.status == AssetStatus.READY)
            .where(Asset.asset_type == AssetType.VIDEO)
        )
    ).scalars().all()
    if not assets:
        raise ValueError("At least one ready video asset is required")

    version_result = await session.execute(
        select(func.count())
        .select_from(Timeline)
        .where(Timeline.project_id == project.id)
        .where(Timeline.organization_id == organization_id)
    )
    version = int(version_result.scalar_one()) + 1

    timeline = Timeline(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project.id,
        template_id=template.id,
        version=version,
        status=TimelineStatus.MATCHED,
    )
    session.add(timeline)
    await session.flush()

    warnings: list[str] = []
    used_segment_ids: set[UUID] = set()
    match_scores: list[float] = []
    total_duration = 0.0

    for order, tpl_seg in enumerate(template.segments):
        requirements = tpl_seg.get("asset_requirements") or {}
        required_tags = [str(tag) for tag in requirements.get("tags") or []]
        required_orientation = requirements.get("orientation")
        target_duration = float(tpl_seg.get("duration") or 0.0)
        subtitle = (tpl_seg.get("subtitle") or {}).get("text")

        candidates: list[MatchCandidate] = []
        for asset in assets:
            for segment in asset.segments:
                if segment.id in used_segment_ids:
                    continue
                candidates.append(
                    score_match(required_tags, required_orientation, asset, segment)
                )
        candidates.sort(key=lambda item: item.score, reverse=True)

        segment_warnings: list[str] = []
        best = candidates[0] if candidates else None
        if best is None or best.score < 0.15:
            segment_warnings.append("LOW_MATCH")
            if best is None and assets:
                fallback_asset = assets[0]
                fallback_segment = sorted(fallback_asset.segments, key=lambda s: s.quality_score, reverse=True)[0]
                best = MatchCandidate(
                    asset=fallback_asset,
                    segment=fallback_segment,
                    score=0.1,
                    reason="fallback_best_available",
                )
                segment_warnings.append("FALLBACK_ASSET")

        if best is None:
            raise ValueError("Unable to match template segment to any asset")

        used_segment_ids.add(best.segment.id)
        output_duration = min(target_duration or best.segment.duration, best.segment.duration)
        if target_duration and best.segment.duration + 0.5 < target_duration:
            segment_warnings.append("SHORT_SOURCE")

        session.add(
            TimelineSegment(
                organization_id=organization_id,
                created_by=user_id,
                updated_by=user_id,
                timeline_id=timeline.id,
                order=order,
                template_segment_id=str(tpl_seg.get("id") or f"SEG-{order:02d}"),
                purpose=str(tpl_seg.get("purpose") or "SEGMENT"),
                target_duration=target_duration,
                asset_id=best.asset.id,
                asset_segment_id=best.segment.id,
                source_start=best.segment.start,
                source_end=min(best.segment.end, best.segment.start + output_duration),
                output_duration=output_duration,
                subtitle_text=subtitle,
                match_score=best.score,
                match_reason=best.reason,
                warnings=segment_warnings,
            )
        )
        match_scores.append(best.score)
        total_duration += output_duration
        if segment_warnings:
            warnings.append(f"{tpl_seg.get('purpose')}: {', '.join(segment_warnings)}")

    timeline.total_duration = round(total_duration, 2)
    timeline.average_match_score = round(sum(match_scores) / len(match_scores), 3) if match_scores else 0.0
    timeline.warnings = warnings

    project.status = ProjectStatus.RENDER
    project.current_step = max(project.current_step, 8)
    await session.flush()
    await session.refresh(timeline, attribute_names=["segments"])
    return timeline
