from fastapi import FastAPI

from src.service.routers import health_router

app = FastAPI(
    title="Guide Me",
    description="A guide for the user",
    version="0.1.0",
)

app.include_router(health_router)
