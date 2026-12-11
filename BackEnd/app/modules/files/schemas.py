import uuid

from sqlmodel import SQLModel


class FolderRead(SQLModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str


class StoredFileRead(SQLModel):
    id: uuid.UUID
    folder_id: uuid.UUID
    name: str
    content_type: str
    size_bytes: int
