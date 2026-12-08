from collections.abc import Sequence

from fastapi import APIRouter, Depends

from app.api.deps import (
    CurrentClient,
    CurrentUser,
    DbSession,
    get_current_freelancer,
)
from app.modules.tasks import service
from app.modules.tasks.models import Task
from app.modules.tasks.schemas import (
    TaskCreate,
    TaskReadPrivate,
    TaskReadPublic,
    TaskStatusUpdate,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", status_code=201, response_model=TaskReadPrivate)
async def create_task(db: DbSession, user: CurrentClient, data: TaskCreate) -> Task:
    return await service.create_task(db_session=db, user=user, data=data)


@router.get(path="/mine", response_model=Sequence[TaskReadPrivate])
async def private_tasks(db: DbSession, user: CurrentUser) -> Sequence[Task]:
    return await service.private_tasks(db_session=db, user=user)


@router.get(
    path="",
    response_model=Sequence[TaskReadPublic],
    dependencies=[Depends(get_current_freelancer)],
)
async def public_tasks(db: DbSession) -> Sequence[Task]:
    return await service.public_tasks(db_session=db)


@router.get(
    path="/{task_id}", status_code=200, response_model=TaskReadPrivate | TaskReadPublic
)
async def get_task(
    db: DbSession, user: CurrentUser, task_id: int
) -> TaskReadPrivate | TaskReadPublic:
    return await service.get_task(db_session=db, user=user, task_id=task_id)


@router.patch(path="/{task_id}", response_model=TaskReadPrivate)
async def update_task(
    db: DbSession, user: CurrentUser, task_id: int, data: TaskUpdate
) -> Task:
    return await service.update_task(
        db_session=db, user=user, task_id=task_id, data=data
    )


@router.patch(path="/{task_id}/status", response_model=TaskReadPrivate)
async def change_status(
    db: DbSession, user: CurrentUser, task_id: int, data: TaskStatusUpdate
) -> Task:
    return await service.change_status(
        db_session=db, user=user, task_id=task_id, data=data
    )
