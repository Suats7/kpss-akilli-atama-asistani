from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.api.routes_analyzer import router as analyzer_router
from app.api.routes_applications import router as applications_router
from app.api.routes_auth import router as auth_router
from app.api.routes_matching import router as matching_router
from app.api.routes_notifications_sources import router as notif_sources_router
from app.api.routes_profile import router as profile_router
from app.config import get_settings
from app.db.base import Base, utc_now
from app.db.models import (
    Announcement,
    AnnouncementPosition,
    CollectorRun,
    TrackedApplication,
)
from app.db.seed import ensure_reference_data, seed_demo_announcements
from app.db.session import SessionLocal, engine, get_db
from app.scheduler.jobs import start_scheduler, stop_scheduler
from app.security.csrf import FetchMetadataMiddleware
from app.security.headers import SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.app_env != "test":
        if settings.database_url.startswith("sqlite"):
            Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            ensure_reference_data(db)
            if settings.seed_demo_data:
                seed_demo_announcements(db)
            else:
                db.commit()
        finally:
            db.close()
        start_scheduler()
    yield
    stop_scheduler()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )

    # Katman sırası: CORS -> FetchMetadata (cross-site bloklama) -> SecurityHeaders (CSP/XFO/HSTS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    app.add_middleware(FetchMetadataMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get(f"{settings.api_prefix}/health", tags=["Sistem"])
    def health_check(db: Session = Depends(get_db)) -> dict[str, object]:
        db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": "1.0.0",
            "timestamp": utc_now().isoformat(),
        }

    @app.get(f"{settings.api_prefix}/health/ready", tags=["Sistem"])
    def readiness_check(db: Session = Depends(get_db)) -> dict[str, object]:
        try:
            db.execute(text("SELECT 1"))
            tables = set(inspect(db.get_bind()).get_table_names())
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Veritabanı hazırlık kontrolü başarısız.",
            ) from exc

        required_tables = {
            "users",
            "announcements",
            "announcement_positions",
            "candidate_tracked_applications",
            "notification_channel_prefs",
        }
        schema_ready = required_tables.issubset(tables)
        return {
            "status": "ready" if schema_ready else "degraded",
            "db_ok": True,
            "schema_ready": schema_ready,
            "redis_configured": bool(settings.redis_url),
            "smtp_configured": bool(settings.smtp_host),
            "telegram_configured": bool(settings.telegram_bot_token),
            "gemini_configured": bool(settings.gemini_api_key),
            "scheduler_enabled": settings.enable_scheduler,
            "timestamp": utc_now().isoformat(),
        }

    @app.get(f"{settings.api_prefix}/health/metrics", tags=["Sistem"])
    def system_metrics(db: Session = Depends(get_db)) -> dict[str, object]:
        verified = int(
            db.scalar(
                select(func.count(Announcement.id)).where(Announcement.is_demo.is_(False))
            )
            or 0
        )
        demo = int(
            db.scalar(
                select(func.count(Announcement.id)).where(Announcement.is_demo.is_(True))
            )
            or 0
        )
        positions = int(db.scalar(select(func.count(AnnouncementPosition.id))) or 0)
        tracked = int(db.scalar(select(func.count(TrackedApplication.id))) or 0)
        runs_ok = int(
            db.scalar(
                select(func.count(CollectorRun.id)).where(CollectorRun.status == "SUCCESS")
            )
            or 0
        )
        runs_failed = int(
            db.scalar(
                select(func.count(CollectorRun.id)).where(CollectorRun.status == "FAILED")
            )
            or 0
        )
        return {
            "verified_announcements": verified,
            "demo_announcements": demo,
            "total_positions": positions,
            "tracked_applications": tracked,
            "collector_runs_success": runs_ok,
            "collector_runs_failed": runs_failed,
            "timestamp": utc_now().isoformat(),
        }

    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(profile_router, prefix=settings.api_prefix)
    app.include_router(matching_router, prefix=settings.api_prefix)
    app.include_router(notif_sources_router, prefix=settings.api_prefix)
    app.include_router(applications_router, prefix=settings.api_prefix)
    app.include_router(analyzer_router, prefix=settings.api_prefix)

    return app


app = create_app()
