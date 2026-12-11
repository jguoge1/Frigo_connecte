import uuid
from datetime import date, datetime

from sqlmodel import Field, SQLModel


class KitPair(SQLModel):
    serial_number: str = Field(max_length=64)
    name: str | None = None


class KitRead(SQLModel):
    id: uuid.UUID
    serial_number: str
    name: str | None
    household_id: uuid.UUID | None
    last_seen_at: datetime | None


class Detection(SQLModel):
    """One food seen by the kit. No images are sent (privacy, SCRUM-116)."""

    label: str = Field(max_length=100, description="YOLO class name")
    quantity: float = Field(default=1, gt=0)
    confidence: float = Field(ge=0, le=1)
    expiry_date: date | None = Field(default=None, description="If read on the packaging (V2)")


class DetectionBatch(SQLModel):
    """Payload sent by the Raspberry Pi after each door-open session (SCRUM-78)."""

    session_id: uuid.UUID = Field(description="Generated on the Pi; makes retries idempotent")
    captured_at: datetime
    detections: list[Detection]


class DetectionResult(SQLModel):
    accepted: int
    entries: int
    exits: int
