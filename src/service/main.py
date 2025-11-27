from fastapi import FastAPI

from src.service.routers import health_router
from src.service.utils import setup_logfire

app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
)

setup_logfire(app)

app.include_router(health_router)
