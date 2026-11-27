"""Core sentiment analysis orchestration: single, chunked batch, retries, and persistence."""

from __future__ import annotations

import asyncio
import logging
from typing import Callable, Optional
from uuid import uuid4

from backend.config import Settings
from backend.database.db import DatabaseManager, compute_content_hash
from backend.schemas.sentiment_schema import (
    AIReviewClassification,
    BatchReviewItem,
    BatchSummaryResponse,
    ReviewRecord,
    SingleReviewRequest,
)
from backend.services.ai_service import (
    AIConfigurationError,
    AIProviderError,
    AIRateLimitError,
    BaseAIProvider,
    create_ai_provider,
)
from backend.services.prompt_service import PromptService
from backend.services.validation_service import (
    StructuredOutputError,
    ValidationOutcome,
    validate_ai_response,
)

logger = logging.getLogger(__name__)


class SentimentService:
    """Coordinates prompt rendering, AI provider calls, structured validation, and SQLite persistence."""

    def __init__(
        self,
        *,
        db: DatabaseManager,
        prompt_service: PromptService,
        settings: Settings,
        provider_factory: Callable[[Settings], BaseAIProvider] = create_ai_provider,
    ) -> None:
        self.db = db
        self.prompt_service = prompt_service
        self.settings = settings
        self.provider_factory = provider_factory

    def _get_provider(self, runtime_settings: Optional[Settings] = None) -> BaseAIProvider:
        cfg = runtime_settings or self.settings
        if not cfg.is_ai_configured:
            raise AIConfigurationError(
                f"AI provider '{cfg.ai_provider}' needs an API key. Add your own key in Settings to continue."
            )
        return self.provider_factory(cfg)

    async def _invoke_provider_with_backoff(
        self,
        provider: BaseAIProvider,
        prompt: str,
        runtime_settings: Optional[Settings] = None,
    ) -> str:
        """Call AI provider with bounded exponential backoff on rate limits or transient outages."""
        cfg = runtime_settings or self.settings
        attempts = max(1, cfg.ai_max_retries + 1)
        last_error: Optional[AIProviderError] = None

        for attempt in range(attempts):
            try:
                return await provider.generate_structured_json(prompt)
            except AIProviderError as exc:
                last_error = exc
                if not exc.retryable or attempt >= attempts - 1:
                    raise
                delay = min(1.5 * (2**attempt), 8.0)
                logger.info("Retrying %s call after transient error (%s) in %.1fs", provider.provider_name, type(exc).__name__, delay)
                await asyncio.sleep(delay)

        assert last_error is not None
        raise last_error

    async def _classify_chunk_with_retry(
        self,
        provider: BaseAIProvider,
        chunk_items: list[dict[str, Optional[str]]],
        runtime_settings: Optional[Settings] = None,
    ) -> tuple[dict[str, AIReviewClassification], dict[str, str]]:
        """Classify a chunk of reviews with one structured JSON repair/retry if validation fails."""
        chunk_ids = [item["review_id"] for item in chunk_items if item["review_id"]]
        prompt = self.prompt_service.build_classification_prompt(chunk_items)

        raw_text = await self._invoke_provider_with_backoff(provider, prompt, runtime_settings)

        valid_map: dict[str, AIReviewClassification] = {}
        failed_map: dict[str, str] = {}
        retry_items: list[dict[str, Optional[str]]] = []
        retry_error_reason = ""

        try:
            outcome: ValidationOutcome = validate_ai_response(raw_text, chunk_ids)
            valid_map.update(outcome.valid_results)
            if outcome.has_failures:
                retry_ids = set(outcome.failed_reasons.keys())
                retry_items = [item for item in chunk_items if item["review_id"] in retry_ids]
                retry_error_reason = "; ".join(outcome.failed_reasons.values())[:400]
        except StructuredOutputError as exc:
            retry_items = list(chunk_items)
            retry_error_reason = str(exc)

        if retry_items:
            retry_ids_list = [item["review_id"] for item in retry_items if item["review_id"]]
            repair_prompt = self.prompt_service.build_repair_prompt(
                retry_items,
                validation_error=retry_error_reason,
                previous_output=raw_text,
            )
            try:
                retry_raw = await self._invoke_provider_with_backoff(provider, repair_prompt, runtime_settings)
                retry_outcome = validate_ai_response(retry_raw, retry_ids_list)
                valid_map.update(retry_outcome.valid_results)
                failed_map.update(retry_outcome.failed_reasons)
            except StructuredOutputError as exc:
                for rid in retry_ids_list:
                    failed_map[rid] = f"AI returned invalid JSON after retry: {exc}"
            except AIProviderError as exc:
                for rid in retry_ids_list:
                    failed_map[rid] = str(exc)

        return valid_map, failed_map

    async def analyze_single(
        self,
        request: SingleReviewRequest,
        runtime_settings: Optional[Settings] = None,
    ) -> ReviewRecord:
        """Analyze one product review and persist the result."""
        if not request.force_reanalyze:
            content_hash = compute_content_hash(request.product_name, request.review_text)
            existing = self.db.find_completed_by_hash(content_hash)
            if existing:
                return existing

        provider = self._get_provider(runtime_settings)
        review_id = f"rev_{uuid4().hex[:12]}"
        item_payload = [
            {
                "review_id": review_id,
                "product_name": request.product_name,
                "product_category": request.product_category,
                "review_text": request.review_text,
            }
        ]

        try:
            valid_map, failed_map = await self._classify_chunk_with_retry(provider, item_payload, runtime_settings)
        except AIConfigurationError:
            raise
        except AIProviderError as exc:
            self.db.upsert_review_result(
                review_id=review_id,
                product_name=request.product_name,
                product_category=request.product_category,
                review_text=request.review_text,
                sentiment=None,
                confidence=None,
                explanation=None,
                key_phrases=[],
                aspects=[],
                status="failed",
                error_details=str(exc),
                ai_provider=provider.provider_name,
                ai_model=provider.model,
                prompt_version=self.prompt_service.prompt_version,
                source_type="single",
            )
            raise

        if review_id in valid_map:
            res = valid_map[review_id]
            return self.db.upsert_review_result(
                review_id=review_id,
                product_name=request.product_name,
                product_category=request.product_category,
                review_text=request.review_text,
                sentiment=res.sentiment,
                confidence=res.confidence,
                explanation=res.explanation,
                key_phrases=res.key_phrases,
                aspects=res.aspects,
                status="completed",
                error_details=None,
                ai_provider=provider.provider_name,
                ai_model=provider.model,
                prompt_version=self.prompt_service.prompt_version,
                source_type="single",
            )

        err_msg = failed_map.get(review_id, "Model failed to return a valid classification.")
        return self.db.upsert_review_result(
            review_id=review_id,
            product_name=request.product_name,
            product_category=request.product_category,
            review_text=request.review_text,
            sentiment=None,
            confidence=None,
            explanation=None,
            key_phrases=[],
            aspects=[],
            status="failed",
            error_details=err_msg,
            ai_provider=provider.provider_name,
            ai_model=provider.model,
            prompt_version=self.prompt_service.prompt_version,
            source_type="single",
        )

    async def retry_review(
        self,
        review_id: str,
        runtime_settings: Optional[Settings] = None,
    ) -> Optional[ReviewRecord]:
        """Retry sentiment analysis on a stored review (typically a failed one)."""
        existing = self.db.get_review(review_id)
        if not existing:
            return None

        provider = self._get_provider(runtime_settings)
        item_payload = [
            {
                "review_id": review_id,
                "product_name": existing.product_name,
                "product_category": existing.product_category,
                "review_text": existing.review_text,
            }
        ]

        try:
            valid_map, failed_map = await self._classify_chunk_with_retry(provider, item_payload, runtime_settings)
        except AIConfigurationError:
            raise
        except AIProviderError as exc:
            self.db.upsert_review_result(
                review_id=review_id,
                product_name=existing.product_name,
                product_category=existing.product_category,
                review_text=existing.review_text,
                sentiment=None,
                confidence=None,
                explanation=None,
                key_phrases=[],
                aspects=[],
                status="failed",
                error_details=str(exc),
                ai_provider=provider.provider_name,
                ai_model=provider.model,
                prompt_version=self.prompt_service.prompt_version,
                source_type=existing.source_type,
            )
            raise

        if review_id in valid_map:
            res = valid_map[review_id]
            return self.db.upsert_review_result(
                review_id=review_id,
                product_name=existing.product_name,
                product_category=existing.product_category,
                review_text=existing.review_text,
                sentiment=res.sentiment,
                confidence=res.confidence,
                explanation=res.explanation,
                key_phrases=res.key_phrases,
                aspects=res.aspects,
                status="completed",
                error_details=None,
                ai_provider=provider.provider_name,
                ai_model=provider.model,
                prompt_version=self.prompt_service.prompt_version,
                source_type=existing.source_type,
            )

        err_msg = failed_map.get(review_id, "Model failed to return a valid classification.")
        return self.db.upsert_review_result(
            review_id=review_id,
            product_name=existing.product_name,
            product_category=existing.product_category,
            review_text=existing.review_text,
            sentiment=None,
            confidence=None,
            explanation=None,
            key_phrases=[],
            aspects=[],
            status="failed",
            error_details=err_msg,
            ai_provider=provider.provider_name,
            ai_model=provider.model,
            prompt_version=self.prompt_service.prompt_version,
            source_type=existing.source_type,
        )

    async def analyze_batch(
        self,
        items: list[BatchReviewItem],
        *,
        source_type: str = "batch",
        filename: Optional[str] = None,
        force_reanalyze: bool = False,
        runtime_settings: Optional[Settings] = None,
    ) -> BatchSummaryResponse:
        """Process multiple reviews in configurable chunks, preserving partial successes."""
        cfg = runtime_settings or self.settings
        if len(items) > cfg.max_batch_reviews:
            raise ValueError(
                f"Batch size {len(items)} exceeds maximum allowed ({cfg.max_batch_reviews})."
            )

        provider = self._get_provider(cfg)
        batch_id = f"batch_{uuid4().hex[:12]}"
        batch_meta = self.db.create_batch(
            batch_id=batch_id,
            source_type=source_type,
            filename=filename,
            total_submitted=len(items),
            ai_provider=provider.provider_name,
            ai_model=provider.model,
            prompt_version=self.prompt_service.prompt_version,
        )

        # Deduplicate against DB and within batch to avoid redundant API calls
        ordered_results: list[Optional[ReviewRecord]] = [None] * len(items)
        to_process: list[tuple[int, str, BatchReviewItem, str]] = []
        in_batch_hash_map: dict[str, list[int]] = {}
        deduplicated_count = 0

        for idx, item in enumerate(items):
            content_hash = compute_content_hash(item.product_name, item.review_text)
            if not force_reanalyze:
                existing = self.db.find_completed_by_hash(content_hash)
                if existing:
                    ordered_results[idx] = existing
                    deduplicated_count += 1
                    continue

            if content_hash in in_batch_hash_map:
                in_batch_hash_map[content_hash].append(idx)
                deduplicated_count += 1
                continue

            in_batch_hash_map[content_hash] = [idx]
            assigned_id = f"rev_{uuid4().hex[:12]}"
            to_process.append((idx, assigned_id, item, content_hash))

        chunk_size = cfg.batch_chunk_size
        chunks = [to_process[i : i + chunk_size] for i in range(0, len(to_process), chunk_size)]
        semaphore = asyncio.Semaphore(2)

        async def _process_chunk(
            chunk: list[tuple[int, str, BatchReviewItem, str]],
        ) -> list[tuple[int, str, ReviewRecord]]:
            async with semaphore:
                payload = [
                    {
                        "review_id": rid,
                        "product_name": item.product_name,
                        "product_category": item.product_category,
                        "review_text": item.review_text,
                    }
                    for _, rid, item, _ in chunk
                ]
                try:
                    valid_map, failed_map = await self._classify_chunk_with_retry(provider, payload, cfg)
                except AIProviderError as exc:
                    valid_map = {}
                    failed_map = {rid: str(exc) for _, rid, _, _ in chunk}

                chunk_records: list[tuple[int, str, ReviewRecord]] = []
                for idx, rid, item, c_hash in chunk:
                    if rid in valid_map:
                        res = valid_map[rid]
                        record = self.db.upsert_review_result(
                            review_id=rid,
                            product_name=item.product_name,
                            product_category=item.product_category,
                            review_text=item.review_text,
                            sentiment=res.sentiment,
                            confidence=res.confidence,
                            explanation=res.explanation,
                            key_phrases=res.key_phrases,
                            aspects=res.aspects,
                            status="completed",
                            error_details=None,
                            ai_provider=provider.provider_name,
                            ai_model=provider.model,
                            prompt_version=self.prompt_service.prompt_version,
                            batch_id=batch_id,
                            source_type=source_type,
                        )
                    else:
                        err = failed_map.get(rid, "Classification failed.")
                        record = self.db.upsert_review_result(
                            review_id=rid,
                            product_name=item.product_name,
                            product_category=item.product_category,
                            review_text=item.review_text,
                            sentiment=None,
                            confidence=None,
                            explanation=None,
                            key_phrases=[],
                            aspects=[],
                            status="failed",
                            error_details=err,
                            ai_provider=provider.provider_name,
                            ai_model=provider.model,
                            prompt_version=self.prompt_service.prompt_version,
                            batch_id=batch_id,
                            source_type=source_type,
                        )
                    chunk_records.append((idx, c_hash, record))
                return chunk_records

        chunk_outputs = await asyncio.gather(*[_process_chunk(chunk) for chunk in chunks])

        for chunk_records in chunk_outputs:
            for idx, c_hash, record in chunk_records:
                ordered_results[idx] = record
                for dup_idx in in_batch_hash_map.get(c_hash, []):
                    if dup_idx != idx and ordered_results[dup_idx] is None:
                        ordered_results[dup_idx] = record.model_copy(update={"deduplicated": True})

        final_results = [r for r in ordered_results if r is not None]
        success_count = sum(1 for r in final_results if r.status == "completed")
        failed_count = sum(1 for r in final_results if r.status == "failed")

        if failed_count == 0:
            batch_status = "completed"
        elif success_count == 0:
            batch_status = "failed"
        else:
            batch_status = "partial"

        completed_at = self.db.complete_batch(
            batch_id=batch_id,
            success_count=success_count,
            failed_count=failed_count,
            deduplicated_count=deduplicated_count,
            status=batch_status,
            error_summary=f"{failed_count} review(s) failed classification." if failed_count else None,
        )

        return BatchSummaryResponse(
            batch_id=batch_id,
            source_type=source_type,
            total_submitted=len(items),
            processed_count=len(final_results),
            success_count=success_count,
            failed_count=failed_count,
            deduplicated_count=deduplicated_count,
            status=batch_status,
            created_at=batch_meta["created_at"],
            completed_at=completed_at,
            results=final_results,
        )
