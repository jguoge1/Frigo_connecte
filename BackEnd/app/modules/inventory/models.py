import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import DateTime
from sqlmodel import Field

from app.db.base import TimestampMixin, UUIDModel, utcnow


class ItemSource(StrEnum):
    manual = "manual"
    kit = "kit"
    receipt = "receipt"  # V2 (SCRUM-119)
    barcode = "barcode"  # V2 (SCRUM-122)


class InventoryItem(UUIDModel, TimestampMixin, table=True):
    __tablename__ = "inventory_items"

    household_id: uuid.UUID = Field(foreign_key="households.id", index=True, ondelete="CASCADE")
    food_type_id: uuid.UUID | None = Field(default=None, foreign_key="food_types.id")
    name: str = Field(max_length=100)
    quantity: float = 1
    unit: str | None = Field(default=None, max_length=20)
    expiry_date: date | None = Field(default=None, index=True)
    expiry_estimated: bool = True  # False once the user or OCR sets it
    source: ItemSource = ItemSource.manual


class EventKind(StrEnum):
    entry = "entry"
    exit = "exit"  # consumed / taken out
    discarded = "discarded"  # thrown away -> waste stats (SCRUM-88)


class InventoryEvent(UUIDModel, table=True):
    """Append-only history of movements (SCRUM-81, 87, 88)."""

    __tablename__ = "inventory_events"

    household_id: uuid.UUID = Field(foreign_key="households.id", index=True, ondelete="CASCADE")
    item_id: uuid.UUID | None = Field(
        default=None, foreign_key="inventory_items.id", ondelete="SET NULL"
    )
    food_type_id: uuid.UUID | None = Field(default=None, foreign_key="food_types.id")
    kit_id: uuid.UUID | None = Field(default=None, foreign_key="kits.id", ondelete="SET NULL")
    kind: EventKind
    quantity: float = 1
    source: ItemSource
    confidence: float | None = None  # YOLO score when source == kit
    occurred_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
