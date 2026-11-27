"""FastAPI application entrypoint, middleware, lifespan setup, and safe error handling."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Callable, Optional

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import Settings, configure_logging
from backend.config import settings as default_settings
from backend.database.db import DatabaseManager
from backend.routes import analysis, analytics, reviews, system
from backend.services.ai_service import BaseAIProvider, create_ai_provider
from backend.services.prompt_service import PromptService
from backend.services.sentiment_service import SentimentService

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Simple per-client in-memory rate limiter for analysis endpoints."""

    def __init__(self, max_requests_per_minute: int) -> None:
        self.max_requests = max_requests_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_key: str) -> bool:
        if self.max_requests <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = self._buckets[client_key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


def create_app(
    custom_settings: Optional[Settings] = None,
    provider_factory: Callable[[Settings], BaseAIProvider] = create_ai_provider,
) -> FastAPI:
    """Application factory supporting clean dependency injection for production and tests."""
    app_settings = custom_settings or default_settings
    configure_logging(app_settings.log_level)

    db = DatabaseManager(app_settings.resolved_database_path)
    prompt_service = PromptService(
        prompt_path=app_settings.resolved_prompt_path,
        prompt_version=app_settings.prompt_version,
    )
    sentiment_service = SentimentService(
        db=db,
        prompt_service=prompt_service,
        settings=app_settings,
        provider_factory=provider_factory,
    )
    rate_limiter = SlidingWindowRateLimiter(app_settings.rate_limit_requests_per_minute)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        db.initialize()
        prompt_service.load_template()
        logger.info(
            "Startup complete | provider=%s | model=%s | ai_configured=%s",
            app_settings.ai_provider,
            app_settings.resolved_model,
            app_settings.is_ai_configured,
        )
        yield

    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description=(
            "Full-stack Generative AI Product Review Sentiment Analysis API with structured JSON "
            "validation, SQLite persistence, CSV batch processing, and aspect-level analytics."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.settings = app_settings
    app.state.db = db
    app.state.prompt_service = prompt_service
    app.state.sentiment_service = sentiment_service

    # Ensure state is initialized immediately even if TestClient doesn't enter lifespan in edge cases
    db.initialize()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.middleware("http")
    async def guard_request_limits(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > app_settings.max_request_body_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": "Request payload exceeds maximum allowed size."},
                    )
            except ValueError:
                pass

        if request.method == "POST" and request.url.path.startswith("/api/analyze"):
            client_ip = request.client.host if request.client else "unknown"
            if not rate_limiter.allow(client_ip):
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Too many analysis requests. Please wait a moment and try again."},
                )

        return await call_next(request)

    @app.exception_handler(Exception)
    async def safe_unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled backend error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal error occurred. Please try again."},
        )

    @app.get("/", tags=["System"])
    def root() -> dict:
        return {
            "service": app_settings.app_name,
            "version": app_settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
        }

    app.include_router(system.router)
    app.include_router(analysis.router)
    app.include_router(reviews.router)
    app.include_router(analytics.router)

    return app


app = create_app()
