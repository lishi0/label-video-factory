from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import httpx

from app.config import settings
from app.trend.sources.base import TrendSource
from app.trend.types import SearchInput, SearchResult

ISO8601_DURATION = re.compile(
    r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",
)


def parse_iso8601_duration(value: str | None) -> int | None:
    if not value:
        return None
    match = ISO8601_DURATION.fullmatch(value)
    if not match:
        return None
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


class YouTubeSource(TrendSource):
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.youtube_api_key

    async def search_videos(self, input: SearchInput) -> list[SearchResult]:
        if not self.api_key:
            raise ValueError("YOUTUBE_API_KEY is not configured")

        query = " ".join(input.keywords[:5])
        params: dict[str, str | int] = {
            "part": "snippet",
            "type": "video",
            "q": query,
            "maxResults": min(input.max_results, 50),
            "relevanceLanguage": input.language,
            "regionCode": input.region,
            "key": self.api_key,
        }
        if input.published_after:
            params["publishedAfter"] = input.published_after

        async with httpx.AsyncClient(timeout=30.0) as client:
            search_resp = await client.get(f"{self.BASE_URL}/search", params=params)
            search_resp.raise_for_status()
            search_data = search_resp.json()
            items = search_data.get("items", [])
            if not items:
                return []

            video_ids = [
                item["id"]["videoId"]
                for item in items
                if item.get("id", {}).get("videoId")
            ]
            details_resp = await client.get(
                f"{self.BASE_URL}/videos",
                params={
                    "part": "snippet,statistics,contentDetails",
                    "id": ",".join(video_ids),
                    "key": self.api_key,
                },
            )
            details_resp.raise_for_status()
            details_by_id = {item["id"]: item for item in details_resp.json().get("items", [])}

            channel_ids = {
                item.get("snippet", {}).get("channelId")
                for item in details_by_id.values()
                if item.get("snippet", {}).get("channelId")
            }
            channel_stats: dict[str, int] = {}
            if channel_ids:
                channels_resp = await client.get(
                    f"{self.BASE_URL}/channels",
                    params={
                        "part": "statistics",
                        "id": ",".join(channel_ids),
                        "key": self.api_key,
                    },
                )
                channels_resp.raise_for_status()
                for channel in channels_resp.json().get("items", []):
                    channel_stats[channel["id"]] = int(
                        channel.get("statistics", {}).get("subscriberCount", 0) or 0
                    )

        results: list[SearchResult] = []
        lowered_keywords = [kw.lower() for kw in input.keywords]
        for video_id in video_ids:
            detail = details_by_id.get(video_id)
            if not detail:
                continue
            snippet = detail.get("snippet", {})
            stats = detail.get("statistics", {})
            channel_id = snippet.get("channelId")
            title = snippet.get("title", "")
            description = snippet.get("description")
            combined = f"{title} {description or ''}".lower()
            matches = [kw for kw in lowered_keywords if kw in combined]

            published_at = None
            if snippet.get("publishedAt"):
                published_at = datetime.fromisoformat(
                    snippet["publishedAt"].replace("Z", "+00:00")
                )

            results.append(
                SearchResult(
                    platform_video_id=video_id,
                    source_url=f"https://www.youtube.com/watch?v={video_id}",
                    title=title,
                    description=description,
                    channel_id=channel_id,
                    channel_name=snippet.get("channelTitle"),
                    published_at=published_at,
                    duration_seconds=parse_iso8601_duration(
                        detail.get("contentDetails", {}).get("duration")
                    ),
                    thumbnail_url=(snippet.get("thumbnails", {}).get("high") or {}).get("url"),
                    view_count=int(stats.get("viewCount", 0) or 0),
                    like_count=int(stats.get("likeCount", 0) or 0),
                    comment_count=int(stats.get("commentCount", 0) or 0),
                    follower_count=channel_stats.get(channel_id or "", 0),
                    keyword_matches=matches,
                )
            )
        return results


class ManualReferenceSource(TrendSource):
    async def search_videos(self, input: SearchInput) -> list[SearchResult]:
        return []


def extract_youtube_video_id(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.hostname in {"youtu.be", "www.youtu.be"}:
        return parsed.path.lstrip("/") or None
    if parsed.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        if parsed.path.startswith("/shorts/"):
            return parsed.path.split("/")[2] or None
    return None


async def fetch_manual_youtube_video(url: str) -> SearchResult:
    video_id = extract_youtube_video_id(url)
    if not video_id:
        raise ValueError("Unsupported YouTube URL")

    source = YouTubeSource()
    if source.api_key:
        results = await source.search_videos(
            SearchInput(
                platform="YOUTUBE",
                keywords=[video_id],
                region="US",
                language="en",
                max_results=1,
            )
        )
        for result in results:
            if result.platform_video_id == video_id:
                return result

    return SearchResult(
        platform_video_id=video_id,
        source_url=url,
        title=f"Manual reference {video_id}",
        description=None,
        channel_id=None,
        channel_name=None,
        published_at=datetime.now(UTC),
        duration_seconds=None,
        thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        keyword_matches=[],
    )
