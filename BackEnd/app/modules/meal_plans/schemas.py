import uuid
from datetime import date

from sqlmodel import SQLModel

from app.modules.meal_plans.models import MealSlot


class MealPlanEntryCreate(SQLModel):
    recipe_id: uuid.UUID
    day: date
    slot: MealSlot = MealSlot.dinner
    servings: int | None = None


class MealPlanEntryRead(MealPlanEntryCreate):
    id: uuid.UUID
