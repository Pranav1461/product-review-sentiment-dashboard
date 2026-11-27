"""In-memory per-session credential vault for multi-user Bring-Your-Own-Key (BYOK) isolation."""

from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional

from backend.config import Settings


@dataclass
class SessionCredentialEntry:
    """Credentials scoped strictly to one user browser session (kept in RAM only)."""

    ai_provider: str = "gemini"
    ai_model: str = ""
    keys: dict[str, str] = field(default_factory=dict)
    cleared_providers: set[str] = field(default_factory=set)
    updated_at: float = field(default_factory=time.time)


class SessionVault:
    """Thread-safe LRU + TTL store isolating API keys per user session."""

    def __init__(self, *, max_sessions: int = 2000, ttl_seconds: int = 86400) -> None:
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._sessions: OrderedDict[str, SessionCredentialEntry] = OrderedDict()

    def _evict_expired_locked(self) -> None:
        now = time.time()
        expired = [sid for sid, entry in self._sessions.items() if now - entry.updated_at > self.ttl_seconds]
        for sid in expired:
            del self._sessions[sid]

    def get_entry(self, session_id: Optional[str]) -> Optional[SessionCredentialEntry]:
        if not session_id:
            return None
        with self._lock:
            self._evict_expired_locked()
            entry = self._sessions.get(session_id)
            if entry:
                self._sessions.move_to_end(session_id)
            return entry

    def set_credentials(
        self,
        *,
        session_id: Optional[str],
        provider: str,
        model: Optional[str],
        api_key: Optional[str],
        default_models: dict[str, str],
    ) -> str:
        """Create or update session credentials and return the session ID."""
        norm_provider = provider.strip().lower()
        sid = (session_id or "").strip() or secrets.token_urlsafe(24)

        with self._lock:
            self._evict_expired_locked()
            entry = self._sessions.get(sid) or SessionCredentialEntry()

            if api_key is not None and api_key.strip():
                cleaned_key = api_key.strip()
                if not Settings._is_valid_key_value(cleaned_key):
                    raise ValueError("Please provide a valid API key rather than a placeholder value.")
                entry.keys[norm_provider] = cleaned_key
                entry.cleared_providers.discard(norm_provider)
            elif not Settings._is_valid_key_value(entry.keys.get(norm_provider, "")):
                raise ValueError(f"An API key is required for provider '{norm_provider}'.")

            entry.ai_provider = norm_provider
            entry.ai_model = (model or "").strip() or default_models[norm_provider]
            entry.updated_at = time.time()

            self._sessions[sid] = entry
            self._sessions.move_to_end(sid)
            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)

        return sid

    def clear_credentials(self, *, session_id: Optional[str], provider: Optional[str] = None) -> None:
        if not session_id:
            return
        with self._lock:
            entry = self._sessions.get(session_id)
            if not entry:
                return
            target = (provider or entry.ai_provider).strip().lower()
            entry.keys.pop(target, None)
            entry.cleared_providers.add(target)
            entry.updated_at = time.time()

    def resolve_settings(self, base_settings: Settings, session_id: Optional[str]) -> Settings:
        """Return effective Settings for this request without mutating global base_settings."""
        entry = self.get_entry(session_id)

        if not base_settings.allow_server_key_fallback:
            # Strict BYOK isolation: zero server-level keys are ever shared with visitors
            updates: dict = {
                "gemini_api_key": "",
                "google_api_key": "",
                "anthropic_api_key": "",
                "openai_api_key": "",
            }
            if entry:
                updates.update(
                    {
                        "ai_provider": entry.ai_provider,
                        "ai_model": entry.ai_model,
                        "gemini_api_key": entry.keys.get("gemini", ""),
                        "anthropic_api_key": entry.keys.get("anthropic", ""),
                        "openai_api_key": entry.keys.get("openai", ""),
                    }
                )
            return base_settings.model_copy(update=updates)

        # Local dev / unit-test mode: allow server .env fallback when session has no override
        if not entry:
            return base_settings

        return base_settings.model_copy(
            update={
                "ai_provider": entry.ai_provider,
                "ai_model": entry.ai_model,
                "gemini_api_key": (
                    "" if "gemini" in entry.cleared_providers else entry.keys.get("gemini", base_settings.gemini_api_key)
                ),
                "google_api_key": "" if "gemini" in entry.cleared_providers else base_settings.google_api_key,
                "anthropic_api_key": (
                    ""
                    if "anthropic" in entry.cleared_providers
                    else entry.keys.get("anthropic", base_settings.anthropic_api_key)
                ),
                "openai_api_key": (
                    "" if "openai" in entry.cleared_providers else entry.keys.get("openai", base_settings.openai_api_key)
                ),
            }
        )
