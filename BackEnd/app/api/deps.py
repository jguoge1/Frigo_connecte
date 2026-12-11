from typing import Annotated

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.db.session import get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]

# TODO(SCRUM-75): CurrentUserDep from fastapi-users.
# TODO(SCRUM-72): CurrentHouseholdDep enforcing household-scoped access.
