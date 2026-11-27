"""Review history CRUD, filtering, searching, and product listing endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.schemas.sentiment_schema import ReviewListResponse, ReviewRecord

router = APIRouter(prefix="/api", tags=["Reviews"])


@router.get("/reviews", response_model=ReviewListResponse)
def list_reviews(
    request: Request,
    sentiment: Optional[str] = Query(default=None),
    product_name: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None, max_length=200),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ReviewListResponse:
    """List persisted product reviews with sentiment, product, date, search, and sort filters."""
    items, total = request.app.state.db.list_reviews(
        sentiment=sentiment,
        product_name=product_name,
        status=review_status,
        search=search,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return ReviewListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/reviews/{review_id}", response_model=ReviewRecord)
def get_review_detail(review_id: str, request: Request) -> ReviewRecord:
    """Retrieve full details for a single analyzed review."""
    record = request.app.state.db.get_review(review_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review '{review_id}' not found.")
    return record


@router.delete("/reviews/{review_id}")
def delete_review_record(review_id: str, request: Request) -> dict:
    """Delete a persisted review record."""
    deleted = request.app.state.db.delete_review(review_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review '{review_id}' not found.")
    return {"deleted": True, "review_id": review_id}


@router.get("/products")
def list_distinct_products(request: Request) -> dict:
    """Return distinct product names present in stored analyses."""
    return {"products": request.app.state.db.list_products()}
