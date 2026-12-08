from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    StringConstraints,
    UrlConstraints,
)

from app.modules.submissions.models import SubmissionStatus

ContentString = Annotated[
    str, StringConstraints(min_length=10, max_length=10000, strip_whitespace=True)
]
FeedbackString = Annotated[
    str, StringConstraints(min_length=5, max_length=2000, strip_whitespace=True)
]
# Column is String(500); only http/https links.
LinkUrl = Annotated[AnyHttpUrl, UrlConstraints(max_length=500)]


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: ContentString
    link: LinkUrl | None = None


class SubmissionAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")
    feedback: FeedbackString | None = None


class RevisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The freelancer needs to know what to fix, so feedback is required here.
    feedback: FeedbackString


class SubmissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    author_id: int
    content: str
    link: str | None
    status: SubmissionStatus
    client_feedback: str | None
    ai_review: dict[str, Any] | None
    reviewed_at: datetime | None
    created_at: datetime
