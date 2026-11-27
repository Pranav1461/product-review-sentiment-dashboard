"""Application configuration with strict secret isolation and startup validation."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-4-hydrogen",
    "anthropic": "claude-3-5-haiku-latest",
    "openai": "gpt-4o-mini",
}

SUPPORTED_PROVIDERS = ("gemini", "anthropic", "openai")


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SentimentPulse Product Review Analytics"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    ai_provider: Literal["gemini", "anthropic", "openai"] = "gemini"
    ai_model: str = ""
    gemini_api_key: str = Field(default="", repr=False)
    google_api_key: str = Field(default="", repr=False)
    anthropic_api_key: str = Field(default="", repr=False)
    openai_api_key: str = Field(default="", repr=False)

    ai_timeout_seconds: float = 45.0
    ai_max_retries: int = 2
    batch_chunk_size: int = 10
    max_batch_reviews: int = 100
    max_review_length: int = 5000
    max_csv_size_mb: int = 5

    database_path: str = "./data/sentiment_reviews.db"
    prompt_version: str = "1.0.0"
    prompt_file: str = "./prompts/sentiment_prompt.txt"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_requests_per_minute: int = 60
    max_request_body_bytes: int = 6 * 1024 * 1024
    allow_server_key_fallback: bool = True
    serve_frontend: str = "auto"

    @field_validator("ai_provider", mode="before")
    @classmethod
    def _normalize_provider(cls, value: str) -> str:
        normalized = (value or "gemini").strip().lower()
        if normalized not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported AI_PROVIDER '{value}'. Must be one of {SUPPORTED_PROVIDERS}.")
        return normalized

    @field_validator("batch_chunk_size")
    @classmethod
    def _validate_chunk_size(cls, value: int) -> int:
        if value < 1 or value > 50:
            raise ValueError("BATCH_CHUNK_SIZE must be between 1 and 50.")
        return value

    @field_validator("max_batch_reviews")
    @classmethod
    def _validate_max_batch(cls, value: int) -> int:
        if value < 1 or value > 500:
            raise ValueError("MAX_BATCH_REVIEWS must be between 1 and 500.")
        return value

    @property
    def resolved_model(self) -> str:
        """Return configured model or provider default."""
        return self.ai_model.strip() or DEFAULT_MODELS[self.ai_provider]

    @property
    def resolved_database_path(self) -> Path:
        """Resolve database path relative to project root if not absolute."""
        path = Path(self.database_path)
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @property
    def resolved_prompt_path(self) -> Path:
        """Resolve prompt file path relative to project root if not absolute."""
        path = Path(self.prompt_file)
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins safely."""
        origins = [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]
        return origins or ["http://localhost:5173"]

    def get_provider_api_key(self, provider: str | None = None) -> str:
        """Return API key for requested or active provider (backend internal use only)."""
        target = (provider or self.ai_provider).lower()
        if target == "gemini":
            return (self.gemini_api_key or self.google_api_key or "").strip()
        if target == "anthropic":
            return self.anthropic_api_key.strip()
        if target == "openai":
            return self.openai_api_key.strip()
        return ""

    @property
    def is_ai_configured(self) -> bool:
        """Whether the currently selected provider has a non-empty, non-placeholder API key."""
        return self.is_provider_configured(self.ai_provider)

    @staticmethod
    def _is_valid_key_value(key: str) -> bool:
        cleaned = (key or "").strip()
        if not cleaned:
            return False
        placeholder_prefixes = ("your_", "sk-your", "replace_", "changeme")
        return not cleaned.lower().startswith(placeholder_prefixes)

    def is_provider_configured(self, provider: str) -> bool:
        """Return whether a specific provider has a non-empty, non-placeholder API key."""
        return self._is_valid_key_value(self.get_provider_api_key(provider))

    def update_ai_credentials(
        self,
        *,
        provider: Literal["gemini", "anthropic", "openai"],
        model: str | None = None,
        api_key: str | None = None,
        persist_env: bool = True,
        env_path: Path | None = None,
    ) -> None:
        """Update active provider/model/key in memory and optionally persist to gitignored .env."""
        normalized_provider = self._normalize_provider(provider)
        key_attr_map = {
            "gemini": ("gemini_api_key", "GEMINI_API_KEY"),
            "anthropic": ("anthropic_api_key", "ANTHROPIC_API_KEY"),
            "openai": ("openai_api_key", "OPENAI_API_KEY"),
        }
        attr_name, env_var_name = key_attr_map[normalized_provider]

        if api_key is not None and api_key.strip():
            cleaned_key = api_key.strip()
            if not self._is_valid_key_value(cleaned_key):
                raise ValueError("Please provide a valid API key rather than a placeholder value.")
            setattr(self, attr_name, cleaned_key)
        elif not self.is_provider_configured(normalized_provider):
            raise ValueError(f"An API key is required for provider '{normalized_provider}'.")

        self.ai_provider = normalized_provider  # type: ignore[assignment]
        resolved_model = (model or "").strip() or DEFAULT_MODELS[normalized_provider]
        self.ai_model = resolved_model

        if persist_env and self.app_env != "test":
            target_env = env_path or (PROJECT_ROOT / ".env")
            updates = {
                "AI_PROVIDER": normalized_provider,
                "AI_MODEL": resolved_model,
            }
            if api_key is not None and api_key.strip():
                updates[env_var_name] = api_key.strip()
            _persist_env_file(target_env, updates)

    def clear_ai_credentials(
        self,
        *,
        provider: str | None = None,
        persist_env: bool = True,
        env_path: Path | None = None,
    ) -> None:
        """Clear stored API key for the target or active provider."""
        target = self._normalize_provider(provider or self.ai_provider)
        if target == "gemini":
            self.gemini_api_key = ""
            self.google_api_key = ""
            updates = {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}
        elif target == "anthropic":
            self.anthropic_api_key = ""
            updates = {"ANTHROPIC_API_KEY": ""}
        else:
            self.openai_api_key = ""
            updates = {"OPENAI_API_KEY": ""}

        if persist_env and self.app_env != "test":
            target_env = env_path or (PROJECT_ROOT / ".env")
            _persist_env_file(target_env, updates)

    def safe_public_config(self) -> dict:
        """Return non-sensitive configuration metadata safe to expose to the frontend."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "environment": self.app_env,
            "byok_only": not self.allow_server_key_fallback,
            "ai_provider": self.ai_provider,
            "ai_model": self.resolved_model,
            "ai_configured": self.is_ai_configured,
            "configured_providers": {p: self.is_provider_configured(p) for p in SUPPORTED_PROVIDERS},
            "provider_defaults": DEFAULT_MODELS,
            "prompt_version": self.prompt_version,
            "batch_chunk_size": self.batch_chunk_size,
            "max_batch_reviews": self.max_batch_reviews,
            "max_review_length": self.max_review_length,
            "max_csv_size_mb": self.max_csv_size_mb,
            "rate_limit_requests_per_minute": self.rate_limit_requests_per_minute,
        }


def _persist_env_file(env_path: Path, updates: dict[str, str]) -> None:
    """Safely update key=value lines in local .env without logging or failing on read-only hosts."""
    try:
        if env_path.exists():
            lines = env_path.read_text(encoding="utf-8").splitlines()
        else:
            example_path = env_path.parent / ".env.example"
            lines = example_path.read_text(encoding="utf-8").splitlines() if example_path.exists() else []

        remaining = dict(updates)
        new_lines: list[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                new_lines.append(line)
                continue
            key_part = line.split("=", 1)[0].strip()
            if key_part in remaining:
                new_lines.append(f"{key_part}={remaining.pop(key_part)}")
            else:
                new_lines.append(line)

        for key_part, val in remaining.items():
            new_lines.append(f"{key_part}={val}")

        env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    except OSError as exc:
        logging.getLogger(__name__).warning("Could not persist .env updates (%s); kept in runtime memory.", type(exc).__name__)


def configure_logging(level: str = "INFO") -> None:
    """Configure structured logging without exposing secrets."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


settings = Settings()
