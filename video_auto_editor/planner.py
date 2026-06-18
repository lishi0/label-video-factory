from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from video_auto_editor.config import RoughCutConfig
from video_auto_editor.media import MediaFile


@dataclass(frozen=True)
class Clip:
    source: Path
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class RoughCutPlan:
    clips: list[Clip]

    @property
    def duration(self) -> float:
        return sum(clip.duration for clip in self.clips)


def build_rough_cut_plan(media_files: list[MediaFile], rough_cut: RoughCutConfig) -> RoughCutPlan:
    clips: list[Clip] = []
    for media in media_files:
        if media.duration < rough_cut.min_clip_seconds:
            continue

        cursor = 0.0
        while cursor < media.duration:
            end = min(media.duration, cursor + rough_cut.max_clip_seconds)
            if end - cursor >= rough_cut.min_clip_seconds:
                clips.append(Clip(source=media.path, start=round(cursor, 3), end=round(end, 3)))
            if end >= media.duration:
                break
            cursor = max(end - rough_cut.handle_seconds, cursor + 0.001)

    return RoughCutPlan(clips=clips)
