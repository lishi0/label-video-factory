import pytest
from httpx import AsyncClient


async def _seed_project(client: AsyncClient, headers: dict[str, str]) -> dict:
    brand = await client.post(
        "/api/v1/brands",
        headers=headers,
        json={"brand_name": "NIIMBOT", "brand_code": "NIIMBOT"},
    )
    product = await client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "brand_id": brand.json()["id"],
            "model_name": "B21",
            "product_code": "B21",
            "product_category": "portable_label_printer",
            "key_features": ["蓝牙连接", "热敏打印"],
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
        },
    )
    return project.json()


@pytest.mark.asyncio
async def test_generate_keywords_and_search(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    project = await _seed_project(client, auth_headers)

    generated = await client.post(
        f"/api/v1/projects/{project['id']}/keywords/generate",
        headers=auth_headers,
    )
    assert generated.status_code == 200
    assert generated.json()["created_count"] >= 5

    search = await client.post(
        f"/api/v1/projects/{project['id']}/trend-search",
        headers=auth_headers,
        json={"platform": "YOUTUBE", "idempotency_key": "test-search-1"},
    )
    assert search.status_code == 200
    body = search.json()
    assert body["status"] == "SUCCEEDED"
    assert body["result_count"] >= 1

    videos = await client.get(
        f"/api/v1/projects/{project['id']}/reference-videos",
        headers=auth_headers,
    )
    assert videos.status_code == 200
    items = videos.json()["items"]
    assert len(items) >= 1
    assert items[0]["trend_score"] > 0

    duplicate = await client.post(
        f"/api/v1/projects/{project['id']}/trend-search",
        headers=auth_headers,
        json={"platform": "YOUTUBE", "idempotency_key": "test-search-1"},
    )
    assert duplicate.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_manual_reference_and_status(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    project = await _seed_project(client, auth_headers)
    manual = await client.post(
        f"/api/v1/projects/{project['id']}/reference-videos/manual",
        headers=auth_headers,
        json={
            "source_url": "https://www.youtube.com/watch?v=manual123",
            "title": "Manual label printer demo",
            "view_count": 50000,
        },
    )
    assert manual.status_code == 201
    video_id = manual.json()["id"]

    updated = await client.patch(
        f"/api/v1/reference-videos/{video_id}",
        headers=auth_headers,
        json={"status": "SELECTED"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "SELECTED"
