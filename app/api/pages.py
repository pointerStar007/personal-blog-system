from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user_optional
from app.db.session import get_db
from app.models.post import Post
from app.models.taxonomy import Category, PostTag, Tag
from app.models.user import User

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory="app/templates")


def _sidebar_data(db: Session):
    categories = db.execute(
        select(Category, func.count(Post.id).label("count"))
        .outerjoin(Post, (Post.category_id == Category.id) & (Post.status == "published"))
        .group_by(Category.id)
        .order_by(Category.name.asc())
    ).all()

    tags = db.execute(
        select(Tag, func.count(PostTag.post_id).label("count"))
        .outerjoin(PostTag, PostTag.tag_id == Tag.id)
        .outerjoin(Post, (Post.id == PostTag.post_id) & (Post.status == "published"))
        .group_by(Tag.id)
        .order_by(func.count(PostTag.post_id).desc(), Tag.name.asc())
        .limit(20)
    ).all()

    dialect = db.bind.dialect.name if db.bind else ""
    if dialect == "sqlite":
        year_expr = func.strftime("%Y", Post.published_at)
        month_expr = func.strftime("%m", Post.published_at)
    else:
        year_expr = func.year(Post.published_at)
        month_expr = func.month(Post.published_at)

    archive_rows = db.execute(
        select(year_expr.label("year"), month_expr.label("month"), func.count(Post.id).label("count"))
        .where(Post.status == "published", Post.published_at.is_not(None))
        .group_by(year_expr, month_expr)
        .order_by(year_expr.desc(), month_expr.desc())
    ).all()

    return categories, tags, archive_rows


def _post_base_query():
    return (
        select(Post)
        .options(
            joinedload(Post.author),
            joinedload(Post.category),
            joinedload(Post.tag_relations).joinedload(PostTag.tag),
        )
        .where(Post.status == "published")
    )


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
    q: str = "",
    category: str = "",
    tag: str = "",
    year: int | None = None,
    month: int | None = None,
):
    stmt = _post_base_query()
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
    dialect = db.bind.dialect.name if db.bind else ""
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

    featured = (
        db.execute(_post_base_query().where(Post.is_featured.is_(True)).order_by(Post.published_at.desc()).limit(4))
        .unique()
        .scalars()
        .all()
    )
    posts = db.execute(stmt.order_by(Post.published_at.desc(), Post.created_at.desc()).limit(24)).unique().scalars().all()
    categories, tags, archives = _sidebar_data(db)
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "request": request,
            "posts": posts,
            "featured": featured,
            "categories": categories,
            "tags": tags,
            "archives": archives,
            "filters": {
                "q": q,
                "category": category,
                "tag": tag,
                "year": year or "",
                "month": month or "",
            },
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
    post = (
        db.execute(
            _post_base_query()
            .where(Post.slug == slug)
            .options(
                joinedload(Post.author),
                joinedload(Post.category),
                joinedload(Post.tag_relations).joinedload(PostTag.tag),
            )
        )
        .unique()
        .scalar_one_or_none()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.view_count += 1
    db.commit()
    categories, tags, archives = _sidebar_data(db)
    latest = (
        db.execute(_post_base_query().where(Post.id != post.id).order_by(desc(Post.published_at)).limit(6))
        .unique()
        .scalars()
        .all()
    )
    return templates.TemplateResponse(
        request,
        "post_detail.html",
        {
            "request": request,
            "post": post,
            "latest_posts": latest,
            "categories": categories,
            "tags": tags,
            "archives": archives,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
        },
    )

