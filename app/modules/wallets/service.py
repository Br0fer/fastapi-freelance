from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    InsufficientFundsError,
    InvalidStateError,
    NotFoundError,
)
from app.modules.tasks.models import Task
from app.modules.users.models import User
from app.modules.wallets.models import Transaction, TransactionType, Wallet
from app.modules.wallets.schemas import AmountRequest


async def _lock_wallet(db_session: AsyncSession, user_id: int) -> Wallet:
    db_wallet = await db_session.execute(
        select(Wallet)
        .where(Wallet.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    wallet = db_wallet.scalar_one_or_none()
    if wallet is None:
        raise NotFoundError(detail="Wallet doesn't exist")

    return wallet


def _add_transaction(
    db_session: AsyncSession,
    wallet: Wallet,
    type: TransactionType,
    amount: int,
    task_id: int | None = None,
) -> Transaction:
    transaction = Transaction(
        wallet_id=wallet.id,
        task_id=task_id,
        type=type,
        amount=amount,
        balance_after=wallet.balance,
        frozen_after=wallet.frozen,
    )

    db_session.add(transaction)

    return transaction


async def _held_amount(db_session: AsyncSession, wallet: Wallet, task_id: int) -> int:
    db_transactions = await db_session.execute(
        select(Transaction).where(
            Transaction.wallet_id == wallet.id, Transaction.task_id == task_id
        )
    )
    held = 0
    for transaction in db_transactions.scalars().all():
        if transaction.type == TransactionType.HOLD:
            held += transaction.amount
        elif transaction.type in (TransactionType.RELEASE, TransactionType.REFUND):
            held -= transaction.amount

    return held


async def get_wallet(db_session: AsyncSession, user: User) -> Wallet:
    db_wallet = await db_session.execute(
        select(Wallet).where(Wallet.user_id == user.id)
    )
    wallet = db_wallet.scalar_one_or_none()
    if wallet is None:
        raise NotFoundError(detail="Wallet doesn't exist")

    return wallet


async def get_transactions(
    db_session: AsyncSession, user: User
) -> Sequence[Transaction]:
    wallet = await get_wallet(db_session=db_session, user=user)
    db_transactions = await db_session.execute(
        select(Transaction)
        .where(Transaction.wallet_id == wallet.id)
        .order_by(Transaction.id.desc())
    )
    transactions = db_transactions.scalars().all()

    return transactions


async def deposit(db_session: AsyncSession, user: User, data: AmountRequest) -> Wallet:
    wallet = await _lock_wallet(db_session=db_session, user_id=user.id)
    wallet.balance += data.amount
    _add_transaction(
        db_session=db_session,
        wallet=wallet,
        type=TransactionType.DEPOSIT,
        amount=data.amount,
    )

    await db_session.commit()

    return wallet


async def withdraw(db_session: AsyncSession, user: User, data: AmountRequest) -> Wallet:
    wallet = await _lock_wallet(db_session=db_session, user_id=user.id)
    if wallet.balance < data.amount:
        raise InsufficientFundsError(detail="Not enough money on the balance")
    wallet.balance -= data.amount
    _add_transaction(
        db_session=db_session,
        wallet=wallet,
        type=TransactionType.WITHDRAWAL,
        amount=data.amount,
    )

    await db_session.commit()

    return wallet


async def hold(db_session: AsyncSession, task: Task) -> Wallet:
    wallet = await _lock_wallet(db_session=db_session, user_id=task.client_id)
    held = await _held_amount(db_session=db_session, wallet=wallet, task_id=task.id)
    if held > 0:
        raise InvalidStateError(detail="Money for this task is already frozen")
    if wallet.balance < task.budget:
        raise InsufficientFundsError(detail="Not enough money on the balance")
    wallet.balance -= task.budget
    wallet.frozen += task.budget
    _add_transaction(
        db_session=db_session,
        wallet=wallet,
        type=TransactionType.HOLD,
        amount=task.budget,
        task_id=task.id,
    )

    return wallet


async def release(db_session: AsyncSession, task: Task) -> Wallet:
    if task.freelancer_id is None:
        raise InvalidStateError(detail="Task doesn't have a freelancer")
    wallets = {}
    for user_id in sorted({task.client_id, task.freelancer_id}):
        wallets[user_id] = await _lock_wallet(db_session=db_session, user_id=user_id)
    client_wallet = wallets[task.client_id]
    freelancer_wallet = wallets[task.freelancer_id]

    held = await _held_amount(
        db_session=db_session, wallet=client_wallet, task_id=task.id
    )
    if held <= 0:
        raise InvalidStateError(detail="No frozen money for this task")

    client_wallet.frozen -= held
    _add_transaction(
        db_session=db_session,
        wallet=client_wallet,
        type=TransactionType.RELEASE,
        amount=held,
        task_id=task.id,
    )
    freelancer_wallet.balance += held
    _add_transaction(
        db_session=db_session,
        wallet=freelancer_wallet,
        type=TransactionType.PAYOUT,
        amount=held,
        task_id=task.id,
    )

    return client_wallet


async def refund(db_session: AsyncSession, task: Task) -> Wallet:
    wallet = await _lock_wallet(db_session=db_session, user_id=task.client_id)
    held = await _held_amount(db_session=db_session, wallet=wallet, task_id=task.id)
    if held <= 0:
        raise InvalidStateError(detail="No frozen money for this task")
    wallet.frozen -= held
    wallet.balance += held
    _add_transaction(
        db_session=db_session,
        wallet=wallet,
        type=TransactionType.REFUND,
        amount=held,
        task_id=task.id,
    )

    return wallet
