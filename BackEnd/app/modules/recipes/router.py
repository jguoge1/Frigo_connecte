import uuid

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.recipes.schemas import RecipeRead, RecipeSummary

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("", response_model=list[RecipeSummary])
async def search_recipes(q: str | None = None) -> list[RecipeSummary]:
    raise not_implemented("SCRUM-97")


@router.get("/suggestions", response_model=list[RecipeSummary])
async def suggest_recipes(household_id: uuid.UUID) -> list[RecipeSummary]:
    """Fridge-content and expiry-based suggestions via the LLM layer (SCRUM-37, 103)."""
    raise not_implemented("SCRUM-37")


@router.get("/{recipe_id}", response_model=RecipeRead)
async def get_recipe(recipe_id: uuid.UUID) -> RecipeRead:
    raise not_implemented("SCRUM-97")


@router.put("/{recipe_id}/favorite", status_code=204)
async def add_favorite(recipe_id: uuid.UUID) -> None:
    raise not_implemented("SCRUM-98")


@router.delete("/{recipe_id}/favorite", status_code=204)
async def remove_favorite(recipe_id: uuid.UUID) -> None:
    raise not_implemented("SCRUM-98")
