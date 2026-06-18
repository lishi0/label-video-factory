from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TargetConfig:
    width: int = 1920
    height: int = 1080
    fps: int = 30
    video_bitrate: str = "8M"
    audio_bitrate: str = "192k"


@dataclass
class RoughCutConfig:
    min_clip_seconds: float = 2.0
    max_clip_seconds: float = 12.0
    handle_seconds: float = 0.0
    remove_silent_segments: bool = False
    silence_threshold_db: float = -35.0
    silence_min_seconds: float = 0.8


@dataclass
class WorkflowConfig:
    project_name: str = "auto-cut"
    raw_dir: Path = Path("raw")
    work_dir: Path = Path("work")
    output_dir: Path = Path("output")
    final_filename: str = "final.mp4"
    target: TargetConfig = field(default_factory=TargetConfig)
    rough_cut: RoughCutConfig = field(default_factory=RoughCutConfig)


def load_config(path: Path) -> WorkflowConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    return WorkflowConfig(
        project_name=data.get("project_name", WorkflowConfig.project_name),
        raw_dir=Path(data.get("raw_dir", WorkflowConfig.raw_dir)),
        work_dir=Path(data.get("work_dir", WorkflowConfig.work_dir)),
        output_dir=Path(data.get("output_dir", WorkflowConfig.output_dir)),
        final_filename=data.get("final_filename", WorkflowConfig.final_filename),
        target=_merge_dataclass(TargetConfig, data.get("target", {})),
        rough_cut=_merge_dataclass(RoughCutConfig, data.get("rough_cut", {})),
    )


def _merge_dataclass(cls: type, overrides: dict[str, Any]) -> Any:
    defaults = cls()
    values = {field_name: getattr(defaults, field_name) for field_name in defaults.__dataclass_fields__}
    values.update(overrides)
    return cls(**values)
