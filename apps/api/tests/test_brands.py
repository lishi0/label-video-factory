import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_brand_crud(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    create = await client.post(
        "/api/v1/brands",
        headers=auth_headers,
        json={
            "brand_name": "NIIMBOT",
            "brand_code": "NIIMBOT",
            "primary_market": "US",
            "allowed_claims": ["手机编辑", "无需墨水"],
        },
    )
    assert create.status_code == 201
    brand = create.json()
    assert brand["brand_code"] == "NIIMBOT"

    listing = await client.get("/api/v1/brands", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    detail = await client.get(f"/api/v1/brands/{brand['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["brand_name"] == "NIIMBOT"

    updated = await client.patch(
        f"/api/v1/brands/{brand['id']}",
        headers=auth_headers,
        json={"brand_name": "NIIMBOT Pro"},
    )
    assert updated.status_code == 200
    assert updated.json()["brand_name"] == "NIIMBOT Pro"

    deleted = await client.delete(f"/api/v1/brands/{brand['id']}", headers=auth_headers)
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_brands_require_auth(client: AsyncClient) -> None:
    response = await client.get("/api/v1/brands")
    assert response.status_code == 401
