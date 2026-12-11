import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field

from app.db.base import TimestampMixin, UUIDModel


class Kit(UUIDModel, TimestampMixin, table=True):
    """A camera kit. Paired to a household by serial number (SCRUM-114)."""

    __tablename__ = "kits"

    serial_number: str = Field(max_length=64, unique=True, index=True)
    household_id: uuid.UUID | None = Field(
        default=None, foreign_key="households.id", ondelete="SET NULL"
    )
    name: str | None = Field(default=None, max_length=100)
    token_hash: str | None = Field(default=None, max_length=255)  # SCRUM-111
    firmware_version: str | None = Field(default=None, max_length=50)  # SCRUM-113
    last_seen_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
