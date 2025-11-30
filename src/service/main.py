from fastapi import FastAPI

from service.middleware.exception_handler import setup_exception_handlers
from service.routers import health_router, location_router
from service.utils import setup_logfire

routers = [health_router, location_router]


app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
)

for router in routers:
    app.include_router(router)

setup_exception_handlers(app)
setup_logfire(app)
