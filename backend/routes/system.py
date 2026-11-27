"""System health, backend status, and safe non-secret configuration endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.schemas.sentiment_schema import (
    CredentialsUpdateRequest,
    FetchModelsRequest,
    FetchModelsResponse,
)
from backend.services.ai_service import (
    AIAuthenticationError,
    AIConfigurationError,
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
    list_available_models,
)

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health")
def health_check(request: Request) -> dict:
    """Lightweight liveness & database readiness check."""
    db_ok = request.app.state.db.health_check()
    settings = request.app.state.settings
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "ai_provider": settings.ai_provider,
        "ai_model": settings.resolved_model,
        "ai_configured": settings.is_ai_configured,
        "version": settings.app_version,
    }


@router.get("/status")
def system_status(request: Request) -> dict:
    """Detailed operational status without exposing any credentials."""
    db = request.app.state.db
    settings = request.app.state.settings
    summary = db.get_analytics_summary()
    return {
        "backend_online": True,
        "database_connected": db.health_check(),
        "ai_provider": settings.ai_provider,
        "ai_model": settings.resolved_model,
        "ai_configured": settings.is_ai_configured,
        "prompt_version": settings.prompt_version,
        "stored_reviews": summary.total_reviews,
        "completed_reviews": summary.completed_reviews,
        "failed_reviews": summary.failed_reviews,
    }


@router.get("/config")
def public_config(request: Request) -> dict:
    """Return safe application configuration (never returns API keys)."""
    return request.app.state.settings.safe_public_config()


@router.post("/config/credentials")
def update_credentials(payload: CredentialsUpdateRequest, request: Request) -> dict:
    """Save AI provider/model/API key on the backend and return safe status only (key stays hidden)."""
    settings = request.app.state.settings
    try:
        settings.update_ai_credentials(
            provider=payload.ai_provider,
            model=payload.ai_model,
            api_key=payload.api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    return {
        "saved": True,
        "message": "Configuration saved on backend. API key is stored securely and hidden.",
        "config": settings.safe_public_config(),
    }


@router.delete("/config/credentials")
def clear_credentials(
    request: Request,
    provider: Optional[str] = Query(default=None),
) -> dict:
    """Remove the stored API key for the selected or active provider."""
    settings = request.app.state.settings
    try:
        settings.clear_ai_credentials(provider=provider)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    return {
        "cleared": True,
        "message": "API key removed from backend configuration.",
        "config": settings.safe_public_config(),
    }


@router.post("/config/models", response_model=FetchModelsResponse)
async def fetch_provider_models(payload: FetchModelsRequest, request: Request) -> FetchModelsResponse:
    """Fetch available models for a provider using the provided key or saved backend key."""
    settings = request.app.state.settings
    key_to_use = payload.api_key or (
        settings.get_provider_api_key(payload.ai_provider)
        if settings.is_provider_configured(payload.ai_provider)
        else ""
    )

    try:
        models = await list_available_models(
            provider=payload.ai_provider,
            api_key=key_to_use,
            timeout_seconds=min(settings.ai_timeout_seconds, 20.0),
        )
        return FetchModelsResponse(provider=payload.ai_provider, models=models)
    except AIConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except AIAuthenticationError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except AIRateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except AITimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
