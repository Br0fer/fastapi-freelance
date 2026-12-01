from app.core.exceptions import UnauthorizedError, ForbiddenError
from app.modules.users.models import User, UserRole
from app.core.security import decode_token
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import session_scope

DbSession = Annotated[AsyncSession, Depends(session_scope)]
bearer = HTTPBearer()


async def get_current_user(
    db: DbSession, credentials: HTTPAuthorizationCredentials = Depends(bearer)
) -> User:
    payload = decode_token(credentials.credentials, "access")
    user = await db.get(User, int(payload["sub"]))
    if not user:
        raise UnauthorizedError("User doesnt exist")
    if not user.is_active:
        raise ForbiddenError("User is inactive")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_client(user: CurrentUser) -> User:
    if user.role != UserRole.CLIENT:
        raise ForbiddenError(detail="User must be a client")

    return user


CurrentClient = Annotated[User, Depends(get_current_client)]


async def get_current_freelancer(user: CurrentUser) -> User:
    if user.role != UserRole.FREELANCER and user.role != UserRole.ADMIN:
        raise ForbiddenError(detail="User must be a freelancer")

    return user


CurrentFreelancer = Annotated[User, Depends(get_current_freelancer)]
