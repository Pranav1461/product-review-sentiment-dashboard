"""Tests for sentiment orchestration: single, batch, retries, partial failures, and diverse review types."""

from __future__ import annotations

import json
import re

import pytest

from backend.schemas.sentiment_schema import BatchReviewItem, SingleReviewRequest
from backend.services.ai_service import AIRateLimitError, AITimeoutError
from backend.services.sentiment_service import SentimentService
from tests.conftest import FakeAIProvider


def _extract_review_ids_from_prompt(prompt: str) -> list[str]:
    return re.findall(r'"review_id":\s*"(rev_[^"]+)"', prompt)


@pytest.mark.asyncio
async def test_single_review_categories_and_deduplication(test_settings, db_manager, prompt_service):
    samples = [
        ("Clearly positive", "Absolutely love this keyboard, tactile switches feel amazing!", "Positive"),
        ("Clearly negative", "Broke on day one and smells like burnt plastic.", "Negative"),
        ("Neutral factual", "Box contains one cable and a 12-page manual.", "Neutral"),
        ("Mixed dominant negative", "Good color, terrible battery that dies in 20 minutes.", "Negative"),
        ("Sarcastic", "Oh great, another charger that dies in 48 hours 🙄", "Negative"),
        ("Negation", "Not bad at all, actually quite impressed.", "Positive"),
        ("Short", "Great.", "Positive"),
        ("Informal", "tbh kinda mid, works ok i guess idk", "Neutral"),
    ]

    def handler(prompt: str) -> str:
        rids = _extract_review_ids_from_prompt(prompt)
        for _label, text, expected in samples:
            if text in prompt:
                return json.dumps(
                    {
                        "results": [
                            {
                                "review_id": rids[0],
                                "sentiment": expected,
                                "confidence": 0.9,
                                "explanation": f"Classified as {expected}.",
                                "key_phrases": [text[:20]],
                                "aspects": [],
                            }
                        ]
                    }
                )
        raise AssertionError("Prompt did not match any expected sample")

    provider = FakeAIProvider(handler)
    service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: provider,
    )

    for idx, (_label, text, expected) in enumerate(samples):
        res = await service.analyze_single(
            SingleReviewRequest(product_name=f"Product {idx}", review_text=text)
        )
        assert res.status == "completed"
        assert res.sentiment == expected

    # Submitting identical product+review again hits deduplication without extra AI call
    calls_before = len(provider.calls)
    dup = await service.analyze_single(
        SingleReviewRequest(product_name="Product 0", review_text=samples[0][1])
    )
    assert dup.deduplicated is True
    assert len(provider.calls) == calls_before


@pytest.mark.asyncio
async def test_invalid_json_triggers_retry_and_marks_failed_if_still_invalid(test_settings, db_manager, prompt_service):
    provider = FakeAIProvider(lambda _p: "not valid json at all")
    service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: provider,
    )

    res = await service.analyze_single(
        SingleReviewRequest(product_name="Router", review_text="Fast Wi-Fi speeds.")
    )
    # Initial call + 1 structured retry = 2 calls
    assert len(provider.calls) == 2
    assert res.status == "failed"
    assert res.sentiment is None
    assert "invalid JSON" in (res.error_details or "")


@pytest.mark.asyncio
async def test_batch_preserves_valid_results_on_partial_failure(test_settings, db_manager, prompt_service):
    def handler(prompt: str) -> str:
        rids = _extract_review_ids_from_prompt(prompt)
        # First call returns 2 valid + 1 invalid label; retry returns invalid JSON for the failed ID
        if "CORRECTION REQUIRED" in prompt:
            return "still broken json"
        results = []
        for idx, rid in enumerate(rids):
            results.append(
                {
                    "review_id": rid,
                    "sentiment": "InvalidLabel" if idx == 1 else "Positive",
                    "confidence": 0.85,
                    "explanation": "Evaluated review.",
                    "key_phrases": ["sample"],
                    "aspects": [],
                }
            )
        return json.dumps({"results": results})

    provider = FakeAIProvider(handler)
    service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: provider,
    )

    batch = await service.analyze_batch(
        [
            BatchReviewItem(product_name="Mouse", review_text="Smooth tracking."),
            BatchReviewItem(product_name="Mouse", review_text="Scroll wheel squeaks."),
            BatchReviewItem(product_name="Mouse", review_text="Lightweight and sturdy."),
        ]
    )
    assert batch.total_submitted == 3
    assert batch.success_count == 2
    assert batch.failed_count == 1
    assert batch.status == "partial"
    assert batch.results[0].status == "completed"
    assert batch.results[1].status == "failed"
    assert batch.results[2].status == "completed"


@pytest.mark.asyncio
async def test_retry_recovers_failed_review(test_settings, db_manager, prompt_service):
    attempt = {"count": 0}

    def handler(prompt: str) -> str:
        attempt["count"] += 1
        rids = _extract_review_ids_from_prompt(prompt)
        if attempt["count"] <= 2:
            return "broken"
        return json.dumps(
            {
                "results": [
                    {
                        "review_id": rids[0],
                        "sentiment": "Positive",
                        "confidence": 0.91,
                        "explanation": "Recovered on retry.",
                        "key_phrases": ["solid build"],
                        "aspects": [],
                    }
                ]
            }
        )

    provider = FakeAIProvider(handler)
    service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: provider,
    )

    failed = await service.analyze_single(
        SingleReviewRequest(product_name="Stand", review_text="Solid build quality.")
    )
    assert failed.status == "failed"

    recovered = await service.retry_review(failed.review_id)
    assert recovered is not None
    assert recovered.status == "completed"
    assert recovered.sentiment == "Positive"


@pytest.mark.asyncio
async def test_rate_limit_backoff_and_timeout_propagation(test_settings, db_manager, prompt_service):
    calls = {"n": 0}

    def rate_limit_then_ok(prompt: str) -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise AIRateLimitError("Rate limit hit")
        rids = _extract_review_ids_from_prompt(prompt)
        return json.dumps(
            {
                "results": [
                    {
                        "review_id": rids[0],
                        "sentiment": "Neutral",
                        "confidence": 0.7,
                        "explanation": "Neutral observation.",
                        "key_phrases": ["standard"],
                        "aspects": [],
                    }
                ]
            }
        )

    provider = FakeAIProvider(rate_limit_then_ok)
    service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: provider,
    )
    res = await service.analyze_single(
        SingleReviewRequest(product_name="Cable", review_text="Standard 2m cable.")
    )
    assert res.status == "completed"
    assert calls["n"] == 2

    timeout_provider = FakeAIProvider(lambda _p: AITimeoutError("Timed out"))
    timeout_service = SentimentService(
        db=db_manager,
        prompt_service=prompt_service,
        settings=test_settings,
        provider_factory=lambda _s: timeout_provider,
    )
    with pytest.raises(AITimeoutError):
        await timeout_service.analyze_single(
            SingleReviewRequest(product_name="Cable 2", review_text="Another cable.")
        )
