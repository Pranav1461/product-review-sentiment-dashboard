"""Configurable Generative AI provider layer isolated from sentiment business logic."""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any

from backend.config import Settings
from backend.schemas.sentiment_schema import AIBatchResponse, ModelOption

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    """Base error for generative AI provider failures."""

    status_code: int = 502
    retryable: bool = False


class AIConfigurationError(AIProviderError):
    """Raised when the AI provider credentials or configuration are missing/invalid."""

    status_code = 503
    retryable = False


class AIAuthenticationError(AIProviderError):
    """Raised when the provider rejects the configured API key."""

    status_code = 401
    retryable = False


class AIRateLimitError(AIProviderError):
    """Raised when the AI provider rate limit or quota is exceeded."""

    status_code = 429
    retryable = True


class AITimeoutError(AIProviderError):
    """Raised when the AI provider request exceeds configured timeout."""

    status_code = 504
    retryable = True


class BaseAIProvider(ABC):
    """Abstract interface for generative AI text/JSON providers."""

    provider_name: str

    def __init__(self, model: str, api_key: str, timeout_seconds: float = 45.0) -> None:
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    @abstractmethod
    async def generate_structured_json(self, prompt: str) -> str:
        """Execute model inference and return raw JSON text."""


def _classify_provider_exception(exc: Exception, provider_name: str) -> AIProviderError:
    """Map SDK/HTTP exceptions into sanitized, user-safe AIProviderError subclasses."""
    if isinstance(exc, AIProviderError):
        return exc

    msg = str(exc)
    lower = msg.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)

    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)) or "timed out" in lower or "timeout" in lower:
        return AITimeoutError(f"{provider_name} request timed out after waiting for a response.")

    if status in (401, 403) or any(
        token in lower for token in ("api key", "invalid_api_key", "authentication", "unauthorized", "permission denied")
    ):
        return AIAuthenticationError(
            f"{provider_name} authentication failed. Verify your backend API key configuration."
        )

    if status == 429 or any(token in lower for token in ("rate limit", "quota", "too many requests", "429")):
        return AIRateLimitError(f"{provider_name} rate limit exceeded. Please wait briefly and retry.")

    if status in (500, 502, 503, 504) or any(
        token in lower for token in ("unavailable", "high demand", "overloaded", "connection", "network", "dns")
    ):
        err = AIProviderError(
            f"{provider_name} is temporarily overloaded or unavailable. Try another model in Settings or retry shortly."
        )
        err.status_code = 503
        err.retryable = True
        return err

    if status in (400, 404) and any(
        token in lower for token in ("not found", "does not exist", "not supported", "invalid model", "unknown model")
    ):
        err = AIProviderError(
            f"The selected {provider_name} model is not available for this API key. Choose another model in Settings."
        )
        err.status_code = 400
        err.retryable = False
        return err

    err = AIProviderError(f"{provider_name} failed to process the request.")
    err.status_code = 502
    err.retryable = False
    return err


