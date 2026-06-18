import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_org_isolation(client: AsyncClient) -> None:
    org_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "a@example.com",
            "password": "password123",
            "full_name": "A",
            "organization_name": "Org A",
        },
    )
    org_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "b@example.com",
            "password": "password123",
            "full_name": "B",
            "organization_name": "Org B",
        },
    )
    headers_a = {"Authorization": f"Bearer {org_a.json()['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b.json()['access_token']}"}

    brand = await client.post(
        "/api/v1/brands",
        headers=headers_a,
        json={"brand_name": "Secret Brand", "brand_code": "SECRET"},
    )
    brand_id = brand.json()["id"]

    forbidden = await client.get(f"/api/v1/brands/{brand_id}", headers=headers_b)
    assert forbidden.status_code == 404
