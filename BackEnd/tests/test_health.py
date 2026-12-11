from httpx import AsyncClient


async def test_liveness(client: AsyncClient) -> None:
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_readiness(client: AsyncClient) -> None:
    r = await client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


async def test_openapi_lists_all_domains(client: AsyncClient) -> None:
    r = await client.get("/api/v1/openapi.json")
    assert r.status_code == 200
    tags = {t for op in r.json()["paths"].values() for m in op.values() for t in m["tags"]}
    assert {"inventory", "shopping", "recipes", "kits", "households"} <= tags


async def test_stub_returns_501(client: AsyncClient) -> None:
    r = await client.get("/api/v1/recipes")
    assert r.status_code == 501
