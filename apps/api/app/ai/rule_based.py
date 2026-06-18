from __future__ import annotations

from typing import Any

from app.ai.provider import AIProvider, load_prompt
from app.models import Brand, ContentTrack, Product, Project, ReferenceVideo


TRACK_STRUCTURES: dict[str, list[str]] = {
    "HOME_ORGANIZATION": ["PROBLEM", "PRODUCT_REVEAL", "PRINT_PROCESS", "APPLICATION", "BEFORE_AFTER", "CTA"],
    "SMALL_BUSINESS": ["PROBLEM", "PRODUCT_REVEAL", "LOGO_IMPORT", "PRINT_PROCESS", "PACKAGING", "CTA"],
    "TUTORIAL": ["PROBLEM", "APP_CONNECT", "TEMPLATE_SELECT", "PRINT_PROCESS", "RESULT", "CTA"],
    "PRODUCT_REVIEW": ["HOOK", "FEATURE_LIST", "PRINT_DEMO", "COMPARISON", "VERDICT", "CTA"],
}


def _infer_hook_type(title: str, track: ContentTrack) -> str:
    lowered = title.lower()
    if "?" in title or "how" in lowered:
        return "QUESTION"
    if track == ContentTrack.HOME_ORGANIZATION:
        return "PAIN_POINT"
    if track == ContentTrack.PRODUCT_REVIEW:
        return "REVIEW_HOOK"
    return "DEMO_RESULT"


