from collections.abc import Sequence

from fastapi import APIRouter

from app.api.deps import CurrentClient, CurrentFreelancer, CurrentUser, DbSession
from app.modules.submissions import service
from app.modules.submissions.models import Submission
from app.modules.submissions.schemas import (
    RevisionRequest,
    SubmissionAccept,
    SubmissionCreate,
    SubmissionRead,
)

router = APIRouter(tags=["submissions"])


@router.post(
    "/tasks/{task_id}/submissions", status_code=201, response_model=SubmissionRead
)
async def submit(
    db: DbSession, user: CurrentFreelancer, task_id: int, data: SubmissionCreate
) -> Submission:
    return await service.submit(db_session=db, task_id=task_id, user=user, data=data)


@router.get("/tasks/{task_id}/submissions", response_model=Sequence[SubmissionRead])
async def task_submissions(
    db: DbSession, user: CurrentUser, task_id: int
) -> Sequence[Submission]:
    return await service.task_submissions(db_session=db, task_id=task_id, user=user)


@router.post("/submissions/{submission_id}/accept", response_model=SubmissionRead)
async def accept(
    db: DbSession, user: CurrentClient, submission_id: int, data: SubmissionAccept
) -> Submission:
    return await service.accept(
        db_session=db, submission_id=submission_id, user=user, data=data
    )


@router.post(
    "/submissions/{submission_id}/request-revision", response_model=SubmissionRead
)
async def request_revision(
    db: DbSession, user: CurrentClient, submission_id: int, data: RevisionRequest
) -> Submission:
    return await service.request_revision(
        db_session=db, submission_id=submission_id, user=user, data=data
    )
