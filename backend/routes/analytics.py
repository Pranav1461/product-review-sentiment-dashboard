"""Analytics endpoints aggregating sentiment metrics from persisted SQLite results."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, Request

from backend.schemas.sentiment_schema import (
    AnalyticsSummary,
    AspectSentimentMetric,
    ProductSentimentMetric,
    TrendPoint,
)

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
def analytics_summary(
    request: Request,
    product_name: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
) -> AnalyticsSummary:
    """Return overall sentiment counts, percentages, and latest analysis timestamp."""
    return request.app.state.db.get_analytics_summary(
        product_name=product_name,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/trends", response_model=list[TrendPoint])
def analytics_trends(
    request: Request,
    product_name: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
) -> list[TrendPoint]:
    """Return daily sentiment distribution and volume trends."""
    return request.app.state.db.get_sentiment_trends(
        product_name=product_name,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/products", response_model=list[ProductSentimentMetric])
def analytics_products(
    request: Request,
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
) -> list[ProductSentimentMetric]:
    """Return sentiment breakdown per product."""
    return request.app.state.db.get_product_analytics(
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )


@router.get("/aspects", response_model=list[AspectSentimentMetric])
def analytics_aspects(
    request: Request,
    product_name: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
) -> list[AspectSentimentMetric]:
    """Return aspect-level sentiment stats aggregated solely from validated AI aspect results."""
    return request.app.state.db.get_aspect_analytics(
        product_name=product_name,
        date_from=date_from,
        date_to=date_to,
    )
