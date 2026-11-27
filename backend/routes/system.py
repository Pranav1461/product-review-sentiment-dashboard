"""System health, backend status, and per-session BYOK credential endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from backend.config import DEFAULT_MODELS, Settings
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

SESSION_COOKIE_NAME = "sp_session_id"


def extract_session_id(request: Request) -> Optional[str]:
    """Read opaque session ID from X-Session-Id header or HttpOnly cookie."""
    header_sid = (request.headers.get("x-session-id") or "").strip()
    if header_sid:
        return header_sid
    cookie_sid = (request.cookies.get(SESSION_COOKIE_NAME) or "").strip()
    return cookie_sid or None


def resolve_request_settings(request: Request) -> Settings:
    """Resolve effective Settings for this visitor session (strictly isolated in BYOK mode)."""
    sid = extract_session_id(request)
    return request.app.state.session_vault.resolve_settings(request.app.state.settings, sid)


@router.api_route("/health", methods=["GET", "HEAD"])
def health_check(request: Request) -> dict:
    """Lightweight liveness & database readiness check."""
    db_ok = request.app.state.db.health_check()
    eff = resolve_request_settings(request)
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "ai_provider": eff.ai_provider,
        "ai_model": eff.resolved_model,
        "ai_configured": eff.is_ai_configured,
        "byok_only": not eff.allow_server_key_fallback,
        "version": eff.app_version,
    }


@router.get("/status")
def system_status(request: Request) -> dict:
    """Detailed operational status without exposing any credentials."""
    db = request.app.state.db
    eff = resolve_request_settings(request)
    summary = db.get_analytics_summary()
    return {
        "backend_online": True,
        "database_connected": db.health_check(),
        "ai_provider": eff.ai_provider,
        "ai_model": eff.resolved_model,
        "ai_configured": eff.is_ai_configured,
        "byok_only": not eff.allow_server_key_fallback,
        "prompt_version": eff.prompt_version,
        "stored_reviews": summary.total_reviews,
        "completed_reviews": summary.completed_reviews,
        "failed_reviews": summary.failed_reviews,
    }


@router.get("/config")
def public_config(request: Request) -> dict:
    """Return safe application configuration (never returns API keys)."""
    return resolve_request_settings(request).safe_public_config()


@router.post("/config/credentials")
def update_credentials(payload: CredentialsUpdateRequest, request: Request, response: Response) -> dict:
    """Save AI provider/model/API key for this user's isolated session only (key stays hidden)."""
    base_settings: Settings = request.app.state.settings
    vault = request.app.state.session_vault
    existing_sid = extract_session_id(request)

    try:
        sid = vault.set_credentials(
            session_id=existing_sid,
            provider=payload.ai_provider,
            model=payload.ai_model,
            api_key=payload.api_key,
            default_models=DEFAULT_MODELS,
        )
        # In local single-user dev when server-key fallback is explicitly enabled and no session existed,
        # also optionally persist to local .env if no prior session key was used.
        if base_settings.allow_server_key_fallback and base_settings.app_env == "development":
            base_settings.update_ai_credentials(
                provider=payload.ai_provider,
                model=payload.ai_model,
                api_key=payload.api_key,
                persist_env=True,
            )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    is_https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=sid,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=86400,
    )

    eff = vault.resolve_settings(base_settings, sid)
    return {
        "saved": True,
        "session_id": sid,
        "message": "Your API key is saved privately for your session and hidden from view.",
        "config": eff.safe_public_config(),
    }


@router.delete("/config/credentials")
def clear_credentials(
    request: Request,
    provider: Optional[str] = Query(default=None),
) -> dict:
    """Remove the stored API key from this user's session."""
    base_settings: Settings = request.app.state.settings
    vault = request.app.state.session_vault
    sid = extract_session_id(request)

    try:
        vault.clear_credentials(session_id=sid, provider=provider)
        if base_settings.allow_server_key_fallback and base_settings.app_env == "development":
            base_settings.clear_ai_credentials(provider=provider)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    eff = vault.resolve_settings(base_settings, sid)
    return {
        "cleared": True,
        "message": "Your API key was removed from this session.",
        "config": eff.safe_public_config(),
    }


@router.post("/config/models", response_model=FetchModelsResponse)
async def fetch_provider_models(payload: FetchModelsRequest, request: Request) -> FetchModelsResponse:
    """Fetch available models for a provider using the provided key or the caller's session key."""
    eff = resolve_request_settings(request)
    key_to_use = payload.api_key or (
        eff.get_provider_api_key(payload.ai_provider)
        if eff.is_provider_configured(payload.ai_provider)
        else ""
    )

    try:
        models = await list_available_models(
            provider=payload.ai_provider,
            api_key=key_to_use,
            timeout_seconds=min(eff.ai_timeout_seconds, 20.0),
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
