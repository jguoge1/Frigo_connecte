import uuid
from datetime import date
from enum import StrEnum

from sqlmodel import Field

from app.db.base import UUIDModel


class MealSlot(StrEnum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class MealPlanEntry(UUIDModel, table=True):
    """A recipe placed on the household calendar (SCRUM-104). Bundles: SCRUM-105."""

    __tablename__ = "meal_plan_entries"

    household_id: uuid.UUID = Field(foreign_key="households.id", index=True, ondelete="CASCADE")
    recipe_id: uuid.UUID = Field(foreign_key="recipes.id", ondelete="CASCADE")
    day: date = Field(index=True)
    slot: MealSlot = MealSlot.dinner
    servings: int | None = None
