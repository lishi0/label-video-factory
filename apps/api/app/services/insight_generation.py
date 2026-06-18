from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import InsightType, PerformanceSnapshot, Project, PublicationRecord, Template, TemplateInsight


@dataclass(frozen=True)
class InsightDraft:
    insight_type: InsightType
    title: str
    recommendation: str
    confidence_score: float
    metrics_snapshot: dict


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def build_insight_drafts(
    *,
    project: Project,
    template: Template,
    publications: list[PublicationRecord],
    snapshots: list[PerformanceSnapshot],
) -> list[InsightDraft]:
    if not snapshots:
        return []

    drafts: list[InsightDraft] = []
    avg_engagement = _avg([snap.engagement_rate for snap in snapshots])
    avg_completion = _avg([snap.completion_rate for snap in snapshots])
    total_views = sum(snap.views for snap in snapshots)
    total_clicks = sum(snap.link_clicks for snap in snapshots)
    click_rate = total_clicks / total_views if total_views else 0.0

    metrics_base = {
        "avg_engagement_rate": round(avg_engagement, 4),
        "avg_completion_rate": round(avg_completion, 4),
        "total_views": total_views,
        "click_rate": round(click_rate, 4),
        "publication_count": len(publications),
        "template_code": template.template_code,
    }

    if avg_engagement < 0.03:
        drafts.append(
            InsightDraft(
                insight_type=InsightType.HOOK_STRENGTH,
                title="钩子吸引力不足",
                recommendation="前 3 秒钩子偏弱。建议改用更强痛点提问或对比画面，并缩短产品露出前的铺垫。",
                confidence_score=0.82,
                metrics_snapshot={**metrics_base, "threshold": 0.03},
            )
        )

    if avg_completion < 0.45:
        drafts.append(
            InsightDraft(
                insight_type=InsightType.DURATION_FIT,
                title="完播率偏低",
                recommendation=(
                    f"当前完播率 {avg_completion:.0%}，建议将成片时长压缩到 {project.duration_min}-"
                    f"{min(project.duration_max, 28)} 秒，并减少中段重复镜头。"
                ),
                confidence_score=0.78,
                metrics_snapshot={**metrics_base, "threshold": 0.45},
            )
        )

    if click_rate < 0.01 and total_views >= 1000:
        drafts.append(
            InsightDraft(
                insight_type=InsightType.CTA_PERFORMANCE,
                title="CTA 转化偏弱",
                recommendation="结尾 CTA 点击率低。建议强化产品英雄镜头 + 明确行动指令，并测试不同字幕样式。",
                confidence_score=0.74,
                metrics_snapshot={**metrics_base, "threshold": 0.01},
            )
        )

    if avg_engagement >= 0.05 and avg_completion >= 0.5:
        drafts.append(
            InsightDraft(
                insight_type=InsightType.ENGAGEMENT_TREND,
                title="模板表现良好",
                recommendation="当前模板互动与完播均高于基线，可作为同内容赛道复用模板，并微调字幕节奏做 A/B。",
                confidence_score=0.7,
                metrics_snapshot=metrics_base,
            )
        )

    material_fit = float((template.scores or {}).get("material_fit_score", 0.5))
    if material_fit < 0.6 and avg_engagement < 0.04:
        drafts.append(
            InsightDraft(
                insight_type=InsightType.RETENTION,
                title="素材匹配影响留存",
                recommendation="素材匹配分偏低且互动率不佳。建议补拍 PRODUCT_HERO 与 LABEL_PRINTING 镜头后重新匹配时间轴。",
                confidence_score=0.76,
                metrics_snapshot={**metrics_base, "material_fit_score": material_fit},
            )
        )

    return drafts


async def generate_template_insights(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
) -> list[TemplateInsight]:
    publications = (
        await session.execute(
            select(PublicationRecord)
            .where(PublicationRecord.project_id == project.id)
            .where(PublicationRecord.organization_id == organization_id)
            .where(PublicationRecord.deleted_at.is_(None))
        )
    ).scalars().all()
    if not publications:
        raise ValueError("At least one publication record is required")

    template_ids = {pub.template_id for pub in publications}
    if len(template_ids) != 1:
        raise ValueError("Insights generation currently supports one template per project batch")

    template = (
        await session.execute(select(Template).where(Template.id == next(iter(template_ids))))
    ).scalar_one()

    snapshots: list[PerformanceSnapshot] = []
    for publication in publications:
        loaded = (
            await session.execute(
                select(PublicationRecord)
                .options(selectinload(PublicationRecord.performance_snapshots))
                .where(PublicationRecord.id == publication.id)
            )
        ).scalar_one()
        if loaded.performance_snapshots:
            snapshots.append(max(loaded.performance_snapshots, key=lambda item: item.captured_at))

    if not snapshots:
        raise ValueError("Performance metrics are required before generating insights")

    drafts = build_insight_drafts(
        project=project,
        template=template,
        publications=publications,
        snapshots=snapshots,
    )
    if not drafts:
        drafts = [
            InsightDraft(
                insight_type=InsightType.ENGAGEMENT_TREND,
                title="继续观察",
                recommendation="当前样本量有限，建议继续收集 3-7 天数据后再优化模板。",
                confidence_score=0.55,
                metrics_snapshot={"publication_count": len(publications)},
            )
        ]

    await session.execute(
        delete(TemplateInsight)
        .where(TemplateInsight.project_id == project.id)
        .where(TemplateInsight.organization_id == organization_id)
    )

    publication_ids = [str(pub.id) for pub in publications]
    insights: list[TemplateInsight] = []
    for draft in drafts:
        insight = TemplateInsight(
            organization_id=organization_id,
            created_by=user_id,
            updated_by=user_id,
            project_id=project.id,
            template_id=template.id,
            insight_type=draft.insight_type,
            title=draft.title,
            recommendation=draft.recommendation,
            confidence_score=draft.confidence_score,
            metrics_snapshot=draft.metrics_snapshot,
            publication_ids=publication_ids,
        )
        session.add(insight)
        insights.append(insight)

    await session.flush()
    return insights
