from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_admin, validate_csrf
from app.db.session import get_db
from app.models.media import MediaAsset
from app.models.post import Post
from app.models.taxonomy import Category, PostTag, Tag
from app.models.user import User
from app.schemas.post import PostCreateInput, PostPublic, PostUpdateInput
from app.services.content import generate_slug, render_content
from app.services.media import save_upload_file

router = APIRouter(prefix="/posts", tags=["posts"])
templates = Jinja2Templates(directory="app/templates")


def _tag_names(post: Post) -> list[str]:
    return [rel.tag.name for rel in post.tag_relations]


def _post_public_item(post: Post) -> dict[str, Any]:
    return PostPublic(
        id=post.id,
        title=post.title,
        slug=post.slug,
        summary=post.summary,
        content_html=post.content_html,
        content_format=post.content_format,
        cover_image_url=post.cover_image_url,
        is_featured=post.is_featured,
        view_count=post.view_count,
        category_name=post.category.name if post.category else None,
        tags=_tag_names(post),
        author_username=post.author.username,
        published_at=post.published_at,
        created_at=post.created_at,
    ).model_dump()


def _safe_bool(value: str) -> bool:
    return value.lower() in {"1", "true", "yes", "on"}


def _split_tags(tags_input: str) -> list[str]:
    values = [item.strip() for item in tags_input.replace(";", ",").split(",")]
    return [item for item in values if item]


def _get_or_create_category(db: Session, category_name: str) -> Category | None:
    name = category_name.strip()
    if not name:
        return None
    slug = generate_slug(name)
    if not slug:
        slug = f"category-{abs(hash(name)) % 10_000_000}"
    row = db.execute(select(Category).where(Category.name == name)).scalar_one_or_none()
    if row:
        return row
    category = Category(name=name, slug=slug)
    db.add(category)
    db.flush()
    return category


def _get_or_create_tag(db: Session, tag_name: str) -> Tag:
    slug = generate_slug(tag_name)
    if not slug:
        slug = f"tag-{abs(hash(tag_name)) % 10_000_000}"
    row = db.execute(select(Tag).where(Tag.name == tag_name)).scalar_one_or_none()
    if row:
        return row
    tag = Tag(name=tag_name, slug=slug)
    db.add(tag)
    db.flush()
    return tag


def _assign_tags(db: Session, post: Post, tags_input: str) -> None:
    post.tag_relations[:] = []
    for name in _split_tags(tags_input):
        tag = _get_or_create_tag(db, name)
        post.tag_relations.append(PostTag(post_id=post.id, tag_id=tag.id))


def _unique_slug(db: Session, title: str, current_id: int | None = None) -> str:
    base_slug = generate_slug(title)
    if not base_slug:
        base_slug = "post"
    slug = base_slug
    idx = 2
    while True:
        existed = db.execute(select(Post).where(Post.slug == slug)).scalar_one_or_none()
        if not existed or (current_id and existed.id == current_id):
            return slug
        slug = f"{base_slug}-{idx}"
        idx += 1


def _parse_payload(
    title: str,
    summary: str,
    body_raw: str,
    content_format: str,
    status_value: str,
    cover_image_url: str,
    category_name: str,
    tags: str,
    is_featured_value: str,
    update: bool = False,
) -> PostCreateInput | PostUpdateInput:
    is_featured = _safe_bool(is_featured_value)
    payload_data = {
        "title": title,
        "summary": summary,
        "body_raw": body_raw,
        "content_format": content_format,
        "cover_image_url": cover_image_url,
        "category_name": category_name,
        "tags": tags,
        "is_featured": is_featured,
        "status": status_value,
    }
    if update:
        return PostUpdateInput(**payload_data)
    return PostCreateInput(**payload_data)


def _post_query():
    return select(Post).options(
        joinedload(Post.author),
        joinedload(Post.category),
        joinedload(Post.tag_relations).joinedload(PostTag.tag),
    )


