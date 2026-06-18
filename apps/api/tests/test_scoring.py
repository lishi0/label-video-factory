
from app.models import ContentTrack, Project
from app.trend.scoring import score_reference
from app.trend.types import SearchResult


def test_score_reference_prefers_label_printer_content() -> None:
    project = Project(
        project_number="LP-TEST",
        brand_id=None,  # type: ignore[arg-type]
        product_id=None,  # type: ignore[arg-type]
        project_name="Test",
        content_track=ContentTrack.HOME_ORGANIZATION,
        campaign_goal="AWARENESS",  # type: ignore[arg-type]
        organization_id=None,  # type: ignore[arg-type]
    )
    from app.models import Product

    product = Product(
        brand_id=None,  # type: ignore[arg-type]
        model_name="B21",
        product_code="B21",
        product_category="portable_label_printer",
        organization_id=None,  # type: ignore[arg-type]
    )
    relevant = SearchResult(
        platform_video_id="1",
        source_url="https://example.com/1",
        title="Portable label printer pantry organization",
        description="Thermal label maker for home organization",
        channel_id="c1",
        channel_name="Labels",
        published_at=None,
        duration_seconds=30,
        thumbnail_url=None,
        view_count=100_000,
        like_count=5_000,
        comment_count=400,
        follower_count=20_000,
        keyword_matches=["label printer"],
    )
    irrelevant = SearchResult(
        platform_video_id="2",
        source_url="https://example.com/2",
        title="Cooking pasta",
        description="Recipe only",
        channel_id="c2",
        channel_name="Food",
        published_at=None,
        duration_seconds=60,
        thumbnail_url=None,
        view_count=1_000_000,
        like_count=2_000,
        comment_count=50,
        follower_count=800_000,
        keyword_matches=[],
    )

    relevant_score = score_reference(relevant, project=project, product=product, keywords=["label printer"])["trend_score"]
    irrelevant_score = score_reference(irrelevant, project=project, product=product, keywords=["label printer"])["trend_score"]
    assert relevant_score > irrelevant_score
