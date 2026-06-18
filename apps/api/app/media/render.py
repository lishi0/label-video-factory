from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.config import settings
from app.media_probe import require_binary


@dataclass(frozen=True)
class RenderClip:
    source: Path
    start: float
    end: float
    is_image: bool = False

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class RenderTarget:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    video_bitrate: str = "8M"
    audio_bitrate: str = "192k"


@dataclass(frozen=True)
class RenderPlan:
    clips: list[RenderClip]

    @property
    def duration(self) -> float:
        return sum(clip.duration for clip in self.clips)


def write_concat_file(plan: RenderPlan, work_dir: Path) -> Path:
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


def build_ffmpeg_render_command(
    concat_file: Path,
    output_file: Path,
    target: RenderTarget,
    *,
    watermark_text: str | None = None,
) -> list[str]:
    scale_pad = (
        f"scale={target.width}:{target.height}:force_original_aspect_ratio=decrease,"
        f"pad={target.width}:{target.height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1"
    )
    if watermark_text:
        escaped = watermark_text.replace(":", r"\:").replace("'", r"\'")
        fontfile = settings.render_watermark_fontfile.strip()
        font_clause = f":fontfile='{fontfile.replace(chr(92), '/').replace(':', r'\:')}'" if fontfile else ""
        video_filter = (
            f"{scale_pad},drawtext=text='{escaped}'{font_clause}:fontcolor=white:fontsize=36:"
            "box=1:boxcolor=black@0.5:boxborderw=4:x=(w-text_w)/2:y=h-th-80"
        )
    else:
        video_filter = scale_pad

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


def render_plan(
    plan: RenderPlan,
    work_dir: Path,
    output_file: Path,
    target: RenderTarget,
    *,
    watermark_text: str | None = None,
    run_command=None,
) -> None:
    import subprocess

    if not plan.clips:
        raise RuntimeError("No clips in render plan.")
    require_binary("ffmpeg")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    concat_file = write_concat_file(plan, work_dir)
    command = build_ffmpeg_render_command(concat_file, output_file, target, watermark_text=watermark_text)
    runner = run_command or subprocess.run
    runner(command, check=True)
