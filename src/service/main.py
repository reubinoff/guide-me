from fastapi import FastAPI

from service.middleware.exception_handler import setup_exception_handlers
from service.routers import gen_ai_router, health_router, location_router
from service.utils import setup_logfire

routers = [health_router, location_router, gen_ai_router]


app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
)
setup_logfire(app)
setup_exception_handlers(app)

for router in routers:
    app.include_router(router)
