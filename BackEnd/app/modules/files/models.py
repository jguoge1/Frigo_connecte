import uuid

from sqlmodel import Field

from app.db.base import TimestampMixin, UUIDModel


class Folder(UUIDModel, TimestampMixin, table=True):
    __tablename__ = "folders"

    household_id: uuid.UUID = Field(foreign_key="households.id", index=True, ondelete="CASCADE")
    parent_id: uuid.UUID | None = Field(default=None, foreign_key="folders.id", ondelete="CASCADE")
    name: str = Field(max_length=100)


class StoredFile(UUIDModel, TimestampMixin, table=True):
    """Metadata only; bytes live in Scaleway Object Storage (SCRUM-107)."""

    __tablename__ = "stored_files"

    folder_id: uuid.UUID = Field(foreign_key="folders.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=255)
    content_type: str = Field(max_length=100)
    size_bytes: int
    storage_key: str = Field(max_length=500, unique=True)
