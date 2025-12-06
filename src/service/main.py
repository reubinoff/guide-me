from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from service.config import get_config
from service.middleware.exception_handler import setup_exception_handlers
from service.routers import auth_router, gen_ai_router, health_router, location_router
from service.utils import setup_logfire
from service.utils.init_db import init_tables

routers = [health_router, auth_router, location_router, gen_ai_router]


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
setup_logfire(app)
setup_exception_handlers(app)

for router in routers:
    app.include_router(router)
