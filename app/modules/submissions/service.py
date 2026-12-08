from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, InvalidStateError, NotFoundError
from app.modules.submissions.models import Submission, SubmissionStatus
from app.modules.submissions.schemas import (
    RevisionRequest,
    SubmissionAccept,
    SubmissionCreate,
)
from app.modules.tasks import service as tasks_service
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User


async def submit(
    db_session: AsyncSession, task_id: int, user: User, data: SubmissionCreate
) -> Submission:
    task = await tasks_service.lock_task(db_session, task_id)
    if task.freelancer_id != user.id:
        raise ForbiddenError(detail="Only the freelancer working on the task can submit")
    # Rules table decides if in_progress / revision_requested -> submitted is allowed.
    await tasks_service.transition(
        db_session=db_session, task=task, user=user, new_status=TaskStatus.SUBMITTED
    )
    submission = Submission(
        task_id=task.id,
        author_id=user.id,
        content=data.content,
        link=str(data.link) if data.link else None,
    )
    db_session.add(submission)

    await db_session.commit()
    await db_session.refresh(submission)

    return submission


async def task_submissions(
    db_session: AsyncSession, task_id: int, user: User
) -> Sequence[Submission]:
    task = await db_session.get(Task, task_id)
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if not tasks_service.user_roles(task=task, user=user):
        raise ForbiddenError(detail="You don't have access to this task")

    db_submissions = await db_session.execute(
        select(Submission)
        .where(Submission.task_id == task_id)
        .order_by(Submission.created_at.desc(), Submission.id.desc())
    )

    return db_submissions.scalars().all()


async def _lock_pending(
    db_session: AsyncSession, submission_id: int, user: User
) -> tuple[Submission, Task]:
    db_submission = await db_session.execute(
        select(Submission)
        .where(Submission.id == submission_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    submission = db_submission.scalar_one_or_none()
    if submission is None:
        raise NotFoundError(detail="Submission doesn't exist")
    task = await tasks_service.lock_task(db_session, submission.task_id)
    if task.client_id != user.id:
        raise ForbiddenError(detail="Only the task owner can review submissions")
    if submission.status != SubmissionStatus.PENDING:
        raise InvalidStateError(detail="This submission was already reviewed")

    return submission, task


async def accept(
    db_session: AsyncSession, submission_id: int, user: User, data: SubmissionAccept
) -> Submission:
    submission, task = await _lock_pending(db_session, submission_id, user)
    # submitted -> completed releases the frozen money to the freelancer.
    await tasks_service.transition(
        db_session=db_session, task=task, user=user, new_status=TaskStatus.COMPLETED
    )
    submission.status = SubmissionStatus.ACCEPTED
    submission.client_feedback = data.feedback
    submission.reviewed_at = datetime.now(UTC)

    await db_session.commit()
    await db_session.refresh(submission)

    return submission


async def request_revision(
    db_session: AsyncSession, submission_id: int, user: User, data: RevisionRequest
) -> Submission:
    submission, task = await _lock_pending(db_session, submission_id, user)
    await tasks_service.transition(
        db_session=db_session,
        task=task,
        user=user,
        new_status=TaskStatus.REVISION_REQUESTED,
    )
    submission.status = SubmissionStatus.REVISION_REQUESTED
    submission.client_feedback = data.feedback
    submission.reviewed_at = datetime.now(UTC)

    await db_session.commit()
    await db_session.refresh(submission)

    return submission
