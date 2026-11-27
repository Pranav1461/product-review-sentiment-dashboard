"""Structured JSON parsing, controlled repair, and Pydantic validation for AI outputs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Iterable

from pydantic import ValidationError

from backend.schemas.sentiment_schema import AIReviewClassification

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", re.DOTALL | re.IGNORECASE)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


class StructuredOutputError(ValueError):
    """Raised when the AI response cannot be parsed into the expected top-level structure."""


@dataclass
class ValidationOutcome:
    """Result of validating an AI batch response against expected review IDs."""

    valid_results: dict[str, AIReviewClassification] = field(default_factory=dict)
    failed_reasons: dict[str, str] = field(default_factory=dict)
    repaired: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def has_failures(self) -> bool:
        return bool(self.failed_reasons)

    @property
    def is_completely_valid(self) -> bool:
        return bool(self.valid_results) and not self.failed_reasons


def _strip_fences_and_extract_json(raw_text: str) -> tuple[str, bool]:
    """Attempt controlled extraction of a JSON object if surrounded by fences or prose."""
    if not raw_text or not raw_text.strip():
        raise StructuredOutputError("AI model returned an empty response.")

    cleaned = raw_text.strip().lstrip("\ufeff")
    repaired = False

    fence_match = _CODE_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
        repaired = True

    if not cleaned.startswith("{"):
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            cleaned = cleaned[first_brace : last_brace + 1]
            repaired = True

    return cleaned, repaired


def _parse_json_with_controlled_repair(raw_text: str) -> tuple[dict, bool]:
    """Parse JSON safely, applying minimal syntax repair (trailing commas / fence removal) if needed."""
    candidate, repaired = _strip_fences_and_extract_json(raw_text)

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as first_err:
        fixed_trailing = _TRAILING_COMMA_RE.sub(r"\1", candidate)
        if fixed_trailing != candidate:
            try:
                parsed = json.loads(fixed_trailing)
                repaired = True
            except json.JSONDecodeError as second_err:
                raise StructuredOutputError(f"Malformed JSON from AI model: {second_err.msg}") from second_err
        else:
            raise StructuredOutputError(f"Malformed JSON from AI model: {first_err.msg}") from first_err

    if not isinstance(parsed, dict):
        raise StructuredOutputError("Expected top-level JSON object with a 'results' array.")

    return parsed, repaired


def validate_ai_response(raw_text: str, expected_review_ids: Iterable[str]) -> ValidationOutcome:
    """Validate raw AI model text against schema, allowed labels, confidence bounds, and review IDs.

    Preserves individually valid classifications even if some items in a batch are missing,
    duplicated, or malformed.
    """
    expected_list = list(expected_review_ids)
    expected_set = set(expected_list)
    outcome = ValidationOutcome()

    parsed, repaired = _parse_json_with_controlled_repair(raw_text)
    outcome.repaired = repaired

    raw_results = parsed.get("results")
    if not isinstance(raw_results, list):
        raise StructuredOutputError("AI JSON response must contain a 'results' list.")

    seen_counts: dict[str, int] = {}
    candidate_items: list[tuple[str, dict]] = []

    for idx, entry in enumerate(raw_results):
        if not isinstance(entry, dict):
            outcome.warnings.append(f"Result entry at index {idx} is not a JSON object.")
            continue
        rid = entry.get("review_id")
        if not isinstance(rid, str) or not rid.strip():
            outcome.warnings.append(f"Result entry at index {idx} is missing a valid 'review_id'.")
            continue
        rid = rid.strip()
        seen_counts[rid] = seen_counts.get(rid, 0) + 1
        candidate_items.append((rid, entry))

    duplicate_ids = {rid for rid, count in seen_counts.items() if count > 1}
    for rid in duplicate_ids:
        if rid in expected_set:
            outcome.failed_reasons[rid] = (
                f"Duplicate classification returned ({seen_counts[rid]} entries) for review_id '{rid}'."
            )

    for rid, entry in candidate_items:
        if rid not in expected_set:
            outcome.warnings.append(f"Ignored unexpected review_id '{rid}' returned by model.")
            continue
        if rid in duplicate_ids:
            continue

        try:
            validated = AIReviewClassification.model_validate(entry)
            outcome.valid_results[rid] = validated
        except ValidationError as exc:
            first_msg = exc.errors()[0].get("msg", "Schema validation error") if exc.errors() else str(exc)
            outcome.failed_reasons[rid] = f"Invalid classification payload for '{rid}': {first_msg}"

    for rid in expected_list:
        if rid not in outcome.valid_results and rid not in outcome.failed_reasons:
            outcome.failed_reasons[rid] = f"Missing classification result from AI model for review_id '{rid}'."

    return outcome