class GeminiProvider(BaseAIProvider):
    """Official Google GenAI SDK provider (Interactions API primary, generate_content fallback)."""

    provider_name = "gemini"

    def _call_sync(self, prompt: str) -> str:
        from google import genai
        from google.genai import types

        # Disable hidden multi-minute SDK tenacity retries so our service controls timeouts & UX cleanly
        client = genai.Client(
            api_key=self.api_key,
            http_options={"retry_options": {"attempts": 1}},
        )

        per_call_timeout = min(self.timeout_seconds, 12.0)

        try:
            interaction = client.interactions.create(
                model=self.model,
                input=prompt,
                generation_config={"temperature": 0.1},
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": AIBatchResponse.model_json_schema(),
                },
                store=False,
                timeout=per_call_timeout,
            )
            text = getattr(interaction, "output_text", None)
            if text:
                return text
        except Exception as exc:
            lower = str(exc).lower()
            status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            should_fallback = (
                status in (400, 404, 429, 503, 504)
                or isinstance(exc, (TimeoutError, asyncio.TimeoutError))
                or any(
                    token in lower
                    for token in (
                        "503",
                        "service_unavailable",
                        "unavailable",
                        "not found",
                        "not supported",
                        "high demand",
                        "timed out",
                        "timeout",
                        "rate limit",
                    )
                )
            )
            if not should_fallback:
                raise
            logger.info(
                "Gemini interactions.create fallback to generate_content for model=%s (%s)",
                self.model,
                type(exc).__name__,
            )

        # Fallback within official google-genai SDK when a free-tier/open model prefers generate_content
        try:
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
        except Exception as exc:
            if "json" in str(exc).lower() or "mime" in str(exc).lower():
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.1),
                )
            else:
                raise

        text = getattr(response, "text", None)
        if not text:
            raise AIProviderError("Gemini returned an empty response payload.")
        return text

    async def generate_structured_json(self, prompt: str) -> str:
        if not self.api_key:
            raise AIConfigurationError("GEMINI_API_KEY is not configured on the backend.")
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._call_sync, prompt),
                timeout=self.timeout_seconds + 2.0,
            )
        except Exception as exc:
            logger.warning("Gemini API call error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "Gemini") from exc


class AnthropicProvider(BaseAIProvider):
    """Official Anthropic SDK provider."""

    provider_name = "anthropic"

    async def generate_structured_json(self, prompt: str) -> str:
        if not self.api_key:
            raise AIConfigurationError("ANTHROPIC_API_KEY is not configured on the backend.")
        try:
            from anthropic import AsyncAnthropic

            client = AsyncAnthropic(api_key=self.api_key, timeout=self.timeout_seconds)
            response = await client.messages.create(
                model=self.model,
                max_tokens=4096,
                temperature=0.1,
                system="You are a strict JSON sentiment classification engine. Output only valid JSON.",
                messages=[{"role": "user", "content": prompt}],
            )
            text_parts = [block.text for block in response.content if getattr(block, "type", None) == "text"]
            text = "\n".join(text_parts).strip()
            if not text:
                raise AIProviderError("Anthropic returned an empty response payload.")
            return text
        except Exception as exc:
            logger.warning("Anthropic API call error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "Anthropic") from exc


class OpenAIProvider(BaseAIProvider):
    """Official OpenAI SDK provider."""

    provider_name = "openai"

    async def generate_structured_json(self, prompt: str) -> str:
        if not self.api_key:
            raise AIConfigurationError("OPENAI_API_KEY is not configured on the backend.")
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=self.api_key, timeout=self.timeout_seconds)
            response = await client.chat.completions.create(
                model=self.model,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": "You are a strict JSON sentiment classification engine. Output only valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
            )
            content: Any = response.choices[0].message.content if response.choices else ""
            if not content:
                raise AIProviderError("OpenAI returned an empty response payload.")
            return str(content)
        except Exception as exc:
            logger.warning("OpenAI API call error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "OpenAI") from exc


def create_ai_provider(settings: Settings) -> BaseAIProvider:
    """Instantiate the configured AI provider without exposing credentials."""
    if not settings.is_ai_configured:
        raise AIConfigurationError(
            f"AI provider '{settings.ai_provider}' is not configured. "
            f"Set the corresponding API key environment variable on the backend."
        )

    api_key = settings.get_provider_api_key()
    model = settings.resolved_model
    timeout = settings.ai_timeout_seconds

    if settings.ai_provider == "gemini":
        return GeminiProvider(model=model, api_key=api_key, timeout_seconds=timeout)
    if settings.ai_provider == "anthropic":
        return AnthropicProvider(model=model, api_key=api_key, timeout_seconds=timeout)
    if settings.ai_provider == "openai":
        return OpenAIProvider(model=model, api_key=api_key, timeout_seconds=timeout)

    raise AIConfigurationError(f"Unsupported AI provider: {settings.ai_provider}")


def _list_gemini_models_sync(api_key: str) -> list[ModelOption]:
    from google import genai

    client = genai.Client(api_key=api_key)
    options: list[ModelOption] = []
    seen: set[str] = set()
    for m in client.models.list():
        raw_name = str(getattr(m, "name", "") or "").strip()
        model_id = raw_name.removeprefix("models/").strip()
        if not model_id or model_id in seen:
            continue

        actions = list(
            getattr(m, "supported_actions", None)
            or getattr(m, "supported_generation_methods", None)
            or []
        )
        if actions and not any(a in actions for a in ("generateContent", "createInteraction")):
            continue

        seen.add(model_id)
        display_name = str(getattr(m, "display_name", None) or model_id).strip()
        description = getattr(m, "description", None)
        options.append(
            ModelOption(
                id=model_id,
                display_name=display_name,
                description=str(description).strip()[:180] if description else None,
            )
        )

    def _model_rank(opt: ModelOption) -> tuple[int, str]:
        mid = opt.id.lower()
        if any(tag in mid for tag in ("image", "nano-banana", "omni", "antigravity", "deep-research", "tts", "lyria")):
            return (4, mid)
        if mid.startswith(("gemini-2.5", "gemini-2.0", "gemini-1.")):
            return (3, mid)
        if mid.startswith(("gemini-4", "gemini-3.8", "gemini-3.7", "gemini-3.6", "gemini-3.5", "gemini-3.1")):
            return (0, mid)
        if mid.startswith("gemma-4"):
            return (1, mid)
        return (2, mid)

    options.sort(key=_model_rank)
    return options


async def list_available_models(
    *,
    provider: str,
    api_key: str,
    timeout_seconds: float = 15.0,
) -> list[ModelOption]:
    """Fetch live available models from the selected AI provider using the supplied API key."""
    if not api_key or not api_key.strip():
        raise AIConfigurationError(f"Enter or save a {provider.upper()} API key first to fetch its models.")

    cleaned_key = api_key.strip()
    norm = provider.strip().lower()

    if norm == "gemini":
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_list_gemini_models_sync, cleaned_key),
                timeout=timeout_seconds,
            )
        except Exception as exc:
            logger.warning("Gemini models.list error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "Gemini") from exc

    if norm == "anthropic":
        try:
            from anthropic import AsyncAnthropic

            client = AsyncAnthropic(api_key=cleaned_key, timeout=timeout_seconds)
            page = await client.models.list(limit=100)
            items = getattr(page, "data", None) or []
            return [
                ModelOption(
                    id=m.id,
                    display_name=str(getattr(m, "display_name", None) or m.id),
                )
                for m in items
                if getattr(m, "id", None)
            ]
        except Exception as exc:
            logger.warning("Anthropic models.list error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "Anthropic") from exc

    if norm == "openai":
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=cleaned_key, timeout=timeout_seconds)
            page = await client.models.list()
            items = getattr(page, "data", None) or []
            models = [
                ModelOption(id=m.id, display_name=m.id)
                for m in items
                if getattr(m, "id", None)
            ]
            models.sort(key=lambda m: (0 if m.id.startswith(("gpt-", "o1", "o3", "o4")) else 1, m.id))
            return models
        except Exception as exc:
            logger.warning("OpenAI models.list error (%s)", type(exc).__name__)
            raise _classify_provider_exception(exc, "OpenAI") from exc

    raise AIConfigurationError(f"Unsupported AI provider: {provider}")
