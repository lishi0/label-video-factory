import io
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient

from app.media_probe import MediaProbeResult
from app.storage.local import LocalStorageBackend


def _fake_probe(_path: Path) -> MediaProbeResult:
    return MediaProbeResult(
        duration=18.5,
        width=1080,
        height=1920,
        fps=30.0,
        has_audio=True,
        codec="h264",
        orientation="PORTRAIT",
        raw={"format": {"duration": "18.5"}},
    )


async def _prepare_project_with_template(client: AsyncClient, headers: dict[str, str]) -> str:
    brand = await client.post(
        "/api/v1/brands",
        headers=headers,
        json={
            "brand_name": "NIIMBOT",
            "brand_code": "NIIMBOT",
            "allowed_claims": ["手机编辑"],
        },
    )
    product = await client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "brand_id": brand.json()["id"],
            "model_name": "B21",
            "product_code": "B21",
            "product_category": "portable_label_printer",
            "key_features": ["手机编辑"],
            "claims": [{"claim_text": "无需墨水", "claim_type": "ALLOWED", "approved": True}],
        },
    )
    project = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "brand_id": brand.json()["id"],
            "product_id": product.json()["id"],
            "project_name": "Asset Test Project",
            "content_track": "HOME_ORGANIZATION",
            "target_language": "zh-CN",
        },
    )
    project_id = project.json()["id"]
    await client.post(f"/api/v1/projects/{project_id}/keywords/generate", headers=headers)
    await client.post(
        f"/api/v1/projects/{project_id}/trend-search",
        headers=headers,
        json={"platform": "YOUTUBE", "idempotency_key": "phase4-setup"},
    )
    videos = await client.get(f"/api/v1/projects/{project_id}/reference-videos", headers=headers)
    for video in videos.json()["items"][:2]:
        await client.patch(
            f"/api/v1/reference-videos/{video['id']}",
            headers=headers,
            json={"status": "SELECTED"},
        )
    await client.post(f"/api/v1/projects/{project_id}/patterns/generate", headers=headers)
    scripts = await client.post(
        f"/api/v1/projects/{project_id}/scripts/generate",
        headers=headers,
        json={"count": 1},
    )
    script_id = scripts.json()["scripts"][0]["id"]
    await client.post(f"/api/v1/scripts/{script_id}/approve", headers=headers)
    templates = await client.post(
        f"/api/v1/projects/{project_id}/templates/generate",
        headers=headers,
        json={"script_id": script_id},
    )
    template_id = templates.json()["items"][0]["id"]
    await client.post(f"/api/v1/templates/{template_id}/approve", headers=headers)
    return project_id


@pytest.mark.asyncio
async def test_asset_upload_and_segments(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project_id = await _prepare_project_with_template(client, auth_headers)
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    files = {"file": ("product_hero_clip.mp4", io.BytesIO(b"fake-video-bytes"), "video/mp4")}
    response = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        headers=auth_headers,
        data={"tags": "PRODUCT_HERO, PORTRAIT"},
        files=files,
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["asset_number"].startswith("AST-")
    assert payload["status"] == "READY"
    assert payload["orientation"] == "PORTRAIT"
    assert payload["duration_seconds"] == 18.5
    assert len(payload["segments"]) >= 2
    assert payload["manual_tags"] == ["PRODUCT_HERO", "PORTRAIT"]

    listed = await client.get(f"/api/v1/projects/{project_id}/assets", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    asset_id = payload["id"]
    detail = await client.get(f"/api/v1/assets/{asset_id}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["segments"][0]["shot_type"]


@pytest.mark.asyncio
async def test_asset_reanalyze(client: AsyncClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    project_id = await _prepare_project_with_template(client, auth_headers)
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    upload = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        headers=auth_headers,
        files={"file": ("clip.mp4", io.BytesIO(b"video"), "video/mp4")},
    )
    asset_id = upload.json()["id"]

    reanalyze = await client.post(f"/api/v1/assets/{asset_id}/analyze", headers=auth_headers)
    assert reanalyze.status_code == 200
    assert reanalyze.json()["status"] == "READY"
    assert len(reanalyze.json()["segments"]) >= 2


@pytest.mark.asyncio
async def test_asset_analysis_service() -> None:
    from app.models import AssetType
    from app.services.asset_analysis import analyze_asset_segments, infer_tags_from_filename

    tags = infer_tags_from_filename("product_hero_demo.mp4", AssetType.VIDEO)
    assert "PRODUCT" in tags
    assert "VIDEO" in tags

    shot_tasks = [
        MagicMock(shot_type="PRODUCT_HERO", priority=90),
        MagicMock(shot_type="LABEL_PRINTING", priority=80),
    ]
    segments = analyze_asset_segments(
        duration=20.0,
        orientation="PORTRAIT",
        inferred_tags=["DEMO"],
        shot_tasks=shot_tasks,  # type: ignore[arg-type]
    )
    assert len(segments) >= 2
    assert segments[0].shot_type == "PRODUCT_HERO"


@pytest.mark.asyncio
async def test_delete_asset_blocked_when_used_in_timeline(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project_id = await _prepare_project_with_template(client, auth_headers)
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.routers.timeline.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    await client.post(
        f"/api/v1/projects/{project_id}/assets",
        headers=auth_headers,
        files={"file": ("clip.mp4", io.BytesIO(b"video"), "video/mp4")},
        data={"tags": "PRODUCT_HERO"},
    )
    await client.post(f"/api/v1/projects/{project_id}/timeline/generate", headers=auth_headers, json={})

    assets = await client.get(f"/api/v1/projects/{project_id}/assets", headers=auth_headers)
    asset_id = assets.json()["items"][0]["id"]
    deleted = await client.delete(f"/api/v1/assets/{asset_id}", headers=auth_headers)
    assert deleted.status_code == 400
