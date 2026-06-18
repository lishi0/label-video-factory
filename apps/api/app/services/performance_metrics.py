from __future__ import annotations


def compute_engagement_rate(
    *,
    views: int,
    likes: int,
    comments: int,
    shares: int,
) -> float:
    if views <= 0:
        return 0.0
    interactions = likes + comments + shares
    return round(min(interactions / views, 1.0), 4)
