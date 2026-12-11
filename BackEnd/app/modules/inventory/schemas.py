import uuid
from datetime import date

from sqlmodel import Field, SQLModel

from app.modules.inventory.models import ItemSource


class InventoryItemBase(SQLModel):
    name: str = Field(max_length=100)
    food_type_id: uuid.UUID | None = None
    quantity: float = Field(default=1, gt=0)
    unit: str | None = None
    expiry_date: date | None = None


class InventoryItemCreate(InventoryItemBase):
    pass


class InventoryItemUpdate(SQLModel):
    name: str | None = None
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = None
    expiry_date: date | None = None


class InventoryItemRead(InventoryItemBase):
    id: uuid.UUID
    household_id: uuid.UUID
    expiry_estimated: bool
    source: ItemSource
