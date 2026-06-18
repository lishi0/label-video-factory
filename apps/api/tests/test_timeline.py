import io
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient

from app.media.render import RenderClip, RenderPlan, RenderTarget, build_ffmpeg_render_command, write_concat_file
from app.storage.local import LocalStorageBackend
from tests.test_assets import _fake_probe, _prepare_project_with_template


def test_write_concat_file_uses_inpoint_and_outpoint(tmp_path: Path) -> None:
    plan = RenderPlan(
        clips=[
            RenderClip(source=Path("raw/a.mp4"), start=1.0, end=4.5),
            RenderClip(source=Path("raw/b.mp4"), start=0.0, end=2.0),
        ]
    )
    concat_path = write_concat_file(plan, tmp_path)
    content = concat_path.read_text(encoding="utf-8")
    assert "file 'raw/a.mp4'" in content
    assert "inpoint 1.000" in content
    assert "outpoint 4.500" in content


def test_build_ffmpeg_render_command_portrait_with_watermark() -> None:
    command = build_ffmpeg_render_command(
        concat_file=Path("work/concat.txt"),
        output_file=Path("output/final.mp4"),
        target=RenderTarget(width=1080, height=1920, fps=30),
        watermark_text="PREVIEW",
    )
    joined = " ".join(command)
    assert command[:4] == ["ffmpeg", "-y", "-f", "concat"]
    assert "scale=1080:1920:force_original_aspect_ratio=decrease" in joined
    assert "drawtext=text='PREVIEW'" in joined
    assert "+faststart" in command


def test_timeline_match_scoring() -> None:
    from app.models import AssetType
    from app.services.timeline_matching import score_match

    asset = MagicMock(
        orientation="PORTRAIT",
        manual_tags=["PRODUCT_HERO"],
        inferred_tags=["VIDEO"],
        asset_type=AssetType.VIDEO,
    )
    segment = MagicMock(
        shot_type="PRODUCT_HERO",
        tags=["PRODUCT_HERO", "PORTRAIT"],
        quality_score=0.9,
    )
    result = score_match(["PRODUCT_HERO", "PORTRAIT"], "PORTRAIT", asset, segment)
    assert result.score >= 0.7


@pytest.mark.asyncio
async def test_timeline_and_render_pipeline(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project_id = await _prepare_project_with_template(client, auth_headers)
    monkeypatch.setattr("app.routers.assets.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.routers.timeline.get_storage_backend", lambda: LocalStorageBackend(tmp_path))
    monkeypatch.setattr("app.media_probe.probe_media", _fake_probe)

    upload = await client.post(
        f"/api/v1/projects/{project_id}/assets",
        headers=auth_headers,
        files={"file": ("product_hero_clip.mp4", io.BytesIO(b"fake-video"), "video/mp4")},
        data={"tags": "PRODUCT_HERO, MESSY_STORAGE, LABEL_PRINTING"},
    )
    assert upload.status_code == 201

    timeline = await client.post(
        f"/api/v1/projects/{project_id}/timeline/generate",
        headers=auth_headers,
        json={},
    )
    assert timeline.status_code == 200
    payload = timeline.json()
    assert payload["version"] == 1
    assert len(payload["segments"]) >= 4
    assert payload["total_duration"] > 0

    fetched = await client.get(f"/api/v1/projects/{project_id}/timeline", headers=auth_headers)
    assert fetched.status_code == 200

    def _fake_render_plan(plan, work_dir, output_file, target, watermark_text=None, run_command=None):
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_bytes(b"fake-render-output")

    monkeypatch.setattr("app.services.render_service.render_plan", _fake_render_plan)
    monkeypatch.setattr("app.config.settings.render_output_path", str(tmp_path / "renders"))

    render = await client.post(
        f"/api/v1/timelines/{payload['id']}/render",
        headers=auth_headers,
    )
    assert render.status_code == 201
    render_payload = render.json()
    assert render_payload["status"] == "SUCCEEDED"
    assert render_payload["file_size_bytes"] == len(b"fake-render-output")
    assert render_payload["watermark_applied"] is True

    renders = await client.get(f"/api/v1/projects/{project_id}/renders", headers=auth_headers)
    assert renders.status_code == 200
    assert renders.json()["total"] == 1

    download = await client.get(
        f"/api/v1/renders/{render_payload['id']}/file",
        headers=auth_headers,
    )
    assert download.status_code == 200
