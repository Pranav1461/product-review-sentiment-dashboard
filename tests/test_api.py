"""End-to-end FastAPI endpoint tests: system, single, batch, CSV upload, analytics, and error handling."""

from __future__ import annotations

import json
import re

from backend.config import Settings
from backend.services.ai_service import AIAuthenticationError, AIRateLimitError, AITimeoutError
from tests.conftest import FakeAIProvider, make_test_client


def _ids_from_prompt(prompt: str) -> list[str]:
    return re.findall(r'"review_id":\s*"(rev_[^"]+)"', prompt)


def _smart_mock_handler(prompt: str) -> str:
    ids = _ids_from_prompt(prompt)
    results = []
    for rid in ids:
        results.append(
            {
                "review_id": rid,
                "sentiment": "Positive",
                "confidence": 0.91,
                "explanation": "Mocked structured classification.",
                "key_phrases": ["works well"],
                "aspects": [{"aspect": "Product Quality", "sentiment": "Positive"}],
            }
        )
    return json.dumps({"results": results})


def test_system_and_safe_config_never_expose_secrets(test_settings: Settings):
    client = make_test_client(test_settings, FakeAIProvider(_smart_mock_handler))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["ai_configured"] is True
    assert client.head("/api/health").status_code == 200
    assert client.head("/").status_code == 200

    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    body_text = cfg.text
    assert "test-key-valid" not in body_text
    assert "gemini_api_key" not in body_text.lower()


def test_update_and_clear_credentials_keeps_key_hidden(test_settings: Settings):
    client = make_test_client(test_settings, FakeAIProvider(_smart_mock_handler))
    secret_value = "sk-ant-real-secret-998877"

    save_resp = client.post(
        "/api/config/credentials",
        json={
            "ai_provider": "anthropic",
            "ai_model": "claude-3-5-haiku-latest",
            "api_key": secret_value,
        },
    )
    assert save_resp.status_code == 200
    assert secret_value not in save_resp.text
    assert save_resp.json()["config"]["ai_provider"] == "anthropic"
    assert save_resp.json()["config"]["ai_configured"] is True

    # Subsequent config/health fetches also never expose the saved secret
    assert secret_value not in client.get("/api/config").text
    assert secret_value not in client.get("/api/health").text

    # Placeholder keys are rejected
    bad_resp = client.post(
        "/api/config/credentials",
        json={"ai_provider": "openai", "api_key": "your_openai_key"},
    )
    assert bad_resp.status_code == 422

    # Clearing removes the key cleanly
    clear_resp = client.delete("/api/config/credentials", params={"provider": "anthropic"})
    assert clear_resp.status_code == 200
    assert clear_resp.json()["config"]["ai_configured"] is False


