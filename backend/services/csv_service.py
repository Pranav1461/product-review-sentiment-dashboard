"""CSV parsing, column detection, and strict input validation using Pandas."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from backend.schemas.sentiment_schema import BatchReviewItem, CSVPreviewResponse, CSVPreviewRow

REVIEW_COL_CANDIDATES = (
    "review_text",
    "review",
    "reviews",
    "text",
    "comment",
    "comments",
    "feedback",
    "body",
    "content",
)
PRODUCT_COL_CANDIDATES = (
    "product_name",
    "product",
    "item_name",
    "item",
    "product_title",
    "title",
    "name",
)
CATEGORY_COL_CANDIDATES = (
    "product_category",
    "category",
    "department",
    "segment",
)


class CSVValidationError(ValueError):
    """Raised when an uploaded CSV fails format, size, column, or content validation."""


@dataclass
class ParsedCSVResult:
    """Validated CSV extraction output."""

    filename: str
    columns: list[str]
    review_column: str
    product_column: Optional[str]
    category_column: Optional[str]
    total_rows: int
    empty_or_invalid_rows: int
    items: list[BatchReviewItem]


def _match_column(columns: list[str], candidates: tuple[str, ...]) -> Optional[str]:
    lowered = {col.strip().lower(): col for col in columns}
    for candidate in candidates:
        if candidate in lowered:
            return lowered[candidate]
    return None


def _decode_csv_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise CSVValidationError("Unable to decode CSV file. Please save it as UTF-8.")


def parse_and_validate_csv(
    *,
    filename: str,
    raw_bytes: bytes,
    max_size_mb: int,
    max_batch_reviews: int,
    max_review_length: int,
    review_column: Optional[str] = None,
    product_column: Optional[str] = None,
    category_column: Optional[str] = None,
    default_product_name: str = "Uploaded Product",
    enforce_batch_limit: bool = True,
) -> ParsedCSVResult:
    """Parse uploaded CSV bytes via Pandas and validate structure, columns, and review limits."""
    safe_name = (filename or "").strip()
    if not safe_name.lower().endswith(".csv"):
        raise CSVValidationError("Unsupported file format. Please upload a .csv file.")

    if not raw_bytes or not raw_bytes.strip():
        raise CSVValidationError("The uploaded CSV file is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise CSVValidationError(f"CSV file exceeds the maximum allowed size of {max_size_mb} MB.")

    text = _decode_csv_bytes(raw_bytes)
    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as exc:
        raise CSVValidationError("The CSV file contains no rows or headers.") from exc
    except pd.errors.ParserError as exc:
        raise CSVValidationError("Malformed CSV syntax. Please check quotes and delimiters.") from exc
    except Exception as exc:
        raise CSVValidationError("Unable to parse CSV file.") from exc

    columns = [str(col).strip() for col in df.columns]
    df.columns = columns
    if not columns or df.empty:
        raise CSVValidationError("The CSV file contains headers but no review rows.")

    resolved_review_col = (
        review_column.strip() if review_column and review_column.strip() else _match_column(columns, REVIEW_COL_CANDIDATES)
    )
    if not resolved_review_col or resolved_review_col not in columns:
        if review_column:
            raise CSVValidationError(f"Selected review column '{review_column}' was not found in CSV headers.")
        raise CSVValidationError(
            "Could not auto-detect a review column. Include a 'review_text' or 'review' column, "
            "or select the review column manually."
        )

    resolved_product_col = (
        product_column.strip()
        if product_column and product_column.strip()
        else _match_column(columns, PRODUCT_COL_CANDIDATES)
    )
    if product_column and resolved_product_col not in columns:
        raise CSVValidationError(f"Selected product column '{product_column}' was not found in CSV headers.")

    resolved_category_col = (
        category_column.strip()
        if category_column and category_column.strip()
        else _match_column(columns, CATEGORY_COL_CANDIDATES)
    )
    if category_column and resolved_category_col not in columns:
        raise CSVValidationError(f"Selected category column '{category_column}' was not found in CSV headers.")

    items: list[BatchReviewItem] = []
    empty_or_invalid_rows = 0

    for idx, row in df.iterrows():
        raw_review = str(row[resolved_review_col]).strip()
        if not raw_review:
            empty_or_invalid_rows += 1
            continue

        if len(raw_review) > max_review_length:
            raise CSVValidationError(
                f"Row {int(idx) + 2} exceeds the maximum review length of {max_review_length} characters."
            )

        raw_product = str(row[resolved_product_col]).strip() if resolved_product_col else ""
        product_val = " ".join(raw_product.split())[:160] if raw_product else default_product_name

        raw_cat = str(row[resolved_category_col]).strip() if resolved_category_col else ""
        category_val = " ".join(raw_cat.split())[:100] if raw_cat else None

        items.append(
            BatchReviewItem(
                product_name=product_val,
                product_category=category_val,
                review_text=raw_review,
            )
        )

    if not items:
        raise CSVValidationError("No non-empty product reviews were found in the selected column.")

    if enforce_batch_limit and len(items) > max_batch_reviews:
        raise CSVValidationError(
            f"CSV contains {len(items)} valid reviews, exceeding the batch limit of {max_batch_reviews}."
        )

    return ParsedCSVResult(
        filename=safe_name,
        columns=columns,
        review_column=resolved_review_col,
        product_column=resolved_product_col,
        category_column=resolved_category_col,
        total_rows=len(df),
        empty_or_invalid_rows=empty_or_invalid_rows,
        items=items,
    )


def build_csv_preview(
    *,
    filename: str,
    raw_bytes: bytes,
    max_size_mb: int,
    max_batch_reviews: int,
    max_review_length: int,
    review_column: Optional[str] = None,
    product_column: Optional[str] = None,
    category_column: Optional[str] = None,
    default_product_name: str = "Uploaded Product",
) -> CSVPreviewResponse:
    """Return a validated CSV preview response without running AI inference."""
    parsed = parse_and_validate_csv(
        filename=filename,
        raw_bytes=raw_bytes,
        max_size_mb=max_size_mb,
        max_batch_reviews=max_batch_reviews,
        max_review_length=max_review_length,
        review_column=review_column,
        product_column=product_column,
        category_column=category_column,
        default_product_name=default_product_name,
        enforce_batch_limit=False,
    )

    sample_rows = [
        CSVPreviewRow(
            row_number=i + 1,
            product_name=item.product_name,
            product_category=item.product_category,
            review_text=item.review_text[:280],
        )
        for i, item in enumerate(parsed.items[:8])
    ]

    return CSVPreviewResponse(
        filename=parsed.filename,
        columns=parsed.columns,
        detected_review_column=parsed.review_column,
        detected_product_column=parsed.product_column,
        detected_category_column=parsed.category_column,
        total_rows=parsed.total_rows,
        valid_review_count=len(parsed.items),
        empty_or_invalid_rows=parsed.empty_or_invalid_rows,
        sample_rows=sample_rows,
        exceeds_batch_limit=len(parsed.items) > max_batch_reviews,
        max_batch_reviews=max_batch_reviews,
    )
