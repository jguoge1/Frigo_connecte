import uuid

from fastapi import APIRouter

from app.api.stub import not_implemented
from app.modules.files.schemas import FolderRead, StoredFileRead

router = APIRouter(prefix="/households/{household_id}/folders", tags=["files"])


@router.get("", response_model=list[FolderRead])
async def list_folders(household_id: uuid.UUID) -> list[FolderRead]:
    raise not_implemented("SCRUM-107")


@router.get("/{folder_id}/files", response_model=list[StoredFileRead])
async def list_files(household_id: uuid.UUID, folder_id: uuid.UUID) -> list[StoredFileRead]:
    raise not_implemented("SCRUM-107")
