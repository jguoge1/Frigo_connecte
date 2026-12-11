import uuid

from sqlmodel import SQLModel


class FoodTypeRead(SQLModel):
    id: uuid.UUID
    name: str
    category: str | None
    default_shelf_life_days: int | None
