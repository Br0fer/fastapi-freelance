from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.modules.applications.models import ApplicationStatus

MessageString = Annotated[
    str, StringConstraints(min_length=10, max_length=2000, strip_whitespace=True)
]


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: MessageString


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    freelancer_id: int
    message: str
    status: ApplicationStatus
    created_at: datetime
