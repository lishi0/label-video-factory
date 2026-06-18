import pytest
from httpx import AsyncClient


async def _create_brand(client: AsyncClient, headers: dict[str, str]) -> dict:
    response = await client.post(
        "/api/v1/brands",
        headers=headers,
        json={"brand_name": "NIIMBOT", "brand_code": "NIIMBOT"},
    )
    assert response.status_code == 201
    return response.json()


async def _create_product(client: AsyncClient, headers: dict[str, str], brand_id: str) -> dict:
    response = await client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "brand_id": brand_id,
            "model_name": "B21",
            "product_code": "B21",
            "product_category": "portable_label_printer",
            "key_features": ["蓝牙连接", "热敏打印"],
            "claims": [
                {"claim_text": "无需墨水", "claim_type": "ALLOWED", "approved": True},
            ],
        },
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.asyncio
async def test_project_number_and_steps(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    brand = await _create_brand(client, auth_headers)
    product = await _create_product(client, auth_headers, brand["id"])

    create = await client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "project_name": "家庭收纳推广",
            "content_track": "HOME_ORGANIZATION",
            "campaign_goal": "AWARENESS",
        },
    )
    assert create.status_code == 201
    project = create.json()
    assert project["project_number"].startswith("LP-")
    assert "NIIMBOT" in project["project_number"]
    assert "B21" in project["project_number"]
    assert len(project["steps"]) == 11
    assert project["steps"][0]["status"] == "active"

    second = await client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "project_name": "第二个项目",
            "content_track": "HOME_ORGANIZATION",
        },
    )
    assert second.status_code == 201
    assert second.json()["project_number"].endswith("-002")

    updated = await client.patch(
        f"/api/v1/projects/{project['id']}",
        headers=auth_headers,
        json={"project_name": "家庭收纳推广（修订）"},
    )
    assert updated.status_code == 200
    assert updated.json()["project_name"] == "家庭收纳推广（修订）"

    deleted = await client.delete(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert deleted.status_code == 204
