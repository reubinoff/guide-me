from .auth import auth_router
from .gen_ai import gen_ai_router
from .health import health_router
from .location import location_router

__all__ = ["auth_router", "health_router", "location_router", "gen_ai_router"]
