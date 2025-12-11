from .auth import auth_router
from .gen_ai import gen_ai_router
from .health import health_router
from .location import location_router
from .places import places_router
from .users import users_router

__all__ = [
    "auth_router",
    "health_router",
    "location_router",
    "gen_ai_router",
    "users_router",
    "places_router",
]
