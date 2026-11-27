"""Pydantic schemas for review submission, AI structured JSON output, and analytics."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SentimentLabel = Literal["Positive", "Negative", "Neutral"]
ProcessingStatus = Literal["completed", "failed", "pending"]


class AspectSentiment(BaseModel):
    """Aspect-level sentiment detected directly from the review text."""

    model_config = ConfigDict(extra="forbid")

    aspect: str = Field(..., min_length=1, max_length=80)
    sentiment: SentimentLabel

    @field_validator("aspect")
    @classmethod
    def _clean_aspect(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Aspect name cannot be empty.")
        return cleaned


class AIReviewClassification(BaseModel):
    """Expected per-review object returned inside the AI model's JSON response."""

    model_config = ConfigDict(extra="forbid")

    review_id: str = Field(..., min_length=1, max_length=100)
    sentiment: SentimentLabel
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    explanation: str = Field(..., min_length=3, max_length=1000)
    key_phrases: list[str] = Field(default_factory=list, max_length=12)
    aspects: list[AspectSentiment] = Field(default_factory=list, max_length=15)

    @field_validator("explanation")
    @classmethod
    def _clean_explanation(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 3:
            raise ValueError("Explanation must be at least 3 characters.")
        return cleaned

    @field_validator("key_phrases")
    @classmethod
    def _clean_key_phrases(cls, phrases: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for phrase in phrases:
            item = " ".join(str(phrase).strip().split())
            if item and item.lower() not in seen:
                seen.add(item.lower())
                cleaned.append(item[:160])
        return cleaned


class AIBatchResponse(BaseModel):
    """Top-level structured JSON response required from the generative AI model."""

    model_config = ConfigDict(extra="forbid")

    results: list[AIReviewClassification]


# --- Incoming API Request Schemas ---


class SingleReviewRequest(BaseModel):
    """Request payload for single-review sentiment analysis."""

    product_name: str = Field(..., min_length=1, max_length=160)
    product_category: Optional[str] = Field(default=None, max_length=100)
    review_text: str = Field(..., min_length=1, max_length=5000)
    force_reanalyze: bool = False

    @field_validator("product_name")
    @classmethod
    def _validate_product_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Product name cannot be empty or whitespace only.")
        return cleaned

    @field_validator("product_category")
    @classmethod
    def _validate_category(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned or None

    @field_validator("review_text")
    @classmethod
    def _validate_review_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Review text cannot be empty or whitespace only.")
        return cleaned


class BatchReviewItem(BaseModel):
    """Single item in a batch review submission."""

    review_id: Optional[str] = Field(default=None, max_length=100)
    product_name: str = Field(..., min_length=1, max_length=160)
    product_category: Optional[str] = Field(default=None, max_length=100)
    review_text: str = Field(..., min_length=1, max_length=5000)

    @field_validator("product_name")
    @classmethod
    def _validate_product_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Product name cannot be empty or whitespace only.")
        return cleaned

    @field_validator("product_category")
    @classmethod
    def _validate_category(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        return cleaned or None

    @field_validator("review_text")
    @classmethod
    def _validate_review_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Review text cannot be empty or whitespace only.")
        return cleaned


class BatchReviewRequest(BaseModel):
    """Request payload for multi-review batch analysis."""

    reviews: list[BatchReviewItem] = Field(..., min_length=1, max_length=100)
    force_reanalyze: bool = False


class CredentialsUpdateRequest(BaseModel):
    """Request payload to configure AI provider/model and store an API key on the backend."""

    ai_provider: Literal["gemini", "anthropic", "openai"]
    ai_model: Optional[str] = Field(default=None, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=300, repr=False)

    @field_validator("ai_model")
    @classmethod
    def _clean_model(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("api_key")
    @classmethod
    def _clean_api_key(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class FetchModelsRequest(BaseModel):
    """Request payload to fetch live available models for a provider."""

    ai_provider: Literal["gemini", "anthropic", "openai"]
    api_key: Optional[str] = Field(default=None, max_length=300, repr=False)

    @field_validator("api_key")
    @classmethod
    def _clean_optional_key(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ModelOption(BaseModel):
    """Model metadata returned from provider model discovery."""

    id: str
    display_name: str
    description: Optional[str] = None


class FetchModelsResponse(BaseModel):
    """List of available models returned by the AI provider."""

    provider: str
    models: list[ModelOption]


# --- Stored Record & API Response Schemas ---


class ReviewRecord(BaseModel):
    """Persisted review + sentiment analysis result returned by API."""

    review_id: str
    product_name: str
    product_category: Optional[str] = None
    review_text: str
    sentiment: Optional[SentimentLabel] = None
    confidence: Optional[float] = None
    confidence_note: str = "Model-generated estimate (not a calibrated statistical probability)"
    explanation: Optional[str] = None
    key_phrases: list[str] = Field(default_factory=list)
    aspects: list[AspectSentiment] = Field(default_factory=list)
    status: ProcessingStatus
    error_details: Optional[str] = None
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None
    prompt_version: Optional[str] = None
    batch_id: Optional[str] = None
    source_type: str = "single"
    deduplicated: bool = False
    created_at: str
    analyzed_at: Optional[str] = None


class BatchSummaryResponse(BaseModel):
    """Summary returned after a batch or CSV analysis run."""

    batch_id: str
    source_type: str
    total_submitted: int
    processed_count: int
    success_count: int
    failed_count: int
    deduplicated_count: int = 0
    status: str
    created_at: str
    completed_at: Optional[str] = None
    results: list[ReviewRecord]


class ReviewListResponse(BaseModel):
    """Paginated list of stored reviews."""

    items: list[ReviewRecord]
    total: int
    limit: int
    offset: int


class CSVPreviewRow(BaseModel):
    """Sample row returned during CSV preview."""

    row_number: int
    product_name: str
    product_category: Optional[str] = None
    review_text: str


class CSVPreviewResponse(BaseModel):
    """Preview metadata before confirming CSV sentiment processing."""

    filename: str
    columns: list[str]
    detected_review_column: Optional[str] = None
    detected_product_column: Optional[str] = None
    detected_category_column: Optional[str] = None
    total_rows: int
    valid_review_count: int
    empty_or_invalid_rows: int
    sample_rows: list[CSVPreviewRow]
    exceeds_batch_limit: bool
    max_batch_reviews: int


class AnalyticsSummary(BaseModel):
    """Aggregate sentiment metrics computed exclusively from stored completed analyses."""

    total_reviews: int
    completed_reviews: int
    failed_reviews: int
    positive_count: int
    negative_count: int
    neutral_count: int
    positive_percentage: float
    negative_percentage: float
    neutral_percentage: float
    most_common_sentiment: Optional[SentimentLabel] = None
    average_confidence: Optional[float] = None
    latest_analysis_at: Optional[str] = None
    distinct_products: int


class TrendPoint(BaseModel):
    """Daily sentiment counts for trend visualization."""

    date: str
    positive: int
    negative: int
    neutral: int
    total: int


class ProductSentimentMetric(BaseModel):
    """Product-level sentiment breakdown."""

    product_name: str
    product_category: Optional[str] = None
    total: int
    positive: int
    negative: int
    neutral: int
    positive_rate: float


class AspectSentimentMetric(BaseModel):
    """Aspect-level sentiment breakdown aggregated from validated AI aspect results."""

    aspect: str
    total: int
    positive: int
    negative: int
    neutral: int
    positive_rate: float
    negative_rate: float
