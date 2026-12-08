from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidStateError,
    NotFoundError,
)
from app.modules.reviews.models import Review
from app.modules.reviews.schemas import RatingSummary, ReviewCreate
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User


async def create_review(
    db_session: AsyncSession, task_id: int, user: User, data: ReviewCreate
) -> Review:
    task = await db_session.get(Task, task_id)
    if task is None:
        raise NotFoundError(detail="Task doesn't exist")
    if task.client_id != user.id:
        raise ForbiddenError(detail="Only the task owner can leave a review")
    if task.status != TaskStatus.COMPLETED or task.freelancer_id is None:
        raise InvalidStateError(detail="Only completed tasks can be reviewed")

    review = Review(
        task_id=task.id,
        author_id=user.id,
        target_id=task.freelancer_id,
        rating=data.rating,
        comment=data.comment,
    )
    db_session.add(review)
    try:
        await db_session.commit()
    except IntegrityError:
        # unique(task_id): one review per task, enforced by the DB.
        await db_session.rollback()
        raise ConflictError(detail="This task already has a review")
    await db_session.refresh(review)

    return review


async def task_review(db_session: AsyncSession, task_id: int) -> Review:
    db_review = await db_session.execute(
        select(Review).where(Review.task_id == task_id)
    )
    review = db_review.scalar_one_or_none()
    if review is None:
        raise NotFoundError(detail="This task has no review")

    return review


async def user_reviews(db_session: AsyncSession, user_id: int) -> Sequence[Review]:
    db_reviews = await db_session.execute(
        select(Review)
        .where(Review.target_id == user_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
    )

    return db_reviews.scalars().all()


async def user_rating(db_session: AsyncSession, user_id: int) -> RatingSummary:
    if await db_session.get(User, user_id) is None:
        raise NotFoundError(detail="User doesn't exist")
    db_summary = await db_session.execute(
        select(func.count(Review.id), func.avg(Review.rating)).where(
            Review.target_id == user_id
        )
    )
    count, average = db_summary.one()

    return RatingSummary(
        user_id=user_id,
        reviews_count=count,
        average_rating=round(float(average), 2) if average is not None else None,
    )
