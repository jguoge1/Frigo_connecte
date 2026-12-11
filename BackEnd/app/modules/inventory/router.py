import uuid

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.inventory.schemas import (
    InventoryItemCreate,
    InventoryItemRead,
    InventoryItemUpdate,
)

router = APIRouter(prefix="/households/{household_id}/inventory", tags=["inventory"])


@router.get("", response_model=list[InventoryItemRead])
async def list_items(household_id: uuid.UUID, expiring: bool = False) -> list[InventoryItemRead]:
    raise not_implemented("SCRUM-80")


@router.post("", response_model=InventoryItemRead, status_code=201)
async def create_item(household_id: uuid.UUID, payload: InventoryItemCreate) -> InventoryItemRead:
    raise not_implemented("SCRUM-80")


@router.patch("/{item_id}", response_model=InventoryItemRead)
async def update_item(
    household_id: uuid.UUID, item_id: uuid.UUID, payload: InventoryItemUpdate
) -> InventoryItemRead:
    """Also covers manual expiry date edits (SCRUM-23, 24)."""
    raise not_implemented("SCRUM-80")


@router.delete("/{item_id}", status_code=204)
async def remove_item(household_id: uuid.UUID, item_id: uuid.UUID, discarded: bool = False) -> None:
    """`discarded=true` records waste instead of consumption (SCRUM-88)."""
    raise not_implemented("SCRUM-80")
