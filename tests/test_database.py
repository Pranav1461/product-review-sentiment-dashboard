"""Tests for SQLite persistence, indexing, deduplication, filtering, and analytics queries."""

from __future__ import annotations

from pathlib import Path

from backend.database.db import DatabaseManager
from backend.schemas.sentiment_schema import AspectSentiment


def test_persistence_across_restart(tmp_path: Path):
    db_file = tmp_path / "persist.db"
    db1 = DatabaseManager(db_file)
    db1.initialize()

    db1.upsert_review_result(
        review_id="rev_a1",
        product_name="Espresso Mini",
        product_category="Kitchen",
        review_text="Makes rich espresso every morning.",
        sentiment="Positive",
        confidence=0.94,
        explanation="Customer is happy with espresso quality.",
        key_phrases=["rich espresso"],
        aspects=[AspectSentiment(aspect="Product Quality", sentiment="Positive")],
        status="completed",
        error_details=None,
        ai_provider="gemini",
        ai_model="gemini-4-hydrogen",
        prompt_version="1.0.0",
    )

    # Re-open fresh DatabaseManager pointing to same SQLite file (simulates restart)
    db2 = DatabaseManager(db_file)
    loaded = db2.get_review("rev_a1")
    assert loaded is not None
    assert loaded.sentiment == "Positive"
    assert loaded.aspects[0].aspect == "Product Quality"


def test_filtering_search_and_analytics_aggregations(db_manager: DatabaseManager):
    db_manager.upsert_review_result(
        review_id="rev_1",
        product_name="Headphones X",
        product_category="Audio",
        review_text="Crystal clear sound and comfortable cushions.",
        sentiment="Positive",
        confidence=0.9,
        explanation="Praises sound and comfort.",
        key_phrases=["crystal clear sound"],
        aspects=[
            AspectSentiment(aspect="Product Quality", sentiment="Positive"),
            AspectSentiment(aspect="Comfort", sentiment="Positive"),
        ],
        status="completed",
        error_details=None,
        ai_provider="gemini",
        ai_model="gemini-4-hydrogen",
        prompt_version="1.0.0",
    )
    db_manager.upsert_review_result(
        review_id="rev_2",
        product_name="Headphones X",
        product_category="Audio",
        review_text="Bluetooth keeps dropping and price is too high.",
        sentiment="Negative",
        confidence=0.88,
        explanation="Complains about connectivity and price.",
        key_phrases=["keeps dropping", "price is too high"],
        aspects=[
            AspectSentiment(aspect="Connectivity", sentiment="Negative"),
            AspectSentiment(aspect="Price", sentiment="Negative"),
        ],
        status="completed",
        error_details=None,
        ai_provider="gemini",
        ai_model="gemini-4-hydrogen",
        prompt_version="1.0.0",
    )
    db_manager.upsert_review_result(
        review_id="rev_3",
        product_name="Desk Lamp Z",
        product_category="Home",
        review_text="Measures 14 inches tall and includes USB-C cable.",
        sentiment="Neutral",
        confidence=0.8,
        explanation="Factual description only.",
        key_phrases=["14 inches tall"],
        aspects=[],
        status="completed",
        error_details=None,
        ai_provider="gemini",
        ai_model="gemini-4-hydrogen",
        prompt_version="1.0.0",
    )

    pos_items, pos_total = db_manager.list_reviews(sentiment="Positive")
    assert pos_total == 1
    assert pos_items[0].review_id == "rev_1"

    search_items, search_total = db_manager.list_reviews(search="Bluetooth")
    assert search_total == 1
    assert search_items[0].review_id == "rev_2"

    summary = db_manager.get_analytics_summary()
    assert summary.completed_reviews == 3
    assert summary.positive_count == 1
    assert summary.negative_count == 1
    assert summary.neutral_count == 1
    assert summary.positive_percentage == 33.3

    products = db_manager.get_product_analytics()
    assert products[0].product_name == "Headphones X"
    assert products[0].total == 2

    aspects = db_manager.get_aspect_analytics()
    aspect_names = {a.aspect for a in aspects}
    assert {"Product Quality", "Comfort", "Connectivity", "Price"}.issubset(aspect_names)
