from fastapi import FastAPI

from src.service.middleware import setup_exception_handlers
from src.service.routers import health_router, location_router
from src.service.utils import setup_logfire

routers = [health_router, location_router]

app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
)

setup_logfire(app)
setup_exception_handlers(app)

for router in routers:
    app.include_router(router)
