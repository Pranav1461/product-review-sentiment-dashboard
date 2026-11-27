"""SQLite schema definitions and row conversion helpers."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.schemas.sentiment_schema import AspectSentiment, ReviewRecord

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS analysis_batches (
    batch_id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    filename TEXT,
    total_submitted INTEGER NOT NULL DEFAULT 0,
    success_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    deduplicated_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'processing',
    ai_provider TEXT,
    ai_model TEXT,
    prompt_version TEXT,
    error_summary TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,
    product_name TEXT NOT NULL,
    product_category TEXT,
    review_text TEXT NOT NULL,
    sentiment TEXT CHECK (sentiment IN ('Positive', 'Negative', 'Neutral') OR sentiment IS NULL),
    confidence REAL CHECK ((confidence >= 0.0 AND confidence <= 1.0) OR confidence IS NULL),
    explanation TEXT,
    key_phrases_json TEXT NOT NULL DEFAULT '[]',
    aspects_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL CHECK (status IN ('completed', 'failed', 'pending')),
    error_details TEXT,
    ai_provider TEXT,
    ai_model TEXT,
    prompt_version TEXT,
    batch_id TEXT,
    source_type TEXT NOT NULL DEFAULT 'single',
    created_at TEXT NOT NULL,
    analyzed_at TEXT,
    FOREIGN KEY (batch_id) REFERENCES analysis_batches(batch_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_reviews_content_hash ON reviews(content_hash);
CREATE INDEX IF NOT EXISTS idx_reviews_sentiment ON reviews(sentiment);
CREATE INDEX IF NOT EXISTS idx_reviews_product_name ON reviews(product_name);
CREATE INDEX IF NOT EXISTS idx_reviews_status ON reviews(status);
CREATE INDEX IF NOT EXISTS idx_reviews_analyzed_at ON reviews(analyzed_at);
CREATE INDEX IF NOT EXISTS idx_reviews_created_at ON reviews(created_at);
CREATE INDEX IF NOT EXISTS idx_reviews_batch_id ON reviews(batch_id);
CREATE INDEX IF NOT EXISTS idx_batches_created_at ON analysis_batches(created_at);
"""


def row_to_review_record(row: sqlite3.Row | dict[str, Any], *, deduplicated: bool = False) -> ReviewRecord:
    """Convert a SQLite row into a typed ReviewRecord."""
    data = dict(row)
    raw_phrases = json.loads(data.get("key_phrases_json") or "[]")
    raw_aspects = json.loads(data.get("aspects_json") or "[]")
    aspects = [AspectSentiment.model_validate(item) for item in raw_aspects if isinstance(item, dict)]

    return ReviewRecord(
        review_id=data["review_id"],
        product_name=data["product_name"],
        product_category=data.get("product_category"),
        review_text=data["review_text"],
        sentiment=data.get("sentiment"),
        confidence=data.get("confidence"),
        explanation=data.get("explanation"),
        key_phrases=[str(p) for p in raw_phrases],
        aspects=aspects,
        status=data["status"],
        error_details=data.get("error_details"),
        ai_provider=data.get("ai_provider"),
        ai_model=data.get("ai_model"),
        prompt_version=data.get("prompt_version"),
        batch_id=data.get("batch_id"),
        source_type=data.get("source_type") or "single",
        deduplicated=deduplicated,
        created_at=data["created_at"],
        analyzed_at=data.get("analyzed_at"),
    )
