from fastapi import APIRouter
from app.api.deps import CurrentClient, CurrentUser, DbSession
from app.modules.tasks.models import Task
from app.modules.tasks.schemas import TaskCreate, TaskReadPrivate, TaskReadPublic
from app.modules.tasks import service


router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", status_code=201, response_model=TaskReadPrivate)
async def create_task(db: DbSession, user: CurrentClient, data: TaskCreate) -> Task:
    return await service.create_task(db_session=db, user=user, data=data)
