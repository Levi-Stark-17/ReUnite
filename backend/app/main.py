import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (registers tables)
from app.config import get_settings, production_problems
from app.database import Base, SessionLocal, engine
from app.errors import AppError
from app.routers import (admin, admin_claims, admin_collection, admin_items, claims, collection,
                         matches, reports)
from app.seed_data import seed_categories
from app.services.items import run_sweep
from app.services.mailer import smtp_configured

settings = get_settings()
logger = logging.getLogger("app")


async def _sweeper():
    """Background loop: periodically flags long-unclaimed items."""
    while True:
        try:
            await asyncio.to_thread(run_sweep)
        except Exception:
            logger.exception("Unclaimed sweep failed")
        await asyncio.sleep(settings.sweep_interval_seconds)

os.makedirs(settings.upload_dir, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    errors, warnings = production_problems(settings)
    for w in warnings:
        logger.warning(w)
    if errors:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(errors))
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_categories(db)
    if settings.email_backend == "smtp" and not smtp_configured():
        logger.warning("EMAIL_BACKEND=smtp but SMTP_USER / SMTP_PASSWORD not set")
    if settings.secret_key.startswith("dev-only"):
        logger.warning("SECRET_KEY is the dev default; set a long random value in .env")
    sweeper = asyncio.create_task(_sweeper()) if settings.sweep_enabled else None
    yield
    if sweeper:
        sweeper.cancel()


PROD = settings.app_env == "production"
app = FastAPI(
    title=settings.app_name, version="1.0.0", lifespan=lifespan,
    # interactive API docs are a development tool: hidden in production
    docs_url=None if PROD else "/docs", redoc_url=None if PROD else "/redoc",
    openapi_url=None if PROD else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    content = {"detail": exc.detail}
    if exc.errors:
        content["errors"] = exc.errors
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(matches.router)
app.include_router(claims.router)
app.include_router(admin_claims.router)
app.include_router(admin_items.router)
app.include_router(admin_collection.router)
app.include_router(collection.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.app_name}