def test_fetch_models_endpoint(monkeypatch, test_settings: Settings):
    from backend.routes import system as system_route
    from backend.schemas.sentiment_schema import ModelOption

    async def fake_list_models(*, provider: str, api_key: str, timeout_seconds: float = 15.0):
        assert provider == "gemini"
        assert api_key == "test-key-valid"
        return [
            ModelOption(id="gemini-4-hydrogen", display_name="Gemini 4 Hydrogen"),
            ModelOption(id="gemini-3.5-flash-lite", display_name="Gemini 3.5 Flash-Lite"),
        ]

    monkeypatch.setattr(system_route, "list_available_models", fake_list_models)
    client = make_test_client(test_settings, FakeAIProvider(_smart_mock_handler))

    resp = client.post("/api/config/models", json={"ai_provider": "gemini"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "gemini"
    assert [m["id"] for m in data["models"]] == ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
    assert "test-key-valid" not in resp.text


def test_multi_user_byok_session_isolation(tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import create_app

    byok_settings = Settings(
        app_env="production",
        allow_server_key_fallback=False,
        serve_frontend="false",
        gemini_api_key="host-key-must-not-be-used",
        database_path=str(tmp_path / "byok.db"),
        prompt_file=str(test_settings_prompt := (Settings().resolved_prompt_path)),
        rate_limit_requests_per_minute=0,
    )
    assert test_settings_prompt.exists()
    app = create_app(custom_settings=byok_settings, provider_factory=lambda _s: FakeAIProvider(_smart_mock_handler))

    client_a = TestClient(app)
    client_b = TestClient(app)

    # Host key is never used in BYOK mode
    assert client_a.get("/api/config").json()["ai_configured"] is False
    assert client_a.get("/api/config").json()["byok_only"] is True
    assert client_b.get("/api/config").json()["ai_configured"] is False

    # User A saves their own key
    save_a = client_a.post(
        "/api/config/credentials",
        json={"ai_provider": "gemini", "ai_model": "gemini-3.1-flash-lite", "api_key": "user-a-key-123"},
    )
    assert save_a.status_code == 200
    sid_a = save_a.json()["session_id"]
    assert "user-a-key-123" not in save_a.text

    # User A sees configured=True, User B still sees configured=False
    assert client_a.get("/api/config", headers={"X-Session-Id": sid_a}).json()["ai_configured"] is True
    assert client_b.get("/api/config").json()["ai_configured"] is False

    # User B cannot analyze using User A's or host's key
    blocked_b = client_b.post("/api/analyze/single", json={"product_name": "Lamp", "review_text": "Nice"})
    assert blocked_b.status_code == 503


def test_single_batch_reviews_and_analytics_flow(test_settings: Settings):
    client = make_test_client(test_settings, FakeAIProvider(_smart_mock_handler))

    # Empty / whitespace review rejected
    bad = client.post(
        "/api/analyze/single",
        json={"product_name": "Lamp", "review_text": "   "},
    )
    assert bad.status_code == 422

    # Single review
    single = client.post(
        "/api/analyze/single",
        json={"product_name": "Lamp", "product_category": "Home", "review_text": "Bright and sleek."},
    )
    assert single.status_code == 200
    single_data = single.json()
    assert single_data["sentiment"] == "Positive"
    review_id = single_data["review_id"]

    # Batch submission
    batch = client.post(
        "/api/analyze/batch",
        json={
            "reviews": [
                {"product_name": "Lamp", "review_text": "Easy to assemble."},
                {"product_name": "Desk", "review_text": "Sturdy oak top."},
            ]
        },
    )
    assert batch.status_code == 200
    assert batch.json()["success_count"] == 2

    # Review retrieval, search, filter, delete
    listed = client.get("/api/reviews", params={"sentiment": "Positive", "search": "oak"})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    detail = client.get(f"/api/reviews/{review_id}")
    assert detail.status_code == 200
    assert detail.json()["product_name"] == "Lamp"

    # Analytics endpoints
    summary = client.get("/api/analytics/summary").json()
    assert summary["completed_reviews"] == 3
    assert summary["positive_percentage"] == 100.0
    assert len(client.get("/api/analytics/trends").json()) >= 1
    assert len(client.get("/api/analytics/products").json()) == 2
    assert len(client.get("/api/analytics/aspects").json()) >= 1

    deleted = client.delete(f"/api/reviews/{review_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/reviews/{review_id}").status_code == 404


def test_csv_preview_upload_and_validation_errors(test_settings: Settings):
    client = make_test_client(test_settings, FakeAIProvider(_smart_mock_handler))

    # Unsupported extension
    bad_ext = client.post(
        "/api/analyze/csv/preview",
        files={"file": ("notes.txt", b"review_text\nGreat", "text/plain")},
    )
    assert bad_ext.status_code == 422

    # Empty CSV
    empty_csv = client.post(
        "/api/analyze/csv/preview",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_csv.status_code == 422

    # Missing review column
    missing_col = client.post(
        "/api/analyze/csv/preview",
        files={"file": ("bad.csv", b"product_name,rating\nMug,5\n", "text/csv")},
    )
    assert missing_col.status_code == 422

    # Valid CSV with an empty row that should be skipped cleanly
    csv_bytes = (
        b"product_name,product_category,review_text\n"
        b"Mug,Kitchen,Keeps coffee hot for hours.\n"
        b"Mug,Kitchen,\n"
        b"Kettle,Kitchen,Boils water fast and quietly.\n"
    )
    preview = client.post(
        "/api/analyze/csv/preview",
        files={"file": ("reviews.csv", csv_bytes, "text/csv")},
    )
    assert preview.status_code == 200
    assert preview.json()["valid_review_count"] == 2
    assert preview.json()["empty_or_invalid_rows"] == 1

    uploaded = client.post(
        "/api/analyze/csv",
        files={"file": ("reviews.csv", csv_bytes, "text/csv")},
    )
    assert uploaded.status_code == 200
    assert uploaded.json()["success_count"] == 2
    assert uploaded.json()["source_type"] == "csv"


def test_provider_error_http_mappings(test_settings: Settings):
    auth_client = make_test_client(test_settings, FakeAIProvider(lambda _p: AIAuthenticationError("Bad key")))
    r1 = auth_client.post("/api/analyze/single", json={"product_name": "A", "review_text": "Good"})
    assert r1.status_code == 401

    rate_client = make_test_client(test_settings, FakeAIProvider(lambda _p: AIRateLimitError("429")))
    r2 = rate_client.post("/api/analyze/single", json={"product_name": "A", "review_text": "Good"})
    assert r2.status_code == 429

    timeout_client = make_test_client(test_settings, FakeAIProvider(lambda _p: AITimeoutError("Timeout")))
    r3 = timeout_client.post("/api/analyze/single", json={"product_name": "A", "review_text": "Good"})
    assert r3.status_code == 504
