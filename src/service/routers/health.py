from datetime import UTC, datetime

from fastapi import APIRouter

health_router = APIRouter(
    prefix="/health",
    tags=["health"],
)


@health_router.get("")
def health_check() -> dict[str, str]:
    current_time = datetime.now(UTC).isoformat()
    return {"status": "ok", "current_time": current_time}
