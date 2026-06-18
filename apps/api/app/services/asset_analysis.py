from __future__ import annotations

from dataclasses import dataclass

from app.models import AssetType, ShotTask


@dataclass(frozen=True)
class SegmentDraft:
    order: int
    start: float
    end: float
    duration: float
    shot_type: str
    tags: list[str]
    quality_score: float


def _quality_score(duration: float, orientation: str, preferred_orientation: str = "PORTRAIT") -> float:
    score = 0.5
    if duration >= 3:
        score += 0.2
    if duration >= 5:
        score += 0.1
    if orientation == preferred_orientation:
        score += 0.2
    return min(score, 1.0)


def analyze_asset_segments(
    *,
    duration: float,
    orientation: str,
    inferred_tags: list[str],
    shot_tasks: list[ShotTask],
    linked_shot_type: str | None = None,
) -> list[SegmentDraft]:
    if duration <= 0:
        return []

    shot_types = [task.shot_type for task in sorted(shot_tasks, key=lambda t: t.priority, reverse=True)]
    if linked_shot_type:
        shot_types = [linked_shot_type, *shot_types]

    if duration <= 12:
        shot_type = shot_types[0] if shot_types else "GENERIC_BROLL"
        tags = list(dict.fromkeys([shot_type, *inferred_tags]))
        return [
            SegmentDraft(
                order=0,
                start=0.0,
                end=duration,
                duration=duration,
                shot_type=shot_type,
                tags=tags,
                quality_score=_quality_score(duration, orientation),
            )
        ]

    chunk_size = 8.0
    segments: list[SegmentDraft] = []
    start = 0.0
    order = 0
    while start < duration - 0.5:
        end = min(start + chunk_size, duration)
        seg_duration = end - start
        if seg_duration < 2 and segments:
            last = segments[-1]
            segments[-1] = SegmentDraft(
                order=last.order,
                start=last.start,
                end=duration,
                duration=duration - last.start,
                shot_type=last.shot_type,
                tags=last.tags,
                quality_score=_quality_score(duration - last.start, orientation),
            )
            break
        shot_type = shot_types[order % len(shot_types)] if shot_types else "GENERIC_BROLL"
        tags = list(dict.fromkeys([shot_type, *inferred_tags]))
        segments.append(
            SegmentDraft(
                order=order,
                start=start,
                end=end,
                duration=seg_duration,
                shot_type=shot_type,
                tags=tags,
                quality_score=_quality_score(seg_duration, orientation),
            )
        )
        start = end
        order += 1

    return segments


def infer_tags_from_filename(filename: str, asset_type: AssetType) -> list[str]:
    stem = filename.rsplit(".", 1)[0].lower()
    tokens = [token for token in stem.replace("-", "_").split("_") if token]
    tags = [token.upper() for token in tokens[:5]]
    if asset_type == AssetType.VIDEO:
        tags.append("VIDEO")
    else:
        tags.append("IMAGE")
    return list(dict.fromkeys(tags))
