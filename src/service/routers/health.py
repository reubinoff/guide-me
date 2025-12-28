from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

VERSION = "0.1.0"


class HealthCheckResponse(BaseModel):
    status: str = "ok"
    current_time: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    version: str = VERSION


health_router = APIRouter(
    prefix="/health",
    tags=["health"],
)


@health_router.get("", response_model=HealthCheckResponse, include_in_schema=False)
def health_check() -> HealthCheckResponse:
    return HealthCheckResponse()
