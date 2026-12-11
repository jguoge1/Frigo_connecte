import uuid
from enum import StrEnum

from sqlmodel import Field, SQLModel

from app.db.base import TimestampMixin, UUIDModel


class Household(UUIDModel, TimestampMixin, table=True):
    __tablename__ = "households"

    name: str = Field(max_length=100)


class MemberRole(StrEnum):
    owner = "owner"
    member = "member"


class Membership(SQLModel, table=True):
    __tablename__ = "memberships"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    household_id: uuid.UUID = Field(
        foreign_key="households.id", primary_key=True, ondelete="CASCADE"
    )
    role: MemberRole = MemberRole.member
