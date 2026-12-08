from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidStateError,
    NotFoundError,
)
from app.modules.tasks.models import Task, TaskStatus
from app.modules.tasks.schemas import (
    TaskCreate,
    TaskReadPrivate,
    TaskReadPublic,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.modules.users.models import User, UserRole
from app.modules.wallets import service as wallets_service

OWNER = "owner"
FREELANCER = "freelancer"
ADMIN = "admin"

TRANSITIONS: dict[tuple[TaskStatus, TaskStatus], set[str]] = {
    (TaskStatus.OPEN, TaskStatus.CANCELLED): {OWNER, ADMIN},
    (TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED): {FREELANCER, ADMIN},
    (TaskStatus.IN_PROGRESS, TaskStatus.SUBMITTED): {FREELANCER},
    (TaskStatus.IN_PROGRESS, TaskStatus.DISPUTED): {OWNER},
    (TaskStatus.CANCELLED, TaskStatus.OPEN): {OWNER},
    (TaskStatus.SUBMITTED, TaskStatus.REVISION_REQUESTED): {OWNER},
    (TaskStatus.SUBMITTED, TaskStatus.COMPLETED): {OWNER},
    (TaskStatus.REVISION_REQUESTED, TaskStatus.SUBMITTED): {FREELANCER},
    (TaskStatus.DISPUTED, TaskStatus.IN_PROGRESS): {ADMIN},
    (TaskStatus.DISPUTED, TaskStatus.CANCELLED): {ADMIN},
}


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
        raise ForbiddenError(detail="You don't have access to this task")
    if task.status != TaskStatus.OPEN:
        raise ConflictError(detail="Task has to be open to be available for edit")
    data_dump = data.model_dump(exclude_unset=True)
    if "tags" in data_dump:
        data_dump["tags"] = list(data_dump["tags"])
    for field, value in data_dump.items():
        setattr(task, field, value)

    await db_session.commit()

    return task


async def lock_task(db_session: AsyncSession, task_id: int) -> Task:
    db_task = await db_session.execute(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    task = db_task.scalar_one_or_none()
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")

    return task


def user_roles(task: Task, user: User) -> set[str]:
    roles = set()
    if task.client_id == user.id:
        roles.add(OWNER)
    if task.freelancer_id == user.id:
        roles.add(FREELANCER)
    if user.role == UserRole.ADMIN:
        roles.add(ADMIN)

    return roles


# These moves carry content (a submission, client feedback), so they only happen
# through the submissions endpoints, never through PATCH /tasks/{id}/status.
SUBMISSION_STATUSES = {
    TaskStatus.SUBMITTED,
    TaskStatus.COMPLETED,
    TaskStatus.REVISION_REQUESTED,
}


async def transition(
    db_session: AsyncSession, task: Task, user: User, new_status: TaskStatus
) -> Task:
    """Check the rules table and move money. Does not commit: the caller does."""
    roles = user_roles(task=task, user=user)
    if not roles:
        raise ForbiddenError(detail="You don't have access to this task")
    allowed = TRANSITIONS.get((task.status, new_status))
    if allowed is None:
        raise InvalidStateError(
            detail=f"Can't change status from {task.status.value} to {new_status.value}"
        )
    if not roles & allowed:
        raise ForbiddenError(detail="You can't make this status change")

    if new_status == TaskStatus.COMPLETED:
        await wallets_service.release(db_session=db_session, task=task)
    elif task.status in (TaskStatus.IN_PROGRESS, TaskStatus.DISPUTED) and (
        new_status == TaskStatus.CANCELLED
    ):
        await wallets_service.refund(db_session=db_session, task=task)
    elif new_status == TaskStatus.OPEN:
        task.freelancer_id = None
    task.status = new_status

    return task


async def change_status(
    db_session: AsyncSession, task_id: int, user: User, data: TaskStatusUpdate
) -> Task:
    if data.status in SUBMISSION_STATUSES:
        raise InvalidStateError(
            detail=f"Use the submissions endpoints to move a task to {data.status.value}"
        )
    task = await lock_task(db_session=db_session, task_id=task_id)
    await transition(db_session=db_session, task=task, user=user, new_status=data.status)

    await db_session.commit()
    await db_session.refresh(task)

    return task


async def start_task(db_session: AsyncSession, task: Task, freelancer_id: int) -> Task:
    if task.status != TaskStatus.OPEN:
        raise InvalidStateError(detail="Task has to be open to be started")
    await wallets_service.hold(db_session=db_session, task=task)
    task.freelancer_id = freelancer_id
    task.status = TaskStatus.IN_PROGRESS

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
