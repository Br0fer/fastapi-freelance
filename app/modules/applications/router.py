from collections.abc import Sequence

from fastapi import APIRouter

from app.api.deps import CurrentClient, CurrentFreelancer, CurrentUser, DbSession
from app.modules.applications import service
from app.modules.applications.models import Application
from app.modules.applications.schemas import ApplicationCreate, ApplicationRead

router = APIRouter(tags=["applications"])


@router.post(
    "/tasks/{task_id}/applications", status_code=201, response_model=ApplicationRead
)
async def apply(
    db: DbSession, user: CurrentFreelancer, task_id: int, data: ApplicationCreate
) -> Application:
    return await service.apply(db_session=db, task_id=task_id, user=user, data=data)


@router.get(
    "/tasks/{task_id}/applications", response_model=Sequence[ApplicationRead]
)
async def task_applications(
    db: DbSession, user: CurrentUser, task_id: int
) -> Sequence[Application]:
    return await service.task_applications(db_session=db, task_id=task_id, user=user)


@router.get("/applications/mine", response_model=Sequence[ApplicationRead])
async def my_applications(
    db: DbSession, user: CurrentFreelancer
) -> Sequence[Application]:
    return await service.my_applications(db_session=db, user=user)


@router.post("/applications/{application_id}/accept", response_model=ApplicationRead)
async def accept(
    db: DbSession, user: CurrentClient, application_id: int
) -> Application:
    return await service.accept(
        db_session=db, application_id=application_id, user=user
    )


@router.post("/applications/{application_id}/reject", response_model=ApplicationRead)
async def reject(
    db: DbSession, user: CurrentClient, application_id: int
) -> Application:
    return await service.reject(
        db_session=db, application_id=application_id, user=user
    )


@router.post(
    "/applications/{application_id}/withdraw", response_model=ApplicationRead
)
async def withdraw(
    db: DbSession, user: CurrentFreelancer, application_id: int
) -> Application:
    return await service.withdraw(
        db_session=db, application_id=application_id, user=user
    )
