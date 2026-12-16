"""Health-check endpoint for service readiness and metadata."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application health check",
    description="Returns service liveness status, version, environment, and UTC timestamp.",
)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return current application health metadata."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )

