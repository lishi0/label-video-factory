from __future__ import annotations

from app.models import Brand, Product, Script, ScriptSegment, ScriptStatus


def validate_script(
    *,
    script_data: dict,
    brand: Brand,
    product: Product,
    duration_min: float,
    duration_max: float,
) -> list[str]:
    errors: list[str] = []
    duration = float(script_data.get("duration", 0))
    if duration < duration_min or duration > duration_max:
        errors.append(f"Duration {duration}s outside allowed range {duration_min}-{duration_max}s")

    forbidden = {word.lower() for word in brand.forbidden_words}
    allowed_claims = {claim.lower() for claim in brand.allowed_claims}
    product_claims = {c.claim_text.lower() for c in product.claims if c.approved and c.claim_type.value == "ALLOWED"}

    combined_text = " ".join(
        [
            script_data.get("hook", ""),
            script_data.get("cta", ""),
            *[seg.get("voiceover", "") for seg in script_data.get("segments", [])],
            *[seg.get("subtitle", "") for seg in script_data.get("segments", [])],
        ]
    ).lower()

    for word in forbidden:
        if word and word in combined_text:
            errors.append(f"Forbidden word used: {word}")

    for claim in script_data.get("claims_used", []):
        claim_lower = claim.lower()
        if allowed_claims and claim_lower not in allowed_claims and claim_lower not in product_claims:
            if product.key_features and claim_lower not in {f.lower() for f in product.key_features}:
                errors.append(f"Unapproved claim: {claim}")

    if not script_data.get("cta"):
        errors.append("CTA is required")

    segments = script_data.get("segments", [])
    if not segments:
        errors.append("At least one segment is required")

    return errors


def build_script_entities(
    *,
    script_data: dict,
    project_id,
    organization_id,
    user_id,
    pattern_id,
    validation_errors: list[str],
) -> Script:
    passed = len(validation_errors) == 0
    script = Script(
        organization_id=organization_id,
        created_by=user_id,
        updated_by=user_id,
        project_id=project_id,
        pattern_id=pattern_id,
        title=script_data["title"],
        language=script_data["language"],
        duration=float(script_data["duration"]),
        hook=script_data["hook"],
        cta=script_data["cta"],
        claims_used=list(script_data.get("claims_used", [])),
        status=ScriptStatus.UNDER_REVIEW if passed else ScriptStatus.VALIDATION_FAILED,
        validation_errors=validation_errors,
        validation_passed=passed,
    )
    for seg in script_data.get("segments", []):
        script.segments.append(
            ScriptSegment(
                organization_id=organization_id,
                created_by=user_id,
                updated_by=user_id,
                order=int(seg["order"]),
                start=float(seg["start"]),
                end=float(seg["end"]),
                purpose=str(seg["purpose"]),
                voiceover=str(seg["voiceover"]),
                visual_requirement=str(seg["visual_requirement"]),
                subtitle=str(seg["subtitle"]),
            )
        )
    return script
