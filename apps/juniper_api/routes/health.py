"""Health check endpoints."""

from fastapi import APIRouter

from juniperware import __version__
from juniperware.core import get_settings

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    """Basic health check endpoint."""
    return {"status": "healthy"}


@router.get("/health/detailed")
def detailed_health() -> dict:
    """Detailed health check with system info."""
    settings = get_settings()
    return {
        "status": "healthy",
        "version": __version__,
        "environment": settings.env,
        "database": "sqlite" if settings.is_sqlite() else "postgresql",
    }
