from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidStateError,
    NotFoundError,
)
from app.modules.applications.models import Application, ApplicationStatus
from app.modules.applications.schemas import ApplicationCreate
from app.modules.tasks import service as tasks_service
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User, UserRole


async def apply(
    db_session: AsyncSession, task_id: int, user: User, data: ApplicationCreate
) -> Application:
    task = await db_session.get(Task, task_id)
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if task.status != TaskStatus.OPEN:
        raise InvalidStateError(detail="You can only apply to open tasks")
    if task.client_id == user.id:
        raise ForbiddenError(detail="You can't apply to your own task")

    db_existing = await db_session.execute(
        select(Application).where(
            Application.task_id == task_id, Application.freelancer_id == user.id
        )
    )
    application = db_existing.scalar_one_or_none()
    if application is not None:
        # A withdrawn application can be sent again; anything else is a duplicate.
        if application.status != ApplicationStatus.WITHDRAWN:
            raise ConflictError(detail="You already applied to this task")
        application.message = data.message
        application.status = ApplicationStatus.PENDING
    else:
        application = Application(
            task_id=task_id, freelancer_id=user.id, message=data.message
        )
        db_session.add(application)

    try:
        await db_session.commit()
    except IntegrityError:
        # Two parallel requests from the same freelancer: the unique constraint wins.
        await db_session.rollback()
        raise ConflictError(detail="You already applied to this task")
    await db_session.refresh(application)

    return application


async def task_applications(
    db_session: AsyncSession, task_id: int, user: User
) -> Sequence[Application]:
    task = await db_session.get(Task, task_id)
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if task.client_id != user.id and user.role != UserRole.ADMIN:
        raise ForbiddenError(detail="You don't have access to this task")

    db_applications = await db_session.execute(
        select(Application)
        .where(Application.task_id == task_id)
        .order_by(Application.created_at, Application.id)
    )

    return db_applications.scalars().all()


async def my_applications(
    db_session: AsyncSession, user: User
) -> Sequence[Application]:
    db_applications = await db_session.execute(
        select(Application)
        .where(Application.freelancer_id == user.id)
        .order_by(Application.created_at.desc(), Application.id.desc())
    )

    return db_applications.scalars().all()


async def _lock_application(
    db_session: AsyncSession, application_id: int
) -> Application:
    db_application = await db_session.execute(
        select(Application)
        .where(Application.id == application_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    application = db_application.scalar_one_or_none()
    if application is None:
        raise NotFoundError(detail="Application doesn't exist")

    return application


async def accept(
    db_session: AsyncSession, application_id: int, user: User
) -> Application:
    application = await _lock_application(db_session, application_id)
    # Task lock serializes two accepts on the same task: the second one sees
    # status in_progress and fails, so money is held only once.
    task = await tasks_service._lock_task(db_session, application.task_id)
    if task.client_id != user.id:
        raise ForbiddenError(detail="Only the task owner can accept applications")
    if application.status != ApplicationStatus.PENDING:
        raise InvalidStateError(detail="Only pending applications can be accepted")

    await tasks_service.start_task(
        db_session=db_session, task=task, freelancer_id=application.freelancer_id
    )
    application.status = ApplicationStatus.ACCEPTED
    await db_session.execute(
        update(Application)
        .where(
            Application.task_id == task.id,
            Application.id != application.id,
            Application.status == ApplicationStatus.PENDING,
        )
        .values(status=ApplicationStatus.REJECTED)
    )

    await db_session.commit()
    await db_session.refresh(application)

    return application


async def reject(
    db_session: AsyncSession, application_id: int, user: User
) -> Application:
    application = await _lock_application(db_session, application_id)
    task = await db_session.get(Task, application.task_id)
    if task is None or task.client_id != user.id:
        raise ForbiddenError(detail="Only the task owner can reject applications")
    if application.status != ApplicationStatus.PENDING:
        raise InvalidStateError(detail="Only pending applications can be rejected")
    application.status = ApplicationStatus.REJECTED

    await db_session.commit()
    await db_session.refresh(application)

    return application


async def withdraw(
    db_session: AsyncSession, application_id: int, user: User
) -> Application:
    application = await _lock_application(db_session, application_id)
    if application.freelancer_id != user.id:
        raise ForbiddenError(detail="You can only withdraw your own applications")
    if application.status != ApplicationStatus.PENDING:
        raise InvalidStateError(detail="Only pending applications can be withdrawn")
    application.status = ApplicationStatus.WITHDRAWN

    await db_session.commit()
    await db_session.refresh(application)

    return application
