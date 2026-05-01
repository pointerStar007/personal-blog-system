from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional
from app.db.session import get_db
from app.models.post import Post
from app.models.user import User

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    posts = (
        db.execute(
            select(Post)
            .where(Post.status == "published")
            .order_by(Post.published_at.desc(), Post.created_at.desc())
            .limit(30)
        )
        .scalars()
        .all()
    )
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "request": request,
            "posts": posts,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
        },
    )


@router.get("/posts/{slug}", response_class=HTMLResponse)
def post_detail(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    post = db.execute(
        select(Post).where(Post.slug == slug, Post.status == "published")
    ).scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return templates.TemplateResponse(
        request,
        "post_detail.html",
        {
            "request": request,
            "post": post,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
        },
    )
