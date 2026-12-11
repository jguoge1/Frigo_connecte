import uuid

from sqlmodel import SQLModel


class UserRead(SQLModel):
    id: uuid.UUID
    email: str
    display_name: str | None
