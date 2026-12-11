import uuid

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.kits.schemas import DetectionBatch, DetectionResult, KitPair, KitRead

router = APIRouter(tags=["kits"])


# --- App side (user-authenticated) ---


@router.post("/households/{household_id}/kits", response_model=KitRead, status_code=201)
async def pair_kit(household_id: uuid.UUID, payload: KitPair) -> KitRead:
    raise not_implemented("SCRUM-114")


@router.get("/households/{household_id}/kits", response_model=list[KitRead])
async def list_kits(household_id: uuid.UUID) -> list[KitRead]:
    raise not_implemented("SCRUM-118")


# --- Device side (kit-token-authenticated, SCRUM-111) ---


@router.post("/kit/detections", response_model=DetectionResult)
async def push_detections(payload: DetectionBatch) -> DetectionResult:
    """V1 rule: known item in inventory -> exit, otherwise -> entry (SCRUM-81)."""
    raise not_implemented("SCRUM-78")


@router.post("/kit/heartbeat", status_code=204)
async def heartbeat() -> None:
    raise not_implemented("SCRUM-118")
