import uuid

from sqlmodel import Field

from app.db.base import TimestampMixin, UUIDModel


class ShoppingItem(UUIDModel, TimestampMixin, table=True):
    """Food or non-food entry on the household shopping list (SCRUM-95)."""

    __tablename__ = "shopping_items"

    household_id: uuid.UUID = Field(foreign_key="households.id", index=True, ondelete="CASCADE")
    food_type_id: uuid.UUID | None = Field(default=None, foreign_key="food_types.id")
    label: str = Field(max_length=100)
    quantity: float | None = None
    unit: str | None = Field(default=None, max_length=20)
    checked: bool = False
    suggested: bool = False  # added by a suggestion rule (SCRUM-93)
