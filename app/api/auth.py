from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, validate_csrf
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginInput, RegisterInput
from app.services.security import (
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
templates = Jinja2Templates(directory="app/templates")


def _auth_redirect(path: str = "/") -> RedirectResponse:
    return RedirectResponse(url=path, status_code=status.HTTP_303_SEE_OTHER)


def _set_auth_cookie(response: RedirectResponse, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=settings.app_cookie_secure,
        samesite="strict",
        max_age=60 * 60 * 24,
        path="/",
    )


@router.get("/register")
def register_page(request: Request, current_user: User | None = Depends(get_current_user_optional)):
    if current_user:
        return _auth_redirect("/")
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "error": None,
        },
    )


@router.post("/register", dependencies=[Depends(validate_csrf)])
def register_action(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    payload = RegisterInput(username=username, email=email, password=password)
    existing_user = db.execute(
        select(User).where(or_(User.username == payload.username, User.email == payload.email))
    ).scalar_one_or_none()
    if existing_user:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "request": request,
                "current_user": None,
                "csrf_token": request.state.csrf_token,
                "error": "Username or email already exists",
            },
            status_code=400,
        )

    user_count = db.execute(select(func.count()).select_from(User)).scalar_one()
    is_admin = user_count == 0
    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_admin=is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.username)
    response = _auth_redirect("/")
    _set_auth_cookie(response, token)
    return response


@router.get("/login")
def login_page(request: Request, current_user: User | None = Depends(get_current_user_optional)):
    if current_user:
        return _auth_redirect("/")
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "request": request,
            "current_user": current_user,
            "csrf_token": request.state.csrf_token,
            "error": None,
        },
    )


@router.post("/login", dependencies=[Depends(validate_csrf)])
def login_action(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    payload = LoginInput(username=username, password=password)
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "request": request,
                "current_user": None,
                "csrf_token": request.state.csrf_token,
                "error": "Invalid credentials",
            },
            status_code=401,
        )

    token = create_access_token(user.username)
    response = _auth_redirect("/")
    _set_auth_cookie(response, token)
    return response


@router.post("/logout", dependencies=[Depends(validate_csrf)])
def logout_action() -> RedirectResponse:
    response = _auth_redirect("/")
    response.delete_cookie("access_token", path="/")
    return response


@router.get("/me")
def me(current_user: User | None = Depends(get_current_user_optional)):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return {
        "username": current_user.username,
        "email": current_user.email,
        "is_admin": current_user.is_admin,
        "created_at": datetime.fromtimestamp(current_user.created_at.timestamp(), tz=timezone.utc).isoformat(),
    }
