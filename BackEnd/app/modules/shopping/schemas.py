import uuid

from sqlmodel import Field, SQLModel


class ShoppingItemCreate(SQLModel):
    label: str = Field(max_length=100)
    food_type_id: uuid.UUID | None = None
    quantity: float | None = None
    unit: str | None = None


class ShoppingItemRead(ShoppingItemCreate):
    id: uuid.UUID
    checked: bool
    suggested: bool