@router.get("/admin")
def admin_post_list(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    posts = db.execute(_post_query().order_by(Post.created_at.desc())).unique().scalars().all()
    categories = db.execute(select(Category).order_by(Category.name.asc())).scalars().all()
    tags = db.execute(select(Tag).order_by(Tag.name.asc())).scalars().all()
    media_items = db.execute(select(MediaAsset).order_by(MediaAsset.created_at.desc()).limit(24)).scalars().all()
    return templates.TemplateResponse(
        request,
        "admin_posts.html",
        {
            "request": request,
            "posts": posts,
            "categories": categories,
            "tags": tags,
            "media_items": media_items,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "error": None,
        },
    )


@router.get("/admin/new")
def admin_new_post_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    categories = db.execute(select(Category).order_by(Category.name.asc())).scalars().all()
    tags = db.execute(select(Tag).order_by(Tag.name.asc())).scalars().all()
    media_items = db.execute(select(MediaAsset).order_by(MediaAsset.created_at.desc()).limit(50)).scalars().all()
    return templates.TemplateResponse(
        request,
        "admin_post_form.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "post": None,
            "post_tags": [],
            "categories": categories,
            "tags": tags,
            "media_items": media_items,
            "form_action": "/posts/admin/new",
            "error": None,
            "preview_html": "",
        },
    )


