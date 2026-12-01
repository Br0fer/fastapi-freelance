from collections.abc import Sequence

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.modules.wallets import service
from app.modules.wallets.models import Transaction, Wallet
from app.modules.wallets.schemas import AmountRequest, TransactionRead, WalletRead

router = APIRouter(prefix="/wallets", tags=["wallets"])


@router.get(path="/me", response_model=WalletRead)
async def get_wallet(db: DbSession, user: CurrentUser) -> Wallet:
    return await service.get_wallet(db_session=db, user=user)


@router.get(path="/me/transactions", response_model=Sequence[TransactionRead])
async def get_transactions(db: DbSession, user: CurrentUser) -> Sequence[Transaction]:
    return await service.get_transactions(db_session=db, user=user)


@router.post(path="/deposit", status_code=200, response_model=WalletRead)
async def deposit(db: DbSession, user: CurrentUser, data: AmountRequest) -> Wallet:
    return await service.deposit(db_session=db, user=user, data=data)


@router.post(path="/withdraw", status_code=200, response_model=WalletRead)
async def withdraw(db: DbSession, user: CurrentUser, data: AmountRequest) -> Wallet:
    return await service.withdraw(db_session=db, user=user, data=data)
