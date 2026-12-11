import uuid

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.shopping.schemas import ShoppingItemCreate, ShoppingItemRead

router = APIRouter(prefix="/households/{household_id}/shopping-list", tags=["shopping"])


@router.get("", response_model=list[ShoppingItemRead])
async def list_shopping_items(household_id: uuid.UUID) -> list[ShoppingItemRead]:
    raise not_implemented("SCRUM-95")


@router.post("", response_model=ShoppingItemRead, status_code=201)
async def add_shopping_item(
    household_id: uuid.UUID, payload: ShoppingItemCreate
) -> ShoppingItemRead:
    raise not_implemented("SCRUM-95")


@router.delete("/{item_id}", status_code=204)
async def delete_shopping_item(household_id: uuid.UUID, item_id: uuid.UUID) -> None:
    raise not_implemented("SCRUM-95")
