import uuid

from sqlmodel import Field, SQLModel


class HouseholdCreate(SQLModel):
    name: str = Field(max_length=100)


class HouseholdRead(SQLModel):
    id: uuid.UUID
    name: str
