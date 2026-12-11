from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.users.schemas import UserRead

# Auth routes (register, login, refresh) are added by fastapi-users in SCRUM-75.
router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def read_me() -> UserRead:
    """Current user's profile (SCRUM-74)."""
    raise not_implemented("SCRUM-74")


@router.delete("/me", status_code=204)
async def delete_me() -> None:
    """GDPR account deletion (SCRUM-76)."""
    raise not_implemented("SCRUM-76")
