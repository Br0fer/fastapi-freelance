from datetime import datetime, timezone
from app.modules.tasks.models import Task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.users.models import User
from app.core.exceptions import ConflictError, UnauthorizedError, ForbiddenError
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