@router.post("/admin/new", dependencies=[Depends(validate_csrf)])
def admin_create_post(
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    body_raw: str = Form(...),
    content_format: str = Form("markdown"),
    status_value: str = Form("draft"),
    cover_image_url: str = Form(""),
    category_name: str = Form(""),
    tags: str = Form(""),
    is_featured_value: str = Form("false"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    payload = _parse_payload(
        title=title,
        summary=summary,
        body_raw=body_raw,
        content_format=content_format,
        status_value=status_value,
        cover_image_url=cover_image_url,
        category_name=category_name,
        tags=tags,
        is_featured_value=is_featured_value,
        update=False,
    )
    slug = _unique_slug(db, payload.title)
    category = _get_or_create_category(db, payload.category_name)
    published_at = datetime.utcnow() if payload.status == "published" else None

    post = Post(
        title=payload.title,
        slug=slug,
        summary=payload.summary,
        body_raw=payload.body_raw,
        content_format=payload.content_format,
        content_html=render_content(payload.body_raw, payload.content_format),
        cover_image_url=payload.cover_image_url.strip(),
        is_featured=payload.is_featured,
        status=payload.status,
        author_id=current_user.id,
        category_id=category.id if category else None,
        published_at=published_at,
    )
    db.add(post)
    db.flush()
    _assign_tags(db, post, payload.tags)
    db.commit()
    return RedirectResponse("/posts/admin", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/admin/{post_id}/edit")
def admin_edit_post_page(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    post = db.execute(_post_query().where(Post.id == post_id)).unique().scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    categories = db.execute(select(Category).order_by(Category.name.asc())).scalars().all()
    tags = db.execute(select(Tag).order_by(Tag.name.asc())).scalars().all()
    media_items = db.execute(select(MediaAsset).order_by(MediaAsset.created_at.desc()).limit(50)).scalars().all()
    return templates.TemplateResponse(
        request,
        "admin_post_form.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "post": post,
            "post_tags": _tag_names(post),
            "categories": categories,
            "tags": tags,
            "media_items": media_items,
            "form_action": f"/posts/admin/{post.id}/edit",
            "error": None,
            "preview_html": post.content_html,
        },
    )


@router.post("/admin/{post_id}/edit", dependencies=[Depends(validate_csrf)])
def admin_update_post(
    post_id: int,
    request: Request,
    title: str = Form(...),
    summary: str = Form(""),
    body_raw: str = Form(...),
    content_format: str = Form("markdown"),
    status_value: str = Form("draft"),
    cover_image_url: str = Form(""),
    category_name: str = Form(""),
    tags: str = Form(""),
    is_featured_value: str = Form("false"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    post = db.execute(_post_query().where(Post.id == post_id)).unique().scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    payload = _parse_payload(
        title=title,
        summary=summary,
        body_raw=body_raw,
        content_format=content_format,
        status_value=status_value,
        cover_image_url=cover_image_url,
        category_name=category_name,
        tags=tags,
        is_featured_value=is_featured_value,
        update=True,
    )
    if payload.title != post.title:
        post.slug = _unique_slug(db, payload.title, current_id=post.id)
    post.title = payload.title
    post.summary = payload.summary
    post.body_raw = payload.body_raw
    post.content_format = payload.content_format
    post.content_html = render_content(payload.body_raw, payload.content_format)
    post.cover_image_url = payload.cover_image_url.strip()
    post.is_featured = payload.is_featured
    category = _get_or_create_category(db, payload.category_name)
    post.category_id = category.id if category else None
    if post.status != payload.status:
        if payload.status == "published":
            post.published_at = datetime.utcnow()
        elif payload.status == "draft":
            post.published_at = None
    post.status = payload.status
    _assign_tags(db, post, payload.tags)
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


@router.post("/admin/media/upload", dependencies=[Depends(validate_csrf)])
async def admin_upload_media(
    file: UploadFile | None = None,
    alt_text: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if file is None:
        raise HTTPException(status_code=400, detail="Missing file")
    saved = await save_upload_file(file)
    row = MediaAsset(
        original_name=str(saved["original_name"]),
        storage_name=str(saved["storage_name"]),
        mime_type=str(saved["mime_type"]),
        file_ext=str(saved["file_ext"]),
        file_size=int(saved["file_size"]),
        media_kind=str(saved["media_kind"]),
        alt_text=alt_text[:255],
        uploaded_by=current_user.id,
    )
    db.add(row)
    db.commit()
    return JSONResponse(
        {
            "id": row.id,
            "url": saved["url"],
            "kind": row.media_kind,
            "name": row.original_name,
            "size": row.file_size,
            "alt_text": row.alt_text,
        }
    )


@router.post("/preview", dependencies=[Depends(validate_csrf)])
def post_preview(body_raw: str = Form(...), content_format: str = Form("markdown")):
    return {"content_html": render_content(body_raw, content_format)}


@router.get("/archive")
def archive_page(request: Request, db: Session = Depends(get_db)):
    dialect = db.bind.dialect.name if db.bind else ""
    if dialect == "sqlite":
        year_expr = func.strftime("%Y", Post.published_at)
        month_expr = func.strftime("%m", Post.published_at)
    else:
        year_expr = func.year(Post.published_at)
        month_expr = func.month(Post.published_at)
    rows = db.execute(
        select(
            year_expr.label("year"),
            month_expr.label("month"),
            func.count(Post.id).label("count"),
        )
        .where(Post.status == "published", Post.published_at.is_not(None))
        .group_by(year_expr, month_expr)
        .order_by(year_expr.desc(), month_expr.desc())
    ).all()
    return templates.TemplateResponse(
        request,
        "archive.html",
        {
            "request": request,
            "items": rows,
            "csrf_token": request.state.csrf_token,
            "current_user": None,
        },
    )


@router.get("/api/list")
def api_posts_list(
    db: Session = Depends(get_db),
    q: str = "",
    category: str = "",
    tag: str = "",
    year: int | None = None,
    month: int | None = None,
):
    stmt = _post_query().where(Post.status == "published")
    dialect = db.bind.dialect.name if db.bind else ""
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Post.title.like(pattern), Post.summary.like(pattern)))
    if category.strip():
        stmt = stmt.join(Category, Post.category_id == Category.id).where(Category.slug == category.strip())
    if tag.strip():
        stmt = (
            stmt.join(PostTag, PostTag.post_id == Post.id)
            .join(Tag, Tag.id == PostTag.tag_id)
            .where(Tag.slug == tag.strip())
        )
    if year:
        if dialect == "sqlite":
            stmt = stmt.where(func.strftime("%Y", Post.published_at) == str(year))
        else:
            stmt = stmt.where(func.year(Post.published_at) == year)
    if month:
        if dialect == "sqlite":
            stmt = stmt.where(func.strftime("%m", Post.published_at) == f"{month:02d}")
        else:
            stmt = stmt.where(func.month(Post.published_at) == month)
    rows = db.execute(stmt.order_by(Post.published_at.desc(), Post.created_at.desc()).limit(100)).unique().scalars().all()
    return [_post_public_item(post) for post in rows]


@router.get("/api/{slug}")
def api_post_detail(slug: str, db: Session = Depends(get_db)):
    post = db.execute(_post_query().where(Post.slug == slug, Post.status == "published")).unique().scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.view_count += 1
    db.commit()
    db.refresh(post)
    return _post_public_item(post)
