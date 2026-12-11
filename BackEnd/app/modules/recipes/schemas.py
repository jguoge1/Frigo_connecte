import uuid

from sqlmodel import SQLModel

from app.modules.recipes.models import Visibility


class IngredientRead(SQLModel):
    label: str
    food_type_id: uuid.UUID | None
    quantity: float | None
    unit: str | None


class RecipeSummary(SQLModel):
    id: uuid.UUID
    title: str
    servings: int | None
    prep_minutes: int | None
    visibility: Visibility


class RecipeRead(RecipeSummary):
    instructions: str
    ingredients: list[IngredientRead] = []
