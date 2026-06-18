import pytest
from httpx import AsyncClient


async def _prepare_project_with_references(client: AsyncClient, headers: dict[str, str]) -> str:
    brand = await client.post(
        "/api/v1/brands",
        headers=headers,
        json={
            "brand_name": "NIIMBOT",
            "brand_code": "NIIMBOT",
            "allowed_claims": ["手机编辑", "快速打印", "无需墨水"],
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
            "key_features": ["手机编辑", "快速打印"],
            "claims": [{"claim_text": "无需墨水", "claim_type": "ALLOWED", "approved": True}],
        },
    )
    project = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "brand_id": brand.json()["id"],
            "product_id": product.json()["id"],
            "project_name": "Home Org Campaign",
            "content_track": "HOME_ORGANIZATION",
            "target_language": "zh-CN",
        },
    )
    project_id = project.json()["id"]
    await client.post(f"/api/v1/projects/{project_id}/keywords/generate", headers=headers)
    await client.post(
        f"/api/v1/projects/{project_id}/trend-search",
        headers=headers,
        json={"platform": "YOUTUBE", "idempotency_key": "phase3-setup"},
    )
    videos = await client.get(f"/api/v1/projects/{project_id}/reference-videos", headers=headers)
    for video in videos.json()["items"][:2]:
        await client.patch(
            f"/api/v1/reference-videos/{video['id']}",
            headers=headers,
            json={"status": "SELECTED"},
        )
    return project_id


@pytest.mark.asyncio
async def test_phase3_content_pipeline(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    project_id = await _prepare_project_with_references(client, auth_headers)

    patterns = await client.post(
        f"/api/v1/projects/{project_id}/patterns/generate",
        headers=auth_headers,
    )
    assert patterns.status_code == 200
    assert patterns.json()["created_count"] >= 1

    scripts = await client.post(
        f"/api/v1/projects/{project_id}/scripts/generate",
        headers=auth_headers,
        json={"count": 1},
    )
    assert scripts.status_code == 200
    script = scripts.json()["scripts"][0]
    assert script["validation_passed"] is True
    assert len(script["segments"]) >= 4

    approved = await client.post(
        f"/api/v1/scripts/{script['id']}/approve",
        headers=auth_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    templates = await client.post(
        f"/api/v1/projects/{project_id}/templates/generate",
        headers=auth_headers,
        json={"script_id": script["id"]},
    )
    assert templates.status_code == 200
    template = templates.json()["items"][0]
    assert len(template["segments"]) >= 4

    approved_tpl = await client.post(
        f"/api/v1/templates/{template['id']}/approve",
        headers=auth_headers,
    )
    assert approved_tpl.status_code == 200

    shots = await client.get(f"/api/v1/projects/{project_id}/shot-list", headers=auth_headers)
    assert shots.status_code == 200
    assert len(shots.json()["items"]) >= 3
