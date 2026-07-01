"""
app/main.py

This is the ONLY file uvicorn talks to directly. Its job is small on
purpose: create the FastAPI app, wire up config, wire up routers, done.
No business logic lives here -- that's the whole point of layering.

Run it with:
    uvicorn app.main:app --reload

`--reload` watches your files and restarts the server on every save.
Use it in development only, never in production.
"""

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    version="0.1.0",
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
async def health_check() -> dict:
    """
    A health check endpoint is a real-world convention, not busywork.
    Load balancers, Kubernetes, and monitoring tools ping endpoints
    like this every few seconds to know if your service is alive.
    It's usually the FIRST endpoint any production API has.
    """
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }

