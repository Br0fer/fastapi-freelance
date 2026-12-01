from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.modules.wallets.models import TransactionType

AmountInt = Annotated[int, Field(gt=0, lt=100000000)]


class AmountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: AmountInt


class WalletRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    balance: int
    frozen: int


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int | None
    type: TransactionType
    amount: int
    balance_after: int
    frozen_after: int
    created_at: datetime
