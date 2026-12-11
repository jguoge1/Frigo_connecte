from sqlmodel import Field

from app.db.base import TimestampMixin, UUIDModel


class User(UUIDModel, TimestampMixin, table=True):
    """Field set matches what fastapi-users expects (SCRUM-75)."""

    __tablename__ = "users"

    email: str = Field(max_length=320, unique=True, index=True)
    hashed_password: str = Field(max_length=1024)
    is_active: bool = True
    is_superuser: bool = False
    is_verified: bool = False
    display_name: str | None = Field(default=None, max_length=100)
