from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}


@dataclass(frozen=True)
class MediaFile:
    path: Path
    duration: float
    width: int
    height: int
    has_audio: bool


def require_binary(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise RuntimeError(f"Missing required command: {name}. Install FFmpeg and make sure it is available on PATH.")
    return executable


def discover_media(raw_dir: Path) -> list[Path]:
    if not raw_dir.exists():
        return []
    return sorted(path for path in raw_dir.rglob("*") if path.suffix.lower() in VIDEO_EXTENSIONS and path.is_file())


def probe_media(path: Path) -> MediaFile:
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
    video_stream = next((stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"), None)
    if not video_stream:
        raise RuntimeError(f"No video stream found in {path}")

    has_audio = any(stream.get("codec_type") == "audio" for stream in payload.get("streams", []))
    duration = float(payload.get("format", {}).get("duration", 0.0))
    return MediaFile(
        path=path,
        duration=duration,
        width=int(video_stream.get("width", 0)),
        height=int(video_stream.get("height", 0)),
        has_audio=has_audio,
    )


def analyze_directory(raw_dir: Path) -> list[MediaFile]:
    return [probe_media(path) for path in discover_media(raw_dir)]
