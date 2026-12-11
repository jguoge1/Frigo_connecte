import uuid
from datetime import date

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.meal_plans.schemas import MealPlanEntryCreate, MealPlanEntryRead

router = APIRouter(prefix="/households/{household_id}/meal-plan", tags=["meal plans"])


@router.get("", response_model=list[MealPlanEntryRead])
async def list_entries(household_id: uuid.UUID, start: date, end: date) -> list[MealPlanEntryRead]:
    raise not_implemented("SCRUM-104")


@router.post("", response_model=MealPlanEntryRead, status_code=201)
async def add_entry(household_id: uuid.UUID, payload: MealPlanEntryCreate) -> MealPlanEntryRead:
    raise not_implemented("SCRUM-104")
