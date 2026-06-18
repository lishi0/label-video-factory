from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MediaProbeResult:
    duration: float
    width: int
    height: int
    fps: float
    has_audio: bool
    codec: str
    orientation: str
    raw: dict


def require_binary(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise RuntimeError(f"Missing required command: {name}. Install FFmpeg and ensure it is on PATH.")
    return executable


def _orientation(width: int, height: int) -> str:
    if width == height:
        return "SQUARE"
    return "PORTRAIT" if height > width else "LANDSCAPE"


def probe_media(path: Path) -> MediaProbeResult:
    require_binary("ffprobe")
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    video_stream = next(
        (stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"),
        None,
    )
    if not video_stream:
        raise RuntimeError(f"No video stream found in {path}")

    has_audio = any(stream.get("codec_type") == "audio" for stream in payload.get("streams", []))
    duration = float(payload.get("format", {}).get("duration", 0.0))
    width = int(video_stream.get("width", 0))
    height = int(video_stream.get("height", 0))
    fps_raw = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate") or "0/1"
    if isinstance(fps_raw, str) and "/" in fps_raw:
        num, den = fps_raw.split("/", 1)
        fps = float(num) / float(den or 1)
    else:
        fps = float(fps_raw or 0)

    return MediaProbeResult(
        duration=duration,
        width=width,
        height=height,
        fps=round(fps, 3),
        has_audio=has_audio,
        codec=str(video_stream.get("codec_name") or "unknown"),
        orientation=_orientation(width, height),
        raw={
            "format": payload.get("format", {}),
            "video_stream": {
                "codec_name": video_stream.get("codec_name"),
                "width": width,
                "height": height,
                "avg_frame_rate": fps_raw,
            },
        },
    )