class RuleBasedAIProvider(AIProvider):
    async def generate_structured_output(
        self,
        *,
        prompt_id: str,
        payload: dict[str, Any],
        output_schema: str,
    ) -> dict[str, Any]:
        _ = load_prompt(prompt_id)
        if output_schema == "ReferenceAnalysisResult":
            return self._analyze_reference(payload)
        if output_schema == "ScriptDraft":
            return self._generate_script(payload)
        if output_schema == "TemplateDraft":
            return self._generate_template(payload)
        raise ValueError(f"Unsupported output schema: {output_schema}")

    def _analyze_reference(self, payload: dict[str, Any]) -> dict[str, Any]:
        video: ReferenceVideo = payload["video"]
        project: Project = payload["project"]
        hook_type = _infer_hook_type(video.title, project.content_track)
        story = TRACK_STRUCTURES.get(
            project.content_track.value,
            TRACK_STRUCTURES["HOME_ORGANIZATION"],
        )
        return {
            "hook": {
                "type": hook_type,
                "summary": video.title[:120],
                "duration": 2.0,
            },
            "scenario": project.content_track.value,
            "story_structure": story,
            "selling_points": ["手机编辑", "快速打印", "多种模板"],
            "proof_types": ["REAL_TIME_DEMO", "BEFORE_AFTER"],
            "shot_pacing": {"average_shot_seconds": 1.8, "first_three_seconds_cuts": 2},
            "subtitle_style": {"position": "TOP_CENTER", "density": "HIGH", "keyword_highlights": True},
            "cta_type": "STORE_CLICK",
            "risk_flags": list(video.risk_flags or []),
        }

    def _generate_script(self, payload: dict[str, Any]) -> dict[str, Any]:
        project: Project = payload["project"]
        product: Product = payload["product"]
        brand: Brand = payload["brand"]
        pattern = payload["pattern"]
        claims = payload.get("allowed_claims", [])
        duration = float(project.duration_max)
        is_zh = project.target_language.startswith("zh")

        if is_zh:
            title = f"用{product.model_name}解决{project.project_name}"
            hook = "混乱的收纳区，是不是也让你头疼？"
            cta = brand.default_cta or f"查看{product.model_name}便携标签打印机"
            segments = [
                {"order": 1, "start": 0, "end": 2.5, "purpose": "HOOK", "voiceover": hook, "visual_requirement": "混乱收纳近景", "subtitle": "收纳还在靠猜？"},
                {"order": 2, "start": 2.5, "end": 6, "purpose": "PROBLEM", "voiceover": "调料、杂物混在一起，找东西特别费时间。", "visual_requirement": "储物柜混乱画面", "subtitle": "找东西太费时间"},
                {"order": 3, "start": 6, "end": 10, "purpose": "PRODUCT_REVEAL", "voiceover": f"我用的是{brand.brand_name} {product.model_name}。", "visual_requirement": "产品英雄镜头", "subtitle": product.model_name},
                {"order": 4, "start": 10, "end": 16, "purpose": "PRINT_PROCESS", "voiceover": "手机选模板、改文字，几秒钟就能打印。", "visual_requirement": "手机编辑并打印", "subtitle": claims[0] if claims else "快速打印"},
                {"order": 5, "start": 16, "end": 22, "purpose": "APPLICATION", "voiceover": "贴上去之后，一眼就知道里面是什么。", "visual_requirement": "贴标签与整理后画面", "subtitle": "一目了然"},
                {"order": 6, "start": 22, "end": duration, "purpose": "CTA", "voiceover": cta, "visual_requirement": "产品+场景结尾", "subtitle": cta[:20]},
            ]
        else:
            title = f"Organize faster with {product.model_name}"
            hook = "Can you actually tell what's inside these containers?"
            cta = brand.default_cta or f"Shop the {product.model_name} label printer"
            segments = [
                {"order": 1, "start": 0, "end": 2.5, "purpose": "HOOK", "voiceover": hook, "visual_requirement": "Messy storage close-up", "subtitle": "Still guessing?"},
                {"order": 2, "start": 2.5, "end": 6, "purpose": "PROBLEM", "voiceover": "Unlabeled bins make every shelf harder to use.", "visual_requirement": "Cluttered pantry", "subtitle": "Hard to find things"},
                {"order": 3, "start": 6, "end": 10, "purpose": "PRODUCT_REVEAL", "voiceover": f"This is the {brand.brand_name} {product.model_name}.", "visual_requirement": "Product hero shot", "subtitle": product.model_name},
                {"order": 4, "start": 10, "end": 16, "purpose": "PRINT_PROCESS", "voiceover": "Edit on your phone and print in seconds.", "visual_requirement": "Phone edit and print", "subtitle": claims[0] if claims else "Print fast"},
                {"order": 5, "start": 16, "end": 22, "purpose": "APPLICATION", "voiceover": "Label everything and keep the space easy to scan.", "visual_requirement": "Apply labels and after shot", "subtitle": "Easy to scan"},
                {"order": 6, "start": 22, "end": duration, "purpose": "CTA", "voiceover": cta, "visual_requirement": "Product outro", "subtitle": "Shop now"},
            ]

        used_claims = [c for c in claims[:3] if c]
        return {
            "title": title,
            "language": project.target_language,
            "duration": duration,
            "hook": hook,
            "segments": segments,
            "cta": cta,
            "claims_used": used_claims,
            "pattern_name": pattern.name if pattern else "Default",
        }

    def _generate_template(self, payload: dict[str, Any]) -> dict[str, Any]:
        script = payload["script"]
        project: Project = payload["project"]
        segments = []
        for seg in script.segments:
            tags = {
                "HOOK": ["MESSY_STORAGE"],
                "PROBLEM": ["BEFORE", "MESSY_STORAGE"],
                "PRODUCT_REVEAL": ["PRODUCT_HERO", "LABEL_PRINTER"],
                "PRINT_PROCESS": ["APP_EDIT", "PRINT_PROCESS"],
                "APPLICATION": ["LABEL_APPLY", "AFTER"],
                "CTA": ["PRODUCT_HERO", "BRAND_ASSET"],
            }.get(seg.purpose, ["OTHER"])
            segments.append(
                {
                    "id": f"SEG-{seg.order:02d}",
                    "purpose": seg.purpose,
                    "start": seg.start,
                    "duration": round(seg.end - seg.start, 1),
                    "asset_requirements": {
                        "tags": tags,
                        "min_quality_score": 70,
                        "orientation": "PORTRAIT",
                    },
                    "editing": {"speed": 1.0, "transition_out": "HARD_CUT", "crop_mode": "SUBJECT_TRACK"},
                    "subtitle": {"style_id": "SUBTITLE-BOLD-01", "text": seg.subtitle},
                }
            )
        platform = project.platforms[0] if project.platforms else "TIKTOK"
        return {
            "template_code": f"TPL-{project.content_track.value[:4]}-001",
            "name": f"{script.title} 模板",
            "platform": platform,
            "aspect_ratio": project.aspect_ratios[0] if project.aspect_ratios else "9:16",
            "target_duration": script.duration,
            "segments": segments,
            "audio": {
                "voiceover_required": True,
                "music_required": True,
                "music_policy": "LICENSED_ONLY",
                "target_lufs": -14,
            },
            "branding": {"logo_position": "TOP_RIGHT", "outro_asset_id": None},
        }


def get_ai_provider() -> AIProvider:
    return RuleBasedAIProvider()
