from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.rule_based import get_ai_provider
from app.models import ContentPattern, Project, Script, ScriptStatus, ShotTask, ShotTaskStatus, Template, TemplateStatus

SHOT_TYPE_MAP = {
    "HOOK": ("MESSY_STORAGE", "整理前混乱画面", 90),
    "PROBLEM": ("BEFORE", "痛点场景画面", 80),
    "PRODUCT_REVEAL": ("PRODUCT_HERO", "产品正面英雄镜头", 95),
    "PRINT_PROCESS": ("PRINT_PROCESS", "手机编辑并打印标签", 95),
    "APPLICATION": ("LABEL_APPLY", "粘贴标签并展示效果", 85),
    "CTA": ("PRODUCT_HERO", "产品结尾 CTA 镜头", 70),
}


async def generate_template_from_script(
    session: AsyncSession,
    *,
    project: Project,
    script: Script,
    organization_id: UUID,
    user_id: UUID,
) -> Template:
    if not script.validation_passed:
        raise ValueError("Script must pass validation before template generation")

    pattern = None
    if script.pattern_id:
        pattern = (
            await session.execute(select(ContentPattern).where(ContentPattern.id == script.pattern_id))
        ).scalar_one_or_none()

    provider = get_ai_provider()
    draft = await provider.generate_structured_output(
        prompt_id="template-generation",
        payload={"script": script, "project": project, "pattern": pattern},
        output_schema="TemplateDraft",
    )

    template = Template(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project.id,
        pattern_id=script.pattern_id,
        script_id=script.id,
        template_code=draft["template_code"],
        name=draft["name"],
        platform=draft["platform"],
        aspect_ratio=draft["aspect_ratio"],
        target_duration=float(draft["target_duration"]),
        segments=draft["segments"],
        audio=draft["audio"],
        branding=draft["branding"],
        status=TemplateStatus.AI_GENERATED,
        scores={
            "trend_fit_score": pattern.trend_score if pattern else 0.7,
            "brand_fit_score": pattern.brand_fit_score if pattern else 0.75,
            "material_fit_score": 0.5,
            "originality_score": 0.8,
            "conversion_fit_score": 0.7,
            "production_cost_score": 0.85,
        },
    )
    session.add(template)
    await session.flush()
    await generate_shot_tasks(session, project=project, template=template, organization_id=organization_id, user_id=user_id)
    project.current_step = max(project.current_step, 5)
    await session.flush()
    return template


async def generate_shot_tasks(
    session: AsyncSession,
    *,
    project: Project,
    template: Template,
    organization_id: UUID,
    user_id: UUID,
) -> list[ShotTask]:
    tasks: list[ShotTask] = []
    seen: set[str] = set()
    for segment in template.segments:
        purpose = segment.get("purpose", "OTHER")
        if purpose in seen:
            continue
        seen.add(purpose)
        shot_type, description, priority = SHOT_TYPE_MAP.get(
            purpose, ("OTHER", f"拍摄 {purpose} 镜头", 50)
        )
        task = ShotTask(
            organization_id=organization_id,
            created_by=user_id,
            updated_by=user_id,
            project_id=project.id,
            template_id=template.id,
            shot_type=shot_type,
            description=description,
            orientation="PORTRAIT",
            minimum_duration=float(segment.get("duration", 5)),
            preferred_duration=max(float(segment.get("duration", 5)), 8.0),
            priority=priority,
            status=ShotTaskStatus.PENDING,
        )
        session.add(task)
        tasks.append(task)

    project.current_step = max(project.current_step, 6)
    await session.flush()
    return tasks


async def generate_templates_for_project(
    session: AsyncSession,
    *,
    project: Project,
    organization_id: UUID,
    user_id: UUID,
    script_id: UUID | None = None,
) -> list[Template]:
    query = (
        select(Script)
        .options(selectinload(Script.segments))
        .where(Script.project_id == project.id)
        .where(Script.validation_passed.is_(True))
        .where(Script.deleted_at.is_(None))
    )
    if script_id:
        query = query.where(Script.id == script_id)
    scripts = (await session.execute(query)).scalars().unique().all()
    if not scripts:
        raise ValueError("No validated scripts available")

    templates: list[Template] = []
    for script in scripts:
        if script.status != ScriptStatus.APPROVED:
            script.status = ScriptStatus.APPROVED
        template = await generate_template_from_script(
            session,
            project=project,
            script=script,
            organization_id=organization_id,
            user_id=user_id,
        )
        templates.append(template)
    return templates
