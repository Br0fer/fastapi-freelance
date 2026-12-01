from datetime import datetime, timezone
from collections.abc import Sequence
from app.modules.tasks.models import Task, TaskStatus
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.users.models import User, UserRole
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    UnauthorizedError,
    ForbiddenError,
)
from app.modules.tasks.schemas import (
    TaskCreate,
    TaskUpdate,
    TaskReadPublic,
    TaskReadPrivate,
)


async def create_task(db_session: AsyncSession, data: TaskCreate, user: User) -> Task:
    if data.tags:
        exist_tags = list(data.tags)
    else:
        exist_tags = None
    task = Task(
        title=data.title,
        description=data.description,
        acceptance_criteria=data.acceptance_criteria,
        budget=data.budget,
        tags=exist_tags,
        deadline=data.deadline,
        client=user,
    )

    db_session.add(task)

    await db_session.commit()

    return task


async def update_task(
    db_session: AsyncSession, task_id: int, user: User, data: TaskUpdate
) -> Task:
    db_task = await db_session.execute(select(Task).where(Task.id == task_id))
    task = db_task.scalar_one_or_none()
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if task.client_id != user.id and user.role != UserRole.ADMIN:
        raise UnauthorizedError(detail="You don't have access to this task")
    if task.status != TaskStatus.OPEN:
        raise ConflictError(detail="Task has to be open to be available for edit")
    data_dump = data.model_dump(exclude_unset=True)
    if "tags" in data_dump:
        data_dump["tags"] = list(data_dump["tags"])
    for field, value in data_dump.items():
        setattr(task, field, value)

    await db_session.commit()

    return task


async def get_task(
    db_session: AsyncSession, task_id: int, user: User
) -> TaskReadPrivate | TaskReadPublic:
    db_task = await db_session.execute(select(Task).where(Task.id == task_id))
    task = db_task.scalar_one_or_none()
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if (
        task.client_id == user.id
        or task.freelancer_id == user.id
        or user.role == UserRole.ADMIN
    ):
        return TaskReadPrivate.model_validate(task)
    if task.status == TaskStatus.OPEN and user.role == UserRole.FREELANCER:
        return TaskReadPublic.model_validate(task)
    raise ForbiddenError(detail="Forbidden task")


async def public_tasks(db_session: AsyncSession) -> Sequence[Task]:
    db_tasks = await db_session.execute(
        select(Task)
        .where(Task.status == TaskStatus.OPEN)
        .order_by(Task.created_at.desc(), Task.id.desc())
    )
    tasks = db_tasks.scalars().all()

    return tasks


async def private_tasks(db_session: AsyncSession, user: User) -> Sequence[Task]:
    db_user_tasks = await db_session.execute(
        select(Task)
        .where((Task.client_id == user.id) | (Task.freelancer_id == user.id))
        .order_by(Task.created_at.desc(), Task.id.desc())
    )
    user_tasks = db_user_tasks.scalars().all()

    return user_tasks
