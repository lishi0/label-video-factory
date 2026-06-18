from __future__ import annotations

import subprocess
from pathlib import Path

from video_auto_editor.config import TargetConfig
from video_auto_editor.media import require_binary
from video_auto_editor.planner import RoughCutPlan


def write_concat_file(plan: RoughCutPlan, work_dir: Path) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    concat_path = work_dir / "concat.txt"
    lines: list[str] = []
    for clip in plan.clips:
        source = str(clip.source).replace("\\", "/").replace("'", "'\\''")
        lines.extend(
            [
                f"file '{source}'",
                f"inpoint {clip.start:.3f}",
                f"outpoint {clip.end:.3f}",
            ]
        )
    concat_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return concat_path


def build_ffmpeg_render_command(concat_file: Path, output_file: Path, target: TargetConfig) -> list[str]:
    video_filter = (
        f"scale={target.width}:{target.height}:force_original_aspect_ratio=decrease,"
        f"pad={target.width}:{target.height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1"
    )
    return [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-vf",
        video_filter,
        "-r",
        str(target.fps),
        "-c:v",
        "libx264",
        "-b:v",
        target.video_bitrate,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        target.audio_bitrate,
        "-movflags",
        "+faststart",
        str(output_file),
    ]


def render_plan(plan: RoughCutPlan, work_dir: Path, output_file: Path, target: TargetConfig) -> None:
    if not plan.clips:
        raise RuntimeError("No clips in render plan. Add source videos or relax rough_cut limits.")
    require_binary("ffmpeg")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    concat_file = write_concat_file(plan, work_dir)
    subprocess.run(build_ffmpeg_render_command(concat_file, output_file, target), check=True)
