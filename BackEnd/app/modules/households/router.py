from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.households.schemas import HouseholdCreate, HouseholdRead

router = APIRouter(prefix="/households", tags=["households"])


@router.get("", response_model=list[HouseholdRead])
async def list_my_households() -> list[HouseholdRead]:
    raise not_implemented("SCRUM-73")


@router.post("", response_model=HouseholdRead, status_code=201)
async def create_household(payload: HouseholdCreate) -> HouseholdRead:
    raise not_implemented("SCRUM-73")
