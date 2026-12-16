from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import (
    academic, ai, app_config, auth, community, downloads, learning, legal, lecture_study, lectures, my_classes, notifications, study_help,
    study_plan, subjects, teacher, users,
)
from app.core.config import get_settings
from app.core.exceptions import MasarkError, masark_error_handler
from app.core.firebase import init_firebase
from app.core import dashboard
from app.core.logging_config import configure_logging
from app.core.rate_limit import limiter
from app.jobs.scheduler import start_scheduler, stop_scheduler

settings = get_settings()
configure_logging(debug=settings.DEBUG)
log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_firebase()
    if settings.SCHEDULER_ENABLED:
        start_scheduler()
    log.info("app.startup", environment=settings.ENVIRONMENT)
    yield
    if settings.SCHEDULER_ENABLED:
        stop_scheduler()
    log.info("app.shutdown")


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url=None,
    lifespan=lifespan,
)

# Compress responses (the Geography map data file is ~1 MB of JSON; gzip makes it ~370 KB)
app.add_middleware(GZipMiddleware, minimum_size=1024)

# --- Security middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Masark-Side"],
)

if settings.ENVIRONMENT == "production":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.ENVIRONMENT == "production":
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


# --- Rate limiting ---
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# --- Domain error handling ---
app.add_exception_handler(MasarkError, masark_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        # `ctx` can hold the raw exception object from custom validators (not JSON serializable)
        content={"detail": "Invalid request",
                 "errors": [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]},
    )


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok"}


# --- Routers ---
app.include_router(legal.router)  # public /privacy and /delete-account pages (no prefix)
app.include_router(downloads.router)  # public /get install links for the QR code (no prefix)
dashboard.mount(app)  # the parent / teacher web dashboard at /dashboard (no prefix)
prefix = settings.API_V1_PREFIX
app.include_router(app_config.router, prefix=prefix)
app.include_router(auth.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
app.include_router(subjects.router, prefix=prefix)
app.include_router(lectures.router, prefix=prefix)
app.include_router(lecture_study.router, prefix=prefix)
app.include_router(study_plan.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(notifications.router, prefix=prefix)
app.include_router(learning.router, prefix=prefix)
app.include_router(academic.router, prefix=prefix)
app.include_router(study_help.router, prefix=prefix)
app.include_router(teacher.router, prefix=prefix)
app.include_router(my_classes.router, prefix=prefix)
app.include_router(community.router, prefix=prefix)
