from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.catalog.schemas import FoodTypeRead

router = APIRouter(prefix="/food-types", tags=["catalog"])


@router.get("", response_model=list[FoodTypeRead])
async def list_food_types(q: str | None = None) -> list[FoodTypeRead]:
    raise not_implemented("SCRUM-79")
