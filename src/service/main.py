from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from service.config import get_config
from service.middleware.auth_middleware import AuthMiddleware
from service.middleware.exception_handler import setup_exception_handlers
from service.routers import auth_router, gen_ai_router, health_router, location_router, places_router, users_router
from service.utils import setup_logfire
from service.utils.init_db import init_tables

routers = [health_router, auth_router, location_router, gen_ai_router, users_router, places_router]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    init_tables(get_config().db)
    yield


app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS
config = get_config()
app.add_middleware(
    CORSMiddleware,  # type: ignore  # noqa: PGH003
    allow_origins=config.cors.allowed_origins,
    allow_credentials=config.cors.allow_credentials,
    allow_methods=config.cors.allow_methods,
    allow_headers=config.cors.allow_headers,
)
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)  # type: ignore[invalid-argument-type]
app.add_middleware(AuthMiddleware)  # type: ignore[invalid-argument-type]

setup_logfire(app)
setup_exception_handlers(app)

for router in routers:
    app.include_router(router)
