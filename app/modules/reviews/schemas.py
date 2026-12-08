from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CommentString = Annotated[
    str, StringConstraints(min_length=1, max_length=2000, strip_whitespace=True)
]


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: Annotated[int, Field(ge=1, le=5)]
    comment: CommentString | None = None


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    author_id: int
    target_id: int
    rating: int
    comment: str | None
    created_at: datetime


class RatingSummary(BaseModel):
    user_id: int
    reviews_count: int
    average_rating: float | None
