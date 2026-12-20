"""Liveness and readiness probes for container orchestrators and uptime checks."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.adapters.storage import StorageBackend
from app.api.deps import get_storage
from app.core.config import Settings, get_settings
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "env": settings.app_env,
        "vision_backend": settings.vision_backend,
    }


@router.get("/ready")
def readiness(
    response: Response,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
) -> dict:
    db_ok = False
    postgis_ok = False
    storage_ok = storage.is_healthy()

    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT PostGIS_Version()"))
            postgis_ok = True
        else:
            postgis_ok = True  # Non-PG local test mode
    except Exception:
        pass

    ready = db_ok and postgis_ok and storage_ok
    if not ready:
        response.status_code = 503

    return {
        "status": "ready" if ready else "degraded",
        "checks": {
            "database": db_ok,
            "postgis": postgis_ok,
            "storage": storage_ok,
        },
    }
