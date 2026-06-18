from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class SearchInput:
    platform: str
    keywords: list[str]
    region: str
    language: str
    published_after: str | None = None
    published_before: str | None = None
    max_results: int = 25
    category: str | None = None


@dataclass
class SearchResult:
    platform_video_id: str
    source_url: str
    title: str
    description: str | None
    channel_id: str | None
    channel_name: str | None
    published_at: datetime | None
    duration_seconds: int | None
    thumbnail_url: str | None
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    share_count: int = 0
    follower_count: int = 0
    keyword_matches: list[str] = field(default_factory=list)
