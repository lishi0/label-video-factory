from __future__ import annotations

from app.models import TimelineSegment


def format_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    secs = (total_ms % 60_000) // 1000
    millis = total_ms % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def build_srt_from_timeline_segments(segments: list[TimelineSegment]) -> str:
    blocks: list[str] = []
    cursor = 0.0
    index = 1
    for segment in sorted(segments, key=lambda item: item.order):
        duration = segment.output_duration
        if segment.subtitle_text and duration > 0:
            start = cursor
            end = cursor + duration
            blocks.extend(
                [
                    str(index),
                    f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}",
                    segment.subtitle_text.strip(),
                    "",
                ]
            )
            index += 1
        cursor += duration
    return "\n".join(blocks).strip() + ("\n" if blocks else "")
