from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.services.security import decode_access_token, extract_raw_csrf_token


def get_current_user_optional(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except HTTPException:
        return None
    username = payload.get("sub")
    if not username:
        return None
    return db.query(User).filter(User.username == username).first()


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    user = get_current_user_optional(request=request, db=db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required",
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )
    return user


async def validate_csrf(request: Request) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    csrf_cookie = request.cookies.get("csrf_token", "")
    if not csrf_cookie:
        raise HTTPException(status_code=403, detail="CSRF cookie missing")

    header_token = request.headers.get("x-csrf-token")
    raw_cookie = extract_raw_csrf_token(csrf_cookie)
    if raw_cookie is None:
        raise HTTPException(status_code=403, detail="Invalid CSRF cookie")

    form_token = None
    content_type = request.headers.get("content-type", "")
    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form_data = await request.form()
        value = form_data.get("csrf_token")
        if value is not None:
            form_token = str(value)

    if header_token and header_token == raw_cookie:
        return
    if form_token and form_token == raw_cookie:
        return

    raise HTTPException(status_code=403, detail="Invalid CSRF token")
