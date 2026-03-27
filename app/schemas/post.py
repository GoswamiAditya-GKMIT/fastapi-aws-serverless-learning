from datetime import datetime
from pydantic import BaseModel


class PostCreate(BaseModel):
    title: str
    content: str
    tags: str = ""  # comma-separated, e.g. "aws,learning"


class PostUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    tags: str | None = None


class PostOut(BaseModel):
    id: str
    title: str
    content: str
    image_url: str | None
    author_id: str
    author_name: str | None = None
    created_at: datetime
    updated_at: datetime
    # Enriched from DynamoDB
    tags: list[str] = []
    view_count: int = 0

    model_config = {"from_attributes": True}
