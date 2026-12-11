import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.v1.router import api_router
from app.core.config import Settings, settings
from app.fake.router import fake_router
from app.fake.store import HOUSEHOLD_ID, fake_id, store
from app.main import create_app

INVENTORY = f"/api/v1/households/{HOUSEHOLD_ID}/inventory"


@pytest.fixture
async def fake_client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(settings, "fake_data", True)
    store.reset()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def _contract(router: APIRouter) -> dict[tuple[str, str], dict[str, Any]]:
    """What a client sees of each operation: parameters, body, responses (with schemas)."""
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    spec = app.openapi()
    ops = {
        (path, method): {k: op.get(k) for k in ("tags", "parameters", "requestBody", "responses")}
        for path, methods in spec["paths"].items()
        for method, op in methods.items()
    }
    return {"ops": ops, "schemas": spec.get("components", {}).get("schemas", {})}


def test_fake_api_matches_real_contract() -> None:
    """The fake routes must stay a drop-in for the real ones: update app/fake/router.py."""
    assert _contract(fake_router) == _contract(api_router)


def test_fake_data_refused_in_prod() -> None:
    with pytest.raises(ValueError, match="FAKE_DATA"):
        Settings(environment="prod", fake_data=True)


async def test_ready_without_database(fake_client: AsyncClient) -> None:
    r = await fake_client.get("/health/ready")
    assert r.json() == {"status": "ok", "database": "fake"}


async def test_inventory_crud(fake_client: AsyncClient) -> None:
    r = await fake_client.get(INVENTORY)
    assert r.status_code == 200
    start = len(r.json())

    r = await fake_client.post(INVENTORY, json={"name": "Kiwi", "quantity": 3})
    assert r.status_code == 201
    kiwi = r.json()
    assert kiwi["source"] == "manual"

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    r = await fake_client.patch(f"{INVENTORY}/{kiwi['id']}", json={"expiry_date": tomorrow})
    assert r.json()["expiry_date"] == tomorrow

    r = await fake_client.delete(f"{INVENTORY}/{kiwi['id']}")
    assert r.status_code == 204
    assert len((await fake_client.get(INVENTORY)).json()) == start


async def test_expiring_filter(fake_client: AsyncClient) -> None:
    items = (await fake_client.get(INVENTORY, params={"expiring": True})).json()
    limit = date.today() + timedelta(days=settings.expiry_warning_days)
    assert items
    assert all(date.fromisoformat(i["expiry_date"]) <= limit for i in items)


async def test_unknown_household_is_404(fake_client: AsyncClient) -> None:
    r = await fake_client.get(f"/api/v1/households/{uuid.uuid4()}/inventory")
    assert r.status_code == 404


async def test_recipe_search_ignores_accents(fake_client: AsyncClient) -> None:
    r = await fake_client.get("/api/v1/recipes", params={"q": "PATES"})
    assert [x["title"] for x in r.json()] == ["Pâtes à la crème et au jambon"]


async def test_kit_detections_v1_rule(fake_client: AsyncClient) -> None:
    batch = {
        "session_id": str(uuid.uuid4()),
        "captured_at": "2026-11-23T18:04:00+01:00",
        "detections": [
            {"label": "yaourt", "quantity": 1, "confidence": 0.9},  # in the fridge -> exit
            {"label": "pomme", "quantity": 2, "confidence": 0.8},  # new -> entry
        ],
    }
    r = await fake_client.post("/api/v1/kit/detections", json=batch)
    assert r.json() == {"accepted": 2, "entries": 1, "exits": 1}

    # A retried batch is not applied twice.
    again = await fake_client.post("/api/v1/kit/detections", json=batch)
    assert again.json() == r.json()

    items = {i["name"]: i for i in (await fake_client.get(INVENTORY)).json()}
    assert items["Yaourt nature"]["quantity"] == 3
    assert items["pomme"]["source"] == "kit"
    assert items["pomme"]["expiry_estimated"] is True


async def test_reset_restores_seed(fake_client: AsyncClient) -> None:
    item_id = fake_id("inventory_item", "Jambon")
    await fake_client.delete(f"{INVENTORY}/{item_id}")
    assert (await fake_client.post("/fake/reset")).status_code == 204
    names = [i["name"] for i in (await fake_client.get(INVENTORY)).json()]
    assert "Jambon" in names
