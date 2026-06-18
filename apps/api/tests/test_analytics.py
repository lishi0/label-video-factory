from pathlib import Path

import pytest
from httpx import AsyncClient

from app.services.insight_generation import build_insight_drafts
from app.services.performance_metrics import compute_engagement_rate
from app.storage.local import LocalStorageBackend
from tests.test_assets import _fake_probe
from tests.test_review import _prepare_rendered_project


def test_compute_engagement_rate() -> None:
    rate = compute_engagement_rate(views=1000, likes=20, comments=5, shares=3)
    assert rate == 0.028


def test_build_insight_drafts_low_engagement() -> None:
    from types import SimpleNamespace

    project = SimpleNamespace(duration_min=15, duration_max=35)
    template = SimpleNamespace(template_code="TPL-HOME-001", scores={"material_fit_score": 0.5})
    publications = [SimpleNamespace(id="pub-1")]
    snapshots = [
        SimpleNamespace(
            engagement_rate=0.02,
            completion_rate=0.35,
            views=5000,
            link_clicks=10,
        )
    ]
    drafts = build_insight_drafts(
        project=project,
        template=template,
        publications=publications,
        snapshots=snapshots,
    )
    types = {draft.insight_type.value for draft in drafts}
    assert "HOOK_STRENGTH" in types
    assert "DURATION_FIT" in types


async def _prepare_exported_version(
    client: AsyncClient,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> tuple[str, str]:
    project_id, render_id = await _prepare_rendered_project(client, headers, monkeypatch, tmp_path)
    monkeypatch.setattr("app.config.settings.export_output_path", str(tmp_path / "exports"))

    publish = await client.post(f"/api/v1/renders/{render_id}/publish", headers=headers)
    version_id = publish.json()["id"]
    await client.post(f"/api/v1/video-versions/{version_id}/submit-review", headers=headers)
    await client.post(f"/api/v1/video-versions/{version_id}/approve", headers=headers)
    export = await client.post(f"/api/v1/video-versions/{version_id}/export", headers=headers)
    assert export.status_code == 201
    return project_id, version_id


@pytest.mark.asyncio
async def test_analytics_pipeline(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.routers.timeline.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    project_id, version_id = await _prepare_exported_version(client, auth_headers, monkeypatch, tmp_path)

    publication = await client.post(
        f"/api/v1/projects/{project_id}/publications",
        headers=auth_headers,
        json={
            "video_version_id": version_id,
            "platform": "TIKTOK",
            "published_url": "https://www.tiktok.com/@brand/video/123456",
        },
    )
    assert publication.status_code == 201
    publication_id = publication.json()["id"]

    metrics = await client.post(
        f"/api/v1/publications/{publication_id}/metrics",
        headers=auth_headers,
        json={
            "views": 12000,
            "likes": 180,
            "comments": 42,
            "shares": 25,
            "link_clicks": 60,
            "conversions": 8,
            "completion_rate": 0.38,
        },
    )
    assert metrics.status_code == 201
    assert metrics.json()["engagement_rate"] > 0

    summary = await client.get(f"/api/v1/projects/{project_id}/analytics/summary", headers=auth_headers)
    assert summary.status_code == 200
    assert summary.json()["publication_count"] == 1
    assert summary.json()["total_views"] == 12000

    insights = await client.post(
        f"/api/v1/projects/{project_id}/analytics/insights/generate",
        headers=auth_headers,
    )
    assert insights.status_code == 200
    assert insights.json()["total"] >= 1

    listed = await client.get(f"/api/v1/projects/{project_id}/analytics/insights", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    pubs = await client.get(f"/api/v1/projects/{project_id}/publications", headers=auth_headers)
    assert pubs.status_code == 200
    assert pubs.json()["items"][0]["latest_metrics"] is not None


@pytest.mark.asyncio
async def test_publication_requires_exported_version(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.routers.timeline.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    project_id, render_id = await _prepare_rendered_project(client, auth_headers, monkeypatch, tmp_path)
    publish = await client.post(f"/api/v1/renders/{render_id}/publish", headers=auth_headers)
    version_id = publish.json()["id"]

    response = await client.post(
        f"/api/v1/projects/{project_id}/publications",
        headers=auth_headers,
        json={
            "video_version_id": version_id,
            "platform": "TIKTOK",
            "published_url": "https://www.tiktok.com/@brand/video/999",
        },
    )
    assert response.status_code == 400
