"""Shared test fixtures for isolated SQLite databases and deterministic fake AI providers."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import Settings
from backend.database.db import DatabaseManager
from backend.main import create_app
from backend.services.ai_service import BaseAIProvider
from backend.services.prompt_service import PromptService


class FakeAIProvider(BaseAIProvider):
    """Configurable test double for BaseAIProvider."""

    provider_name = "gemini"

    def __init__(self, handler: Callable[[str], str], model: str = "gemini-4-hydrogen") -> None:
        super().__init__(model=model, api_key="test-key-not-real", timeout_seconds=5.0)
        self.handler = handler
        self.calls: list[str] = []

    async def generate_structured_json(self, prompt: str) -> str:
        self.calls.append(prompt)
        result = self.handler(prompt)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        ai_provider="gemini",
        ai_model="gemini-4-hydrogen",
        gemini_api_key="test-key-valid",
        google_api_key="",
        anthropic_api_key="",
        openai_api_key="",
        database_path=str(tmp_path / "test_sentiment.db"),
        prompt_file=str(ROOT_DIR / "prompts" / "sentiment_prompt.txt"),
        prompt_version="1.0.0",
        batch_chunk_size=3,
        max_batch_reviews=50,
        max_review_length=2000,
        max_csv_size_mb=2,
        ai_max_retries=1,
        rate_limit_requests_per_minute=0,
    )


@pytest.fixture()
def db_manager(test_settings: Settings) -> DatabaseManager:
    db = DatabaseManager(test_settings.resolved_database_path)
    db.initialize()
    return db


@pytest.fixture()
def prompt_service(test_settings: Settings) -> PromptService:
    return PromptService(
        prompt_path=test_settings.resolved_prompt_path,
        prompt_version=test_settings.prompt_version,
    )


def make_test_client(test_settings: Settings, provider: BaseAIProvider) -> TestClient:
    app = create_app(custom_settings=test_settings, provider_factory=lambda _s: provider)
    return TestClient(app)
