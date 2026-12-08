from collections.abc import Sequence

from fastapi import APIRouter, Depends

from app.api.deps import CurrentClient, DbSession, get_current_user
from app.modules.reviews import service
from app.modules.reviews.models import Review
from app.modules.reviews.schemas import RatingSummary, ReviewCreate, ReviewRead

router = APIRouter(tags=["reviews"])


@router.post("/tasks/{task_id}/review", status_code=201, response_model=ReviewRead)
async def create_review(
    db: DbSession, user: CurrentClient, task_id: int, data: ReviewCreate
) -> Review:
    return await service.create_review(
        db_session=db, task_id=task_id, user=user, data=data
    )


@router.get(
    "/tasks/{task_id}/review",
    response_model=ReviewRead,
    dependencies=[Depends(get_current_user)],
)
async def task_review(db: DbSession, task_id: int) -> Review:
    return await service.task_review(db_session=db, task_id=task_id)


@router.get(
    "/users/{user_id}/reviews",
    response_model=Sequence[ReviewRead],
    dependencies=[Depends(get_current_user)],
)
async def user_reviews(db: DbSession, user_id: int) -> Sequence[Review]:
    return await service.user_reviews(db_session=db, user_id=user_id)


@router.get(
    "/users/{user_id}/rating",
    response_model=RatingSummary,
    dependencies=[Depends(get_current_user)],
)
async def user_rating(db: DbSession, user_id: int) -> RatingSummary:
    return await service.user_rating(db_session=db, user_id=user_id)
