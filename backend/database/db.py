"""SQLite database connection management, initialization, and repository queries."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from backend.database.models import SCHEMA_SQL, row_to_review_record
from backend.schemas.sentiment_schema import (
    AnalyticsSummary,
    AspectSentiment,
    AspectSentimentMetric,
    ProductSentimentMetric,
    ReviewRecord,
    TrendPoint,
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def compute_content_hash(product_name: str, review_text: str) -> str:
    """Compute stable SHA-256 hash to prevent unnecessary duplicate analyses."""
    normalized = f"{' '.join(product_name.strip().lower().split())}||{review_text.strip()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class DatabaseManager:
    """Thread-safe SQLite repository for product review sentiment records and batches."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def initialize(self) -> None:
        """Create parent directory, enable WAL mode, and ensure schema/indexes exist."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured SQLite connection with row factory and foreign keys enabled."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
        finally:
            conn.close()

    def health_check(self) -> bool:
        """Verify database connectivity with a lightweight query."""
        try:
            with self.connection() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    # --- Batch Management ---

    def create_batch(
        self,
        *,
        batch_id: str,
        source_type: str,
        total_submitted: int,
        ai_provider: str,
        ai_model: str,
        prompt_version: str,
        filename: Optional[str] = None,
    ) -> dict[str, Any]:
        """Insert a new batch tracking row."""
        now = utc_now_iso()
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO analysis_batches (
                    batch_id, source_type, filename, total_submitted,
                    status, ai_provider, ai_model, prompt_version, created_at
                ) VALUES (?, ?, ?, ?, 'processing', ?, ?, ?, ?)
                """,
                (batch_id, source_type, filename, total_submitted, ai_provider, ai_model, prompt_version, now),
            )
            conn.commit()
        return {
            "batch_id": batch_id,
            "source_type": source_type,
            "filename": filename,
            "total_submitted": total_submitted,
            "created_at": now,
        }

    def complete_batch(
        self,
        *,
        batch_id: str,
        success_count: int,
        failed_count: int,
        deduplicated_count: int,
        status: str,
        error_summary: Optional[str] = None,
    ) -> str:
        """Update batch completion metrics."""
        now = utc_now_iso()
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE analysis_batches
                SET success_count = ?,
                    failed_count = ?,
                    deduplicated_count = ?,
                    status = ?,
                    error_summary = ?,
                    completed_at = ?
                WHERE batch_id = ?
                """,
                (success_count, failed_count, deduplicated_count, status, error_summary, now, batch_id),
            )
            conn.commit()
        return now

    def list_batches(self, limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        """List historical analysis batches newest first."""
        with self.connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM analysis_batches").fetchone()[0]
            rows = conn.execute(
                """
                SELECT * FROM analysis_batches
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return [dict(r) for r in rows], total

    # --- Review Persistence ---

    def find_completed_by_hash(self, content_hash: str) -> Optional[ReviewRecord]:
        """Return an existing completed analysis for identical product+review text."""
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM reviews
                WHERE content_hash = ? AND status = 'completed'
                ORDER BY analyzed_at DESC
                LIMIT 1
                """,
                (content_hash,),
            ).fetchone()
        return row_to_review_record(row, deduplicated=True) if row else None

    def upsert_review_result(
        self,
        *,
        review_id: str,
        product_name: str,
        product_category: Optional[str],
        review_text: str,
        sentiment: Optional[str],
        confidence: Optional[float],
        explanation: Optional[str],
        key_phrases: list[str],
        aspects: list[AspectSentiment],
        status: str,
        error_details: Optional[str],
        ai_provider: Optional[str],
        ai_model: Optional[str],
        prompt_version: Optional[str],
        batch_id: Optional[str] = None,
        source_type: str = "single",
    ) -> ReviewRecord:
        """Insert or update a review record in SQLite."""
        now = utc_now_iso()
        content_hash = compute_content_hash(product_name, review_text)
        phrases_json = json.dumps(key_phrases, ensure_ascii=False)
        aspects_json = json.dumps([a.model_dump() for a in aspects], ensure_ascii=False)
        analyzed_at = now if status == "completed" else None

        with self.connection() as conn:
            existing = conn.execute(
                "SELECT created_at FROM reviews WHERE review_id = ?",
                (review_id,),
            ).fetchone()

            if existing:
                created_at = existing["created_at"]
                conn.execute(
                    """
                    UPDATE reviews
                    SET product_name = ?,
                        product_category = ?,
                        review_text = ?,
                        content_hash = ?,
                        sentiment = ?,
                        confidence = ?,
                        explanation = ?,
                        key_phrases_json = ?,
                        aspects_json = ?,
                        status = ?,
                        error_details = ?,
                        ai_provider = ?,
                        ai_model = ?,
                        prompt_version = ?,
                        analyzed_at = COALESCE(?, analyzed_at)
                    WHERE review_id = ?
                    """,
                    (
                        product_name,
                        product_category,
                        review_text,
                        content_hash,
                        sentiment,
                        confidence,
                        explanation,
                        phrases_json,
                        aspects_json,
                        status,
                        error_details,
                        ai_provider,
                        ai_model,
                        prompt_version,
                        analyzed_at,
                        review_id,
                    ),
                )
            else:
                created_at = now
                conn.execute(
                    """
                    INSERT INTO reviews (
                        review_id, content_hash, product_name, product_category, review_text,
                        sentiment, confidence, explanation, key_phrases_json, aspects_json,
                        status, error_details, ai_provider, ai_model, prompt_version,
                        batch_id, source_type, created_at, analyzed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        review_id,
                        content_hash,
                        product_name,
                        product_category,
                        review_text,
                        sentiment,
                        confidence,
                        explanation,
                        phrases_json,
                        aspects_json,
                        status,
                        error_details,
                        ai_provider,
                        ai_model,
                        prompt_version,
                        batch_id,
                        source_type,
                        created_at,
                        analyzed_at,
                    ),
                )
            conn.commit()
            row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (review_id,)).fetchone()
        return row_to_review_record(row)

    def get_review(self, review_id: str) -> Optional[ReviewRecord]:
        """Fetch a single review by review_id."""
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (review_id,)).fetchone()
        return row_to_review_record(row) if row else None

    def delete_review(self, review_id: str) -> bool:
        """Delete a review record by review_id."""
        with self.connection() as conn:
            cursor = conn.execute("DELETE FROM reviews WHERE review_id = ?", (review_id,))
            conn.commit()
            return cursor.rowcount > 0

    def list_reviews(
        self,
        *,
        sentiment: Optional[str] = None,
        product_name: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ReviewRecord], int]:
        """Query reviews with filtering, text search, sorting, and pagination."""
        clauses: list[str] = []
        params: list[Any] = []

        if sentiment and sentiment != "All":
            clauses.append("sentiment = ?")
            params.append(sentiment)
        if product_name and product_name != "All":
            clauses.append("product_name = ?")
            params.append(product_name)
        if status and status != "All":
            clauses.append("status = ?")
            params.append(status)
        if search:
            clauses.append("(review_text LIKE ? OR product_name LIKE ? OR COALESCE(explanation, '') LIKE ?)")
            like_term = f"%{search.strip()}%"
            params.extend([like_term, like_term, like_term])
        if date_from:
            clauses.append("substr(COALESCE(analyzed_at, created_at), 1, 10) >= ?")
            params.append(date_from[:10])
        if date_to:
            clauses.append("substr(COALESCE(analyzed_at, created_at), 1, 10) <= ?")
            params.append(date_to[:10])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        allowed_sort = {
            "created_at": "created_at",
            "analyzed_at": "COALESCE(analyzed_at, created_at)",
            "product_name": "LOWER(product_name)",
            "sentiment": "sentiment",
            "confidence": "COALESCE(confidence, -1)",
        }
        order_col = allowed_sort.get(sort_by, "created_at")
        order_dir = "ASC" if sort_order.lower() == "asc" else "DESC"

        with self.connection() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM reviews {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT * FROM reviews
                {where_sql}
                ORDER BY {order_col} {order_dir}, created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        return [row_to_review_record(row) for row in rows], total

    def list_products(self) -> list[str]:
        """Return distinct product names stored in the database."""
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT product_name FROM reviews ORDER BY LOWER(product_name) ASC"
            ).fetchall()
        return [row["product_name"] for row in rows]

    # --- Analytics Aggregations ---

    def _build_analytics_filter(
        self,
        *,
        product_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        completed_only: bool = True,
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if completed_only:
            clauses.append("status = 'completed'")
        if product_name and product_name != "All":
            clauses.append("product_name = ?")
            params.append(product_name)
        if date_from:
            clauses.append("substr(COALESCE(analyzed_at, created_at), 1, 10) >= ?")
            params.append(date_from[:10])
        if date_to:
            clauses.append("substr(COALESCE(analyzed_at, created_at), 1, 10) <= ?")
            params.append(date_to[:10])
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def get_analytics_summary(
        self,
        *,
        product_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> AnalyticsSummary:
        """Compute summary KPIs directly from stored SQLite records."""
        all_where, all_params = self._build_analytics_filter(
            product_name=product_name, date_from=date_from, date_to=date_to, completed_only=False
        )
        comp_where, comp_params = self._build_analytics_filter(
            product_name=product_name, date_from=date_from, date_to=date_to, completed_only=True
        )

        with self.connection() as conn:
            totals = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total_reviews,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_reviews,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_reviews,
                    COUNT(DISTINCT product_name) AS distinct_products
                FROM reviews
                {all_where}
                """,
                all_params,
            ).fetchone()

            sent_row = conn.execute(
                f"""
                SELECT
                    SUM(CASE WHEN sentiment = 'Positive' THEN 1 ELSE 0 END) AS positive_count,
                    SUM(CASE WHEN sentiment = 'Negative' THEN 1 ELSE 0 END) AS negative_count,
                    SUM(CASE WHEN sentiment = 'Neutral' THEN 1 ELSE 0 END) AS neutral_count,
                    AVG(confidence) AS avg_confidence,
                    MAX(analyzed_at) AS latest_analysis_at
                FROM reviews
                {comp_where}
                """,
                comp_params,
            ).fetchone()

        total_reviews = totals["total_reviews"] or 0
        completed_reviews = totals["completed_reviews"] or 0
        failed_reviews = totals["failed_reviews"] or 0
        distinct_products = totals["distinct_products"] or 0

        pos = sent_row["positive_count"] or 0
        neg = sent_row["negative_count"] or 0
        neu = sent_row["neutral_count"] or 0

        if completed_reviews > 0:
            pos_pct = round((pos / completed_reviews) * 100, 1)
            neg_pct = round((neg / completed_reviews) * 100, 1)
            neu_pct = round((neu / completed_reviews) * 100, 1)
            counts = [("Positive", pos), ("Negative", neg), ("Neutral", neu)]
            most_common = max(counts, key=lambda x: x[1])[0]
        else:
            pos_pct = neg_pct = neu_pct = 0.0
            most_common = None

        avg_conf = round(float(sent_row["avg_confidence"]), 3) if sent_row["avg_confidence"] is not None else None

        return AnalyticsSummary(
            total_reviews=total_reviews,
            completed_reviews=completed_reviews,
            failed_reviews=failed_reviews,
            positive_count=pos,
            negative_count=neg,
            neutral_count=neu,
            positive_percentage=pos_pct,
            negative_percentage=neg_pct,
            neutral_percentage=neu_pct,
            most_common_sentiment=most_common,
            average_confidence=avg_conf,
            latest_analysis_at=sent_row["latest_analysis_at"],
            distinct_products=distinct_products,
        )

    def get_sentiment_trends(
        self,
        *,
        product_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[TrendPoint]:
        """Compute daily sentiment volume and distribution over time."""
        where_sql, params = self._build_analytics_filter(
            product_name=product_name, date_from=date_from, date_to=date_to, completed_only=True
        )
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    substr(COALESCE(analyzed_at, created_at), 1, 10) AS day,
                    SUM(CASE WHEN sentiment = 'Positive' THEN 1 ELSE 0 END) AS positive,
                    SUM(CASE WHEN sentiment = 'Negative' THEN 1 ELSE 0 END) AS negative,
                    SUM(CASE WHEN sentiment = 'Neutral' THEN 1 ELSE 0 END) AS neutral,
                    COUNT(*) AS total
                FROM reviews
                {where_sql}
                GROUP BY day
                ORDER BY day ASC
                """,
                params,
            ).fetchall()

        return [
            TrendPoint(
                date=r["day"],
                positive=r["positive"] or 0,
                negative=r["negative"] or 0,
                neutral=r["neutral"] or 0,
                total=r["total"] or 0,
            )
            for r in rows
        ]

    def get_product_analytics(
        self,
        *,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 25,
    ) -> list[ProductSentimentMetric]:
        """Aggregate sentiment counts grouped by product name."""
        where_sql, params = self._build_analytics_filter(
            date_from=date_from, date_to=date_to, completed_only=True
        )
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    product_name,
                    MAX(product_category) AS product_category,
                    COUNT(*) AS total,
                    SUM(CASE WHEN sentiment = 'Positive' THEN 1 ELSE 0 END) AS positive,
                    SUM(CASE WHEN sentiment = 'Negative' THEN 1 ELSE 0 END) AS negative,
                    SUM(CASE WHEN sentiment = 'Neutral' THEN 1 ELSE 0 END) AS neutral
                FROM reviews
                {where_sql}
                GROUP BY product_name
                ORDER BY total DESC, LOWER(product_name) ASC
                LIMIT ?
                """,
                [*params, limit],
            ).fetchall()

        metrics: list[ProductSentimentMetric] = []
        for r in rows:
            total = r["total"] or 0
            pos = r["positive"] or 0
            metrics.append(
                ProductSentimentMetric(
                    product_name=r["product_name"],
                    product_category=r["product_category"],
                    total=total,
                    positive=pos,
                    negative=r["negative"] or 0,
                    neutral=r["neutral"] or 0,
                    positive_rate=round((pos / total) * 100, 1) if total else 0.0,
                )
            )
        return metrics

    def get_aspect_analytics(
        self,
        *,
        product_name: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> list[AspectSentimentMetric]:
        """Aggregate aspect-level sentiments strictly from validated stored AI aspect arrays."""
        where_sql, params = self._build_analytics_filter(
            product_name=product_name, date_from=date_from, date_to=date_to, completed_only=True
        )
        with self.connection() as conn:
            rows = conn.execute(
                f"SELECT aspects_json FROM reviews {where_sql}",
                params,
            ).fetchall()

        counts: dict[str, dict[str, int]] = defaultdict(lambda: {"Positive": 0, "Negative": 0, "Neutral": 0})
        canonical_names: dict[str, str] = {}

        for r in rows:
            try:
                aspects = json.loads(r["aspects_json"] or "[]")
            except json.JSONDecodeError:
                continue
            for item in aspects:
                if not isinstance(item, dict):
                    continue
                aspect_raw = str(item.get("aspect", "")).strip()
                sentiment = item.get("sentiment")
                if not aspect_raw or sentiment not in ("Positive", "Negative", "Neutral"):
                    continue
                key = aspect_raw.lower()
                canonical_names.setdefault(key, aspect_raw)
                counts[key][sentiment] += 1

        results: list[AspectSentimentMetric] = []
        for key, tally in counts.items():
            total = tally["Positive"] + tally["Negative"] + tally["Neutral"]
            if total == 0:
                continue
            results.append(
                AspectSentimentMetric(
                    aspect=canonical_names[key],
                    total=total,
                    positive=tally["Positive"],
                    negative=tally["Negative"],
                    neutral=tally["Neutral"],
                    positive_rate=round((tally["Positive"] / total) * 100, 1),
                    negative_rate=round((tally["Negative"] / total) * 100, 1),
                )
            )

        results.sort(key=lambda m: (-m.total, m.aspect.lower()))
        return results
