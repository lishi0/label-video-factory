from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import AuthContext, READ_ROLES, WRITE_BRAND_ROLES, WRITE_PROJECT_ROLES, require_roles
from app.models import (
    ContentPattern,
    Project,
    ReferenceVideo,
    Script,
    ScriptStatus,
    ShotTask,
    Template,
    TemplateStatus,
)
from app.schemas.ai import (
    PatternGenerateResponse,
    PatternResponse,
    ReferenceAnalysisResponse,
    ScriptGenerateRequest,
    ScriptGenerateResponse,
    ScriptResponse,
    ScriptSegmentResponse,
    ScriptUpdate,
    ShotTaskResponse,
    TemplateGenerateRequest,
    TemplateResponse,
    TemplateUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.pattern_clustering import generate_content_patterns
from app.services.reference_analysis import analyze_reference_video
from app.services.script_generation import generate_scripts_for_project
from app.services.template_generation import generate_templates_for_project

router = APIRouter(tags=["ai-content"])


def _script_response(script: Script) -> ScriptResponse:
    return ScriptResponse(
        id=script.id,
        project_id=script.project_id,
        pattern_id=script.pattern_id,
        title=script.title,
        language=script.language,
        duration=script.duration,
        hook=script.hook,
        cta=script.cta,
        claims_used=script.claims_used,
        status=script.status,
        validation_errors=script.validation_errors,
        validation_passed=script.validation_passed,
        segments=[
            ScriptSegmentResponse(
                id=seg.id,
                order=seg.order,
                start=seg.start,
                end=seg.end,
                purpose=seg.purpose,
                voiceover=seg.voiceover,
                visual_requirement=seg.visual_requirement,
                subtitle=seg.subtitle,
            )
            for seg in sorted(script.segments, key=lambda s: s.order)
        ],
        created_at=script.created_at,
    )


async def _get_project(session: AsyncSession, org_id: UUID, project_id: UUID) -> Project:
    project = (
        await session.execute(
            select(Project)
            .where(Project.id == project_id)
            .where(Project.organization_id == org_id)
            .where(Project.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.post("/reference-videos/{video_id}/analyze", response_model=ReferenceAnalysisResponse)
async def analyze_video(
    video_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ReferenceAnalysisResponse:
    video = (
        await session.execute(
            select(ReferenceVideo)
            .where(ReferenceVideo.id == video_id)
            .where(ReferenceVideo.organization_id == auth.membership.organization_id)
            .where(ReferenceVideo.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reference video not found")
    project = await _get_project(session, auth.membership.organization_id, video.project_id)
    analysis = await analyze_reference_video(
        session,
        video=video,
        project=project,
        organization_id=auth.membership.organization_id,
        user_id=auth.user.id,
    )
    await session.commit()
    await session.refresh(analysis)
    return ReferenceAnalysisResponse.model_validate(analysis)


@router.post("/projects/{project_id}/patterns/generate", response_model=PatternGenerateResponse)
async def generate_patterns(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PatternGenerateResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    patterns = await generate_content_patterns(
        session,
        project=project,
        organization_id=auth.membership.organization_id,
        user_id=auth.user.id,
    )
    await session.commit()
    for pattern in patterns:
        await session.refresh(pattern)
    return PatternGenerateResponse(
        created_count=len(patterns),
        patterns=[PatternResponse.model_validate(p) for p in patterns],
    )


@router.get("/projects/{project_id}/patterns", response_model=PaginatedResponse[PatternResponse])
async def list_patterns(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PatternResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    result = await session.execute(
        select(ContentPattern)
        .where(ContentPattern.project_id == project_id)
        .where(ContentPattern.deleted_at.is_(None))
        .order_by(ContentPattern.trend_score.desc())
    )
    items = [PatternResponse.model_validate(p) for p in result.scalars().all()]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)


@router.post("/projects/{project_id}/scripts/generate", response_model=ScriptGenerateResponse)
async def generate_scripts(
    project_id: UUID,
    payload: ScriptGenerateRequest,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ScriptGenerateResponse:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    try:
        scripts = await generate_scripts_for_project(
            session,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
            pattern_id=payload.pattern_id,
            count=payload.count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    await session.commit()
    for script in scripts:
        await session.refresh(script, attribute_names=["segments"])
    return ScriptGenerateResponse(
        created_count=len(scripts),
        scripts=[_script_response(s) for s in scripts],
    )


@router.get("/projects/{project_id}/scripts", response_model=PaginatedResponse[ScriptResponse])
async def list_scripts(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ScriptResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    result = await session.execute(
        select(Script)
        .options(selectinload(Script.segments))
        .where(Script.project_id == project_id)
        .where(Script.deleted_at.is_(None))
        .order_by(Script.created_at.desc())
    )
    scripts = result.scalars().unique().all()
    items = [_script_response(s) for s in scripts]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)


@router.patch("/scripts/{script_id}", response_model=ScriptResponse)
async def update_script(
    script_id: UUID,
    payload: ScriptUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ScriptResponse:
    script = (
        await session.execute(
            select(Script)
            .options(selectinload(Script.segments))
            .where(Script.id == script_id)
            .where(Script.organization_id == auth.membership.organization_id)
            .where(Script.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Script not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(script, field, value)
    script.updated_by = auth.user.id
    await session.commit()
    await session.refresh(script, attribute_names=["segments"])
    return _script_response(script)


@router.post("/scripts/{script_id}/approve", response_model=ScriptResponse)
async def approve_script(
    script_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> ScriptResponse:
    script = (
        await session.execute(
            select(Script)
            .options(selectinload(Script.segments))
            .where(Script.id == script_id)
            .where(Script.organization_id == auth.membership.organization_id)
            .where(Script.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Script not found")
    if not script.validation_passed:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Script failed validation")
    script.status = ScriptStatus.APPROVED
    script.updated_by = auth.user.id
    await session.commit()
    await session.refresh(script, attribute_names=["segments"])
    return _script_response(script)


@router.post("/projects/{project_id}/templates/generate", response_model=PaginatedResponse[TemplateResponse])
async def generate_templates(
    project_id: UUID,
    payload: TemplateGenerateRequest,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TemplateResponse]:
    project = await _get_project(session, auth.membership.organization_id, project_id)
    try:
        templates = await generate_templates_for_project(
            session,
            project=project,
            organization_id=auth.membership.organization_id,
            user_id=auth.user.id,
            script_id=payload.script_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    await session.commit()
    for template in templates:
        await session.refresh(template)
    items = [TemplateResponse.model_validate(t) for t in templates]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)


@router.get("/projects/{project_id}/templates", response_model=PaginatedResponse[TemplateResponse])
async def list_templates(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TemplateResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    result = await session.execute(
        select(Template)
        .where(Template.project_id == project_id)
        .where(Template.deleted_at.is_(None))
        .order_by(Template.created_at.desc())
    )
    items = [TemplateResponse.model_validate(t) for t in result.scalars().all()]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: UUID,
    payload: TemplateUpdate,
    auth: AuthContext = Depends(require_roles(*WRITE_PROJECT_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TemplateResponse:
    template = (
        await session.execute(
            select(Template)
            .where(Template.id == template_id)
            .where(Template.organization_id == auth.membership.organization_id)
            .where(Template.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if template is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(template, field, value)
    template.updated_by = auth.user.id
    await session.commit()
    await session.refresh(template)
    return TemplateResponse.model_validate(template)


@router.post("/templates/{template_id}/approve", response_model=TemplateResponse)
async def approve_template(
    template_id: UUID,
    auth: AuthContext = Depends(require_roles(*WRITE_BRAND_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> TemplateResponse:
    template = (
        await session.execute(
            select(Template)
            .where(Template.id == template_id)
            .where(Template.organization_id == auth.membership.organization_id)
            .where(Template.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if template is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    template.status = TemplateStatus.APPROVED
    template.updated_by = auth.user.id
    await session.commit()
    await session.refresh(template)
    return TemplateResponse.model_validate(template)


@router.get("/projects/{project_id}/shot-list", response_model=PaginatedResponse[ShotTaskResponse])
async def list_shot_tasks(
    project_id: UUID,
    auth: AuthContext = Depends(require_roles(*READ_ROLES)),
    session: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ShotTaskResponse]:
    await _get_project(session, auth.membership.organization_id, project_id)
    result = await session.execute(
        select(ShotTask)
        .where(ShotTask.project_id == project_id)
        .where(ShotTask.deleted_at.is_(None))
        .order_by(ShotTask.priority.desc())
    )
    items = [ShotTaskResponse.model_validate(t) for t in result.scalars().all()]
    return PaginatedResponse(items=items, total=len(items), page=1, page_size=len(items) or 1)
