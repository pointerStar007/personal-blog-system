from datetime import datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, require_admin, validate_csrf
from app.db.session import get_db
from app.models.post import Post
from app.models.user import User
from app.schemas.post import PostCreateInput, PostPublic, PostUpdateInput
from app.services.content import generate_slug, sanitize_html

router = APIRouter(prefix="/posts", tags=["posts"])
templates = Jinja2Templates(directory="app/templates")


def _unique_slug(db: Session, title: str) -> str:
    base_slug = generate_slug(title)
    slug = base_slug
    idx = 2
    while db.execute(select(Post).where(Post.slug == slug)).scalar_one_or_none():
        slug = f"{base_slug}-{idx}"
        idx += 1
    return slug


@router.get("/admin")
def admin_post_list(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    posts = db.execute(select(Post).order_by(Post.created_at.desc())).scalars().all()
    return templates.TemplateResponse(
        request,
        "admin_posts.html",
        {
            "request": request,
            "posts": posts,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "error": None,
        },
    )


@router.get("/admin/new")
def admin_new_post_page(
    request: Request,
    current_user: User = Depends(require_admin),
):
    return templates.TemplateResponse(
        request,
        "admin_post_form.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "post": None,
            "form_action": "/posts/admin/new",
            "error": None,
        },
    )


@router.post("/admin/new", dependencies=[Depends(validate_csrf)])
def admin_create_post(
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    content: str = Form(...),
    status_value: str = Form("draft"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    payload = PostCreateInput(title=title, summary=summary, content=content, status=status_value)
    slug = _unique_slug(db, payload.title)
    clean_html = sanitize_html(payload.content)
    published_at = datetime.utcnow() if payload.status == "published" else None

    post = Post(
        title=payload.title,
        slug=slug,
        summary=payload.summary,
        content_markdown=payload.content,
        content_html=clean_html,
        status=payload.status,
        author_id=current_user.id,
        published_at=published_at,
    )
    db.add(post)
    db.commit()
    return RedirectResponse("/posts/admin", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/admin/{post_id}/edit")
def admin_edit_post_page(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    post = db.execute(select(Post).where(Post.id == post_id)).scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return templates.TemplateResponse(
        request,
        "admin_post_form.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "post": post,
            "form_action": f"/posts/admin/{post.id}/edit",
            "error": None,
        },
    )


@router.post("/admin/{post_id}/edit", dependencies=[Depends(validate_csrf)])
def admin_update_post(
    post_id: int,
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    content: str = Form(...),
    status_value: str = Form("draft"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    post = db.execute(select(Post).where(Post.id == post_id)).scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    payload = PostUpdateInput(title=title, summary=summary, content=content, status=status_value)
    if payload.title != post.title:
        post.slug = _unique_slug(db, payload.title)
    post.title = payload.title
    post.summary = payload.summary
    post.content_markdown = payload.content
    post.content_html = sanitize_html(payload.content)
    if post.status != payload.status:
        if payload.status == "published":
            post.published_at = datetime.utcnow()
        elif payload.status == "draft":
            post.published_at = None
    post.status = payload.status
    db.commit()
    return RedirectResponse("/posts/admin", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/admin/{post_id}/delete", dependencies=[Depends(validate_csrf)])
def admin_delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    post = db.execute(select(Post).where(Post.id == post_id)).scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    db.delete(post)
    db.commit()
    return RedirectResponse("/posts/admin", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/api/list")
def api_posts_list(
    db: Session = Depends(get_db),
):
    rows = (
        db.execute(
            select(Post)
            .where(Post.status == "published")
            .order_by(Post.published_at.desc(), Post.created_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )
    return [
        PostPublic(
            id=post.id,
            title=post.title,
            slug=post.slug,
            summary=post.summary,
            content_html=post.content_html,
            author_username=post.author.username,
            published_at=post.published_at,
            created_at=post.created_at,
        ).model_dump()
        for post in rows
    ]


@router.get("/api/{slug}")
def api_post_detail(slug: str, db: Session = Depends(get_db)):
    post = db.execute(select(Post).where(Post.slug == slug, Post.status == "published")).scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return PostPublic(
        id=post.id,
        title=post.title,
        slug=post.slug,
        summary=post.summary,
        content_html=post.content_html,
        author_username=post.author.username,
        published_at=post.published_at,
        created_at=post.created_at,
    ).model_dump()
