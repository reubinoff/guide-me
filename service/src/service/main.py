from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from service.config import get_config
from service.logic.places.sessions import close_sessions
from service.middleware.exception_handler import setup_exception_handlers
from service.routers import (
    auth_router,
    gen_ai_router,
    health_router,
    location_router,
    places_router,
    users_router,
)
from service.utils import setup_logfire
from service.utils.init_db import init_tables

routers = [
    health_router,
    auth_router,
    location_router,
    gen_ai_router,
    users_router,
    places_router,
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    init_tables(get_config().db)
    try:
        yield
    finally:
        await close_sessions()


app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/robots.txt", response_class=Response, include_in_schema=False)
async def robots_txt() -> Response:
    content = "User-agent: *\nDisallow: /\n"
    return Response(content=content, media_type="text/plain")


# Configure CORS
config = get_config()
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors.allowed_origins,
    allow_credentials=config.cors.allow_credentials,
    allow_methods=config.cors.allow_methods,
    allow_headers=config.cors.allow_headers,
)

setup_logfire(app)
setup_exception_handlers(app)

for router in routers:
    app.include_router(router)
