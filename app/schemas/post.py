from datetime import datetime

from pydantic import BaseModel, Field


class PostCreateInput(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    summary: str = Field(default="", max_length=400)
    body_raw: str = Field(min_length=10, max_length=100000)
    content_format: str = Field(default="markdown", pattern="^(markdown|html|richtext)$")
    cover_image_url: str = Field(default="", max_length=512)
    tags: str = Field(default="", max_length=400)
    category_name: str = Field(default="", max_length=80)
    is_featured: bool = False
    status: str = Field(default="draft", pattern="^(draft|published)$")


class PostUpdateInput(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    summary: str = Field(default="", max_length=400)
    body_raw: str = Field(min_length=10, max_length=100000)
    content_format: str = Field(default="markdown", pattern="^(markdown|html|richtext)$")
    cover_image_url: str = Field(default="", max_length=512)
    tags: str = Field(default="", max_length=400)
    category_name: str = Field(default="", max_length=80)
    is_featured: bool = False
    status: str = Field(default="draft", pattern="^(draft|published)$")


class PostPublic(BaseModel):
    id: int
    title: str
    slug: str
    summary: str
    content_html: str
    content_format: str
    cover_image_url: str
    is_featured: bool
    view_count: int
    category_name: str | None
    tags: list[str]
    author_username: str
    published_at: datetime | None
    created_at: datetime
