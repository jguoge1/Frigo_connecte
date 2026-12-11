import uuid
from enum import StrEnum

from sqlmodel import Field, SQLModel

from app.db.base import TimestampMixin, UUIDModel


class Visibility(StrEnum):
    catalog = "catalog"  # imported reference recipes (SCRUM-100)
    private = "private"  # user-created (SCRUM-101)
    public = "public"  # V2 (SCRUM-36)


class Recipe(UUIDModel, TimestampMixin, table=True):
    __tablename__ = "recipes"

    title: str = Field(max_length=200, index=True)
    instructions: str = ""
    servings: int | None = None
    prep_minutes: int | None = None
    visibility: Visibility = Visibility.catalog
    owner_id: uuid.UUID | None = Field(default=None, foreign_key="users.id", ondelete="CASCADE")


class RecipeIngredient(UUIDModel, table=True):
    __tablename__ = "recipe_ingredients"

    recipe_id: uuid.UUID = Field(foreign_key="recipes.id", index=True, ondelete="CASCADE")
    food_type_id: uuid.UUID | None = Field(default=None, foreign_key="food_types.id")
    label: str = Field(max_length=100)
    quantity: float | None = None
    unit: str | None = Field(default=None, max_length=20)


class FavoriteRecipe(SQLModel, table=True):
    __tablename__ = "favorite_recipes"

    user_id: uuid.UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    recipe_id: uuid.UUID = Field(foreign_key="recipes.id", primary_key=True, ondelete="CASCADE")
