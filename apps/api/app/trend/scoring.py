from __future__ import annotations

import math
from datetime import UTC, datetime

from app.models import ContentTrack, Product, Project
from app.trend.types import SearchResult

LABEL_PRINTER_TERMS = {
    "label maker",
    "label printer",
    "thermal printer",
    "barcode printer",
    "标签机",
    "标签打印机",
    "热敏",
    "条码",
}


def _normalize(value: float, cap: float) -> float:
    if cap <= 0:
        return 0.0
    return min(1.0, value / cap)


def score_reference(
    result: SearchResult,
    *,
    project: Project,
    product: Product,
    keywords: list[str],
) -> dict[str, float | list[str]]:
    now = datetime.now(UTC)
    published = result.published_at
    if published and published.tzinfo is None:
        published = published.replace(tzinfo=UTC)
    hours_since = max((now - published).total_seconds() / 3600, 1.0) if published else 168.0

    view_velocity = result.view_count / hours_since
    engagement_rate = (result.like_count + result.comment_count + result.share_count) / max(
        result.view_count, 1
    )
    comment_rate = result.comment_count / max(result.view_count, 1)
    channel_normalized = result.view_count / max(result.follower_count, 1)
    recency_score = _normalize(1.0 / math.log(hours_since + 2), 0.35)

    combined_text = f"{result.title} {result.description or ''}".lower()
    keyword_match = sum(1 for kw in keywords if kw.lower() in combined_text) / max(len(keywords), 1)
    product_match = 1.0 if product.model_name.lower() in combined_text else 0.0
    scenario_match = 1.0 if project.content_track.value.lower().replace("_", " ") in combined_text else 0.35
    device_match = 1.0 if any(term in combined_text for term in LABEL_PRINTER_TERMS) else 0.0

    label_printer_relevance = (
        0.35 * keyword_match
        + 0.25 * product_match
        + 0.20 * scenario_match
        + 0.20 * device_match
    )

    view_velocity_score = _normalize(view_velocity, 5000)
    engagement_score = _normalize(engagement_rate, 0.12)
    comment_score = _normalize(comment_rate, 0.03)
    channel_normalized_score = _normalize(channel_normalized, 2.0)

    trend_score = (
        0.20 * view_velocity_score
        + 0.15 * engagement_score
        + 0.10 * comment_score
        + 0.15 * recency_score
        + 0.15 * channel_normalized_score
        + 0.25 * label_printer_relevance
    )

    risk_flags: list[str] = []
    if device_match < 0.5:
        risk_flags.append("LOW_DEVICE_RELEVANCE")
    if result.view_count > 0 and engagement_rate < 0.001:
        risk_flags.append("LOW_ENGAGEMENT")
    if keyword_match == 0:
        risk_flags.append("NO_KEYWORD_MATCH")

    collection_tags: list[str] = []
    if trend_score >= 0.7:
        collection_tags.append("high_trend")
    if label_printer_relevance >= 0.65:
        collection_tags.append("high_relevance")
    if project.content_track == ContentTrack.TUTORIAL and "tutorial" in combined_text:
        collection_tags.append("tutorial")
    if project.content_track == ContentTrack.PRODUCT_REVIEW and "review" in combined_text:
        collection_tags.append("product_review")

    return {
        "view_velocity": view_velocity,
        "engagement_rate": engagement_rate,
        "relevance_score": label_printer_relevance,
        "trend_score": trend_score,
        "collection_tags": collection_tags,
        "risk_flags": risk_flags,
    }
