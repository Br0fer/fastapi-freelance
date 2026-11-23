from datetime import datetime, timezone
from app.modules.auth.models import RefreshToken
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.users.models import User
from app.modules.wallets.models import Wallet
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from app.core.exceptions import ConflictError, UnauthorizedError, ForbiddenError
from app.modules.auth.schemas import RegisterRequest, LoginRequest, TokenPair, RefreshRequest

async def _token_pair(db_session: AsyncSession, user: User) -> TokenPair:
    new_access_token = create_access_token(user.id)
    new_refresh_token = create_refresh_token(user.id)
    decoded_token = decode_token(new_refresh_token, "refresh")

    refresh_token = RefreshToken(user_id=user.id,
        jti=decoded_token["jti"],
        expires_at=datetime.fromtimestamp(decoded_token["exp"], tz=timezone.utc)
    )

    db_session.add(refresh_token)

    return TokenPair(access_token=new_access_token, refresh_token=new_refresh_token)

async def register(db_session: AsyncSession, data: RegisterRequest) -> User:
    existing_email = await db_session.execute(select(User).where(User.email == data.email))
    if existing_email.scalar_one_or_none() is not None:
        raise ConflictError("Email already registered")

    existing_username = await db_session.execute(select(User).where(User.username == data.username))
    if existing_username.scalar_one_or_none() is not None:
        raise ConflictError("Username already registered")

    hashed_password=hash_password(data.password)
    user = User(email=data.email, username=data.username, hashed_password=hashed_password, role=data.role)

    wallet = Wallet(user=user)
    db_session.add_all([user, wallet])

    await db_session.commit()
    return user

async def login(db_session: AsyncSession, data: LoginRequest) -> TokenPair:
    result = await db_session.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password")
    if not user.is_active:
        raise ForbiddenError("User is inactive")

    token_pair = await _token_pair(db_session, user)
    await db_session.commit()

    return token_pair



async def refresh(db_session: AsyncSession, data: RefreshRequest) -> TokenPair:
    decoded_token = decode_token(data.refresh_token, "refresh")
    stmt = select(RefreshToken).where(RefreshToken.jti==decoded_token["jti"]).with_for_update()
    get_refresh_token = await db_session.execute(stmt)
    existing_refresh_token = get_refresh_token.scalar_one_or_none()
    if existing_refresh_token is None:
        raise UnauthorizedError("Refresh token doesn't match")
    if existing_refresh_token.revoked_at is not None:
        raise UnauthorizedError("Refresh token already revoked")
    if existing_refresh_token.expires_at < datetime.now(tz=timezone.utc):
        raise UnauthorizedError("Refresh token expired")

    get_user = await db_session.execute(select(User).where(User.id == existing_refresh_token.user_id))
    user = get_user.scalar_one_or_none()
    if user is None:
        raise UnauthorizedError("User doesnt exist")
    if not user.is_active:
        raise ForbiddenError("User is inactive")

    existing_refresh_token.revoked_at = datetime.now(tz=timezone.utc)

    token_pair = await _token_pair(db_session, user)

    await db_session.commit()

    return token_pair

async def logout(db_session: AsyncSession, data: RefreshRequest) -> None:
    decoded_token = decode_token(data.refresh_token, "refresh")
    stmt = select(RefreshToken).where(RefreshToken.jti==decoded_token["jti"]).with_for_update()
    get_refresh_token = await db_session.execute(stmt)
    existing_refresh_token = get_refresh_token.scalar_one_or_none()
    if existing_refresh_token is None:
        raise UnauthorizedError("Refresh token doesn't match")
    if existing_refresh_token.revoked_at is not None:
        return

    existing_refresh_token.revoked_at = datetime.now(tz=timezone.utc)

    await db_session.commit()
