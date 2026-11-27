"""Sentiment analysis endpoints: single review, batch reviews, CSV preview/upload, and retries."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status

from backend.routes.system import resolve_request_settings
from backend.schemas.sentiment_schema import (
    BatchReviewRequest,
    BatchSummaryResponse,
    CSVPreviewResponse,
    ReviewRecord,
    SingleReviewRequest,
)
from backend.services.ai_service import (
    AIAuthenticationError,
    AIConfigurationError,
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
)
from backend.services.csv_service import CSVValidationError, build_csv_preview, parse_and_validate_csv

router = APIRouter(prefix="/api", tags=["Sentiment Analysis"])


def _raise_http_for_provider_error(exc: AIProviderError) -> None:
    if isinstance(exc, AIConfigurationError):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    if isinstance(exc, AIAuthenticationError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    if isinstance(exc, AIRateLimitError):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    if isinstance(exc, AITimeoutError):
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/analyze/single", response_model=ReviewRecord)
async def analyze_single_review(payload: SingleReviewRequest, request: Request) -> ReviewRecord:
    """Classify sentiment for a single product review and persist the result."""
    service = request.app.state.sentiment_service
    settings = request.app.state.settings

    if len(payload.review_text) > settings.max_review_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Review text exceeds the maximum length of {settings.max_review_length} characters.",
        )

    try:
        return await service.analyze_single(payload, runtime_settings=resolve_request_settings(request))
    except AIProviderError as exc:
        _raise_http_for_provider_error(exc)


@router.post("/analyze/batch", response_model=BatchSummaryResponse)
async def analyze_batch_reviews(payload: BatchReviewRequest, request: Request) -> BatchSummaryResponse:
    """Classify multiple product reviews in batches with partial-failure resilience."""
    service = request.app.state.sentiment_service
    settings = request.app.state.settings

    if len(payload.reviews) > settings.max_batch_reviews:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Batch contains {len(payload.reviews)} reviews, exceeding limit of {settings.max_batch_reviews}.",
        )

    for idx, item in enumerate(payload.reviews, start=1):
        if len(item.review_text) > settings.max_review_length:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Review #{idx} exceeds maximum length of {settings.max_review_length} characters.",
            )

    try:
        return await service.analyze_batch(
            payload.reviews,
            source_type="batch",
            force_reanalyze=payload.force_reanalyze,
            runtime_settings=resolve_request_settings(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except AIProviderError as exc:
        _raise_http_for_provider_error(exc)


@router.post("/analyze/csv/preview", response_model=CSVPreviewResponse)
async def preview_csv_reviews(
    request: Request,
    file: UploadFile = File(...),
    review_column: Optional[str] = Form(default=None),
    product_column: Optional[str] = Form(default=None),
    category_column: Optional[str] = Form(default=None),
    default_product_name: str = Form(default="Uploaded Product"),
) -> CSVPreviewResponse:
    """Validate an uploaded CSV file and return column detection + row preview before processing."""
    settings = request.app.state.settings
    raw_bytes = await file.read()
    try:
        return build_csv_preview(
            filename=file.filename or "upload.csv",
            raw_bytes=raw_bytes,
            max_size_mb=settings.max_csv_size_mb,
            max_batch_reviews=settings.max_batch_reviews,
            max_review_length=settings.max_review_length,
            review_column=review_column,
            product_column=product_column,
            category_column=category_column,
            default_product_name=default_product_name.strip() or "Uploaded Product",
        )
    except CSVValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc


@router.post("/analyze/csv", response_model=BatchSummaryResponse)
async def analyze_csv_reviews(
    request: Request,
    file: UploadFile = File(...),
    review_column: Optional[str] = Form(default=None),
    product_column: Optional[str] = Form(default=None),
    category_column: Optional[str] = Form(default=None),
    default_product_name: str = Form(default="Uploaded Product"),
    force_reanalyze: bool = Form(default=False),
) -> BatchSummaryResponse:
    """Validate and run generative AI sentiment classification on an uploaded CSV file."""
    settings = request.app.state.settings
    service = request.app.state.sentiment_service
    raw_bytes = await file.read()

    try:
        parsed = parse_and_validate_csv(
            filename=file.filename or "upload.csv",
            raw_bytes=raw_bytes,
            max_size_mb=settings.max_csv_size_mb,
            max_batch_reviews=settings.max_batch_reviews,
            max_review_length=settings.max_review_length,
            review_column=review_column,
            product_column=product_column,
            category_column=category_column,
            default_product_name=default_product_name.strip() or "Uploaded Product",
            enforce_batch_limit=True,
        )
    except CSVValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    try:
        return await service.analyze_batch(
            parsed.items,
            source_type="csv",
            filename=parsed.filename,
            force_reanalyze=force_reanalyze,
            runtime_settings=resolve_request_settings(request),
        )
    except AIProviderError as exc:
        _raise_http_for_provider_error(exc)


@router.post("/analyze/retry/{review_id}", response_model=ReviewRecord)
async def retry_failed_review(review_id: str, request: Request) -> ReviewRecord:
    """Retry sentiment classification for an existing review record."""
    service = request.app.state.sentiment_service
    try:
        updated = await service.retry_review(review_id, runtime_settings=resolve_request_settings(request))
    except AIProviderError as exc:
        _raise_http_for_provider_error(exc)

    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review '{review_id}' not found.")
    return updated


@router.get("/batches")
def list_analysis_batches(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """List bulk and CSV batch processing history."""
    items, total = request.app.state.db.list_batches(limit=limit, offset=offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}
