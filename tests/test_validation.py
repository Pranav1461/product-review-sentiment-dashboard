"""Tests for prompt rendering, JSON repair, and strict Pydantic structured validation."""

from __future__ import annotations

import json

import pytest

from backend.services.prompt_service import PromptService, PromptTemplateError
from backend.services.validation_service import StructuredOutputError, validate_ai_response


def test_prompt_template_contains_rules_and_payload(prompt_service: PromptService):
    rendered = prompt_service.build_classification_prompt(
        [
            {
                "review_id": "rev_1",
                "product_name": "Test Headphones",
                "product_category": "Audio",
                "review_text": "Great sound!",
            }
        ]
    )
    assert "Positive" in rendered
    assert "Negative" in rendered
    assert "Neutral" in rendered
    assert "rev_1" in rendered
    assert "Great sound!" in rendered


def test_missing_prompt_template_raises(tmp_path):
    svc = PromptService(prompt_path=tmp_path / "missing.txt")
    with pytest.raises(PromptTemplateError):
        svc.load_template()


def test_validate_valid_json_response():
    payload = {
        "results": [
            {
                "review_id": "rev_001",
                "sentiment": "Positive",
                "confidence": 0.92,
                "explanation": "Customer praises audio clarity and battery life.",
                "key_phrases": ["audio clarity", "long battery"],
                "aspects": [
                    {"aspect": "Sound Quality", "sentiment": "Positive"},
                    {"aspect": "Battery Life", "sentiment": "Positive"},
                ],
            }
        ]
    }
    outcome = validate_ai_response(json.dumps(payload), ["rev_001"])
    assert outcome.is_completely_valid
    assert outcome.valid_results["rev_001"].sentiment == "Positive"
    assert outcome.valid_results["rev_001"].confidence == 0.92
    assert len(outcome.valid_results["rev_001"].aspects) == 2


def test_validate_controlled_repair_markdown_fence_and_trailing_comma():
    raw = """```json
    {
      "results": [
        {
          "review_id": "rev_001",
          "sentiment": "Negative",
          "confidence": 0.85,
          "explanation": "Product broke quickly.",
          "key_phrases": ["broke quickly",],
          "aspects": []
        },
      ]
    }
    ```"""
    outcome = validate_ai_response(raw, ["rev_001"])
    assert outcome.repaired is True
    assert outcome.is_completely_valid
    assert outcome.valid_results["rev_001"].sentiment == "Negative"


def test_invalid_json_raises_structured_error():
    with pytest.raises(StructuredOutputError):
        validate_ai_response("Sorry, here is your analysis: not valid json", ["rev_001"])


def test_unexpected_top_level_structure_raises():
    with pytest.raises(StructuredOutputError):
        validate_ai_response(json.dumps({"data": []}), ["rev_001"])


def test_unsupported_sentiment_label_is_rejected():
    payload = {
        "results": [
            {
                "review_id": "rev_001",
                "sentiment": "Mixed",
                "confidence": 0.6,
                "explanation": "Some good, some bad.",
                "key_phrases": ["good"],
                "aspects": [],
            }
        ]
    }
    outcome = validate_ai_response(json.dumps(payload), ["rev_001"])
    assert "rev_001" not in outcome.valid_results
    assert "rev_001" in outcome.failed_reasons


def test_missing_sentiment_label_is_rejected():
    payload = {
        "results": [
            {
                "review_id": "rev_001",
                "confidence": 0.6,
                "explanation": "Missing label.",
                "key_phrases": [],
            }
        ]
    }
    outcome = validate_ai_response(json.dumps(payload), ["rev_001"])
    assert "rev_001" in outcome.failed_reasons


def test_invalid_confidence_range_is_rejected():
    payload = {
        "results": [
            {
                "review_id": "rev_001",
                "sentiment": "Positive",
                "confidence": 1.45,
                "explanation": "Confidence out of bounds.",
                "key_phrases": ["great"],
            }
        ]
    }
    outcome = validate_ai_response(json.dumps(payload), ["rev_001"])
    assert "rev_001" in outcome.failed_reasons


def test_missing_and_duplicate_review_ids_detected():
    payload = {
        "results": [
            {
                "review_id": "rev_001",
                "sentiment": "Positive",
                "confidence": 0.9,
                "explanation": "First duplicate.",
                "key_phrases": ["good"],
            },
            {
                "review_id": "rev_001",
                "sentiment": "Negative",
                "confidence": 0.8,
                "explanation": "Second duplicate.",
                "key_phrases": ["bad"],
            },
            {
                "review_id": "rev_003",
                "sentiment": "Neutral",
                "confidence": 0.7,
                "explanation": "Factual delivery note.",
                "key_phrases": ["arrived Tuesday"],
            },
        ]
    }
    outcome = validate_ai_response(json.dumps(payload), ["rev_001", "rev_002", "rev_003"])
    assert "rev_001" in outcome.failed_reasons
    assert "Duplicate" in outcome.failed_reasons["rev_001"]
    assert "rev_002" in outcome.failed_reasons
    assert "Missing" in outcome.failed_reasons["rev_002"]
    assert "rev_003" in outcome.valid_results
