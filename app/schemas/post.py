from datetime import datetime

from pydantic import BaseModel, Field


class PostCreateInput(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    summary: str = Field(default="", max_length=400)
    content: str = Field(min_length=10, max_length=20000)
    status: str = Field(default="draft", pattern="^(draft|published)$")


class PostUpdateInput(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    summary: str = Field(default="", max_length=400)
    content: str = Field(min_length=10, max_length=20000)
    status: str = Field(default="draft", pattern="^(draft|published)$")


class PostPublic(BaseModel):
    id: int
    title: str
    slug: str
    summary: str
    content_html: str
    author_username: str
    published_at: datetime | None
    created_at: datetime

