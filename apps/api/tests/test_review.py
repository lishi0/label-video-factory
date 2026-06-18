import io
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.services.srt import build_srt_from_timeline_segments
from app.storage.local import LocalStorageBackend
from tests.test_assets import _fake_probe, _prepare_project_with_template


def test_build_srt_from_timeline_segments() -> None:
    from types import SimpleNamespace

    segments = [
        SimpleNamespace(order=0, output_duration=3.0, subtitle_text="Hook line"),
        SimpleNamespace(order=1, output_duration=5.0, subtitle_text="Product reveal"),
    ]
    srt = build_srt_from_timeline_segments(segments)
    assert "00:00:00,000 --> 00:00:03,000" in srt
    assert "Hook line" in srt
    assert "00:00:03,000 --> 00:00:08,000" in srt
    assert "Product reveal" in srt


async def _prepare_rendered_project(
    client: AsyncClient,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> tuple[str, str]:
    project_id = await _prepare_project_with_template(client, headers)
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.routers.timeline.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    await client.post(
        f"/api/v1/projects/{project_id}/assets",
        headers=headers,
        files={"file": ("product_hero_clip.mp4", io.BytesIO(b"fake-video"), "video/mp4")},
        data={"tags": "PRODUCT_HERO, MESSY_STORAGE, LABEL_PRINTING"},
    )
    timeline = await client.post(
        f"/api/v1/projects/{project_id}/timeline/generate",
        headers=headers,
        json={},
    )
    timeline_id = timeline.json()["id"]

    def _fake_render_plan(plan, work_dir, output_file, target, watermark_text=None, run_command=None):
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_bytes(b"fake-render-output")

    monkeypatch.setattr("app.services.render_service.render_plan", _fake_render_plan)
    monkeypatch.setattr("app.config.settings.render_output_path", str(tmp_path / "renders"))

    render = await client.post(f"/api/v1/timelines/{timeline_id}/render", headers=headers)
    return project_id, render.json()["id"]


@pytest.mark.asyncio
async def test_review_export_pipeline(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project_id, render_id = await _prepare_rendered_project(client, auth_headers, monkeypatch, tmp_path)
    monkeypatch.setattr("app.config.settings.export_output_path", str(tmp_path / "exports"))

    publish = await client.post(f"/api/v1/renders/{render_id}/publish", headers=auth_headers)
    assert publish.status_code == 201
    version = publish.json()
    assert version["version_number"] == 1
    assert version["status"] == "DRAFT"

    submit = await client.post(f"/api/v1/video-versions/{version['id']}/submit-review", headers=auth_headers)
    assert submit.status_code == 200
    assert submit.json()["status"] == "IN_REVIEW"

    comment = await client.post(
        f"/api/v1/video-versions/{version['id']}/comments",
        headers=auth_headers,
        json={"timestamp_seconds": 2.5, "body": "字幕略大", "severity": "CHANGE_REQUEST"},
    )
    assert comment.status_code == 201
    assert comment.json()["resolved"] is False

    approve = await client.post(f"/api/v1/video-versions/{version['id']}/approve", headers=auth_headers)
    assert approve.status_code == 200
    assert approve.json()["status"] == "APPROVED"

    export = await client.post(f"/api/v1/video-versions/{version['id']}/export", headers=auth_headers)
    assert export.status_code == 201
    export_payload = export.json()
    assert export_payload["status"] == "SUCCEEDED"
    assert "MP4" in export_payload["manifest"]
    assert "SRT" in export_payload["manifest"]

    detail = await client.get(f"/api/v1/video-versions/{version['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "EXPORTED"
    assert len(detail.json()["comments"]) == 1

    download = await client.get(
        f"/api/v1/exports/{export_payload['id']}/download/SRT",
        headers=auth_headers,
    )
    assert download.status_code == 200
    assert "Hook" in download.text or "00:00" in download.text

    listed = await client.get(f"/api/v1/projects/{project_id}/video-versions", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


@pytest.mark.asyncio
async def test_reject_video_version(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _, render_id = await _prepare_rendered_project(client, auth_headers, monkeypatch, tmp_path)
    publish = await client.post(f"/api/v1/renders/{render_id}/publish", headers=auth_headers)
    version_id = publish.json()["id"]
    await client.post(f"/api/v1/video-versions/{version_id}/submit-review", headers=auth_headers)

    reject = await client.post(
        f"/api/v1/video-versions/{version_id}/reject",
        headers=auth_headers,
        json={"reason": "品牌露出不足"},
    )
    assert reject.status_code == 200
    assert reject.json()["status"] == "REJECTED"
    assert reject.json()["rejection_reason"] == "品牌露出不足"
