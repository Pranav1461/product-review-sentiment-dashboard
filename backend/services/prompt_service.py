"""Versioned prompt template loading and formatting service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence


class PromptTemplateError(RuntimeError):
    """Raised when the prompt template cannot be loaded or is malformed."""


class PromptService:
    """Loads and renders versioned sentiment classification prompt templates."""

    def __init__(self, prompt_path: Path, prompt_version: str = "1.0.0") -> None:
        self.prompt_path = Path(prompt_path)
        self.prompt_version = prompt_version
        self._cached_template: str | None = None

    def load_template(self, *, force_reload: bool = False) -> str:
        """Load the prompt template from disk and validate required placeholder."""
        if self._cached_template is not None and not force_reload:
            return self._cached_template

        if not self.prompt_path.exists():
            raise PromptTemplateError(f"Prompt template not found at {self.prompt_path}")

        content = self.prompt_path.read_text(encoding="utf-8").strip()
        if "{reviews_payload}" not in content:
            raise PromptTemplateError(
                f"Prompt template {self.prompt_path} must contain '{{reviews_payload}}' placeholder."
            )
        self._cached_template = content
        return content

    def build_classification_prompt(self, reviews: Sequence[dict[str, str | None]]) -> str:
        """Render the sentiment classification prompt for one or more reviews."""
        template = self.load_template()
        payload_items = [
            {
                "review_id": item["review_id"],
                "product_name": item["product_name"],
                "product_category": item.get("product_category") or "Unspecified",
                "review_text": item["review_text"],
            }
            for item in reviews
        ]
        serialized = json.dumps(payload_items, ensure_ascii=False, indent=2)
        return template.replace("{reviews_payload}", serialized)

    def build_repair_prompt(
        self,
        reviews: Sequence[dict[str, str | None]],
        validation_error: str,
        previous_output: str,
    ) -> str:
        """Build a strict structured retry prompt when the initial AI output failed validation."""
        base_prompt = self.build_classification_prompt(reviews)
        truncated_prev = previous_output[:1200] if previous_output else "<empty>"
        return (
            f"{base_prompt}\n\n"
            "## CORRECTION REQUIRED\n"
            f"Your previous response failed strict JSON validation with error: {validation_error}\n"
            f"Previous invalid output snippet:\n{truncated_prev}\n\n"
            "Regenerate the complete response now. Output ONLY valid JSON matching the exact schema, "
            "with every requested review_id included exactly once and no markdown fences."
        )
