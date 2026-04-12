"""FastAPI application entrypoint for Umit AI."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes.auth import router as auth_router
from backend.api.routes.diagnostic import router as diagnostic_router
from backend.config import settings

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Umit AI — Leukemia Diagnostic API",
    description="AI-powered leukemia screening from Complete Blood Count data",
    version="1.0.0",
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(diagnostic_router, prefix="/api/v1")


@app.get("/health")
async def health_check() -> dict:
    """Basic health check — used by Docker and load balancers."""
    from backend.models.ollama_client import OllamaClient

    ollama_ok = await OllamaClient().health_check()
    return {
        "status": "ok",
        "environment": settings.ENVIRONMENT,
        "model_version": settings.MODEL_VERSION,
        "ollama_reachable": ollama_ok,
    }


@app.on_event("startup")
async def startup_event() -> None:
    logger.info("Umit AI API starting — environment=%s", settings.ENVIRONMENT)
