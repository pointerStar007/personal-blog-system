from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import auth, pages, posts
from app.core.config import get_settings
from app.db.bootstrap import migrate_schema
from app.db.base import Base
from app.db.session import engine
from app.services.security import generate_csrf_token, sign_csrf_token


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    migrate_schema(engine)
    Path(settings.app_upload_dir).mkdir(parents=True, exist_ok=True)
    yield


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: https:; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "base-uri 'none'; "
            "frame-ancestors 'none'"
        )
        return response


class CSRFCookieMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        csrf_cookie = request.cookies.get("csrf_token")
        should_set_cookie = False

        if csrf_cookie and "." in csrf_cookie:
            raw_token = csrf_cookie.split(".", 1)[0]
        else:
            raw_token = generate_csrf_token()
            should_set_cookie = True

        request.state.csrf_token = raw_token
        response = await call_next(request)
        if should_set_cookie:
            signed = sign_csrf_token(raw_token)
            response.set_cookie(
                key="csrf_token",
                value=signed,
                httponly=True,
                secure=settings.app_cookie_secure,
                samesite="strict",
                path="/",
            )
        return response


settings = get_settings()
Path(settings.app_upload_dir).mkdir(parents=True, exist_ok=True)
app = FastAPI(title=settings.app_name, debug=settings.app_debug, lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(CSRFCookieMiddleware)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/uploads", StaticFiles(directory=settings.app_upload_dir), name="uploads")
app.include_router(auth.router)
app.include_router(posts.router)
app.include_router(pages.router)


@app.get("/healthz")
def healthcheck():
    return {"status": "ok", "env": settings.app_env}


@app.exception_handler(Exception)
async def global_exception_handler(_: Request, exc: Exception):
    if settings.app_debug:
        return JSONResponse(
            status_code=500,
            content={"detail": f"{type(exc).__name__}: {exc}"},
        )
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
