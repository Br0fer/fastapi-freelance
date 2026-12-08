from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from app.modules.tasks.models import TaskStatus
from app.modules.users.schemas import UserPublic

TagString = Annotated[
    str,
    StringConstraints(
        min_length=2, max_length=20, to_lower=True, strip_whitespace=True
    ),
]
TitleString = Annotated[
    str, StringConstraints(min_length=20, max_length=200, strip_whitespace=True)
]
BudgetInt = Annotated[int, Field(gt=0, lt=1000000)]


def check_null(value: Any) -> Any:
    if value is None:
        raise ValueError("Value can't be null.")
    return value


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: TitleString
    description: str
    acceptance_criteria: str | None = None
    budget: BudgetInt
    deadline: datetime | None = None
    tags: set[TagString] | None = Field(max_length=10, default=None)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[TitleString | None, AfterValidator(check_null)] = None
    description: Annotated[str | None, AfterValidator(check_null)] = None
    acceptance_criteria: Annotated[str | None, AfterValidator(check_null)] = None
    budget: Annotated[BudgetInt | None, AfterValidator(check_null)] = None
    deadline: datetime | None = None
    tags: Annotated[set[TagString] | None, AfterValidator(check_null)] = Field(
        max_length=10, default=None
    )


class TaskStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: TaskStatus


class TaskReadPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    created_at: datetime
    deadline: datetime | None
    budget: int
    tags: set[str] | None
    acceptance_criteria: str | None
    client: UserPublic


class TaskReadPrivate(TaskReadPublic):
    status: TaskStatus
    freelancer: UserPublic | None
