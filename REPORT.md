# SentimentPulse — Product Review Sentiment Analysis Report

**Date:** November 27, 2026  
**Project:** SentimentPulse — Product Review Sentiment Analysis Dashboard  
**AI Provider & Model Tested:** Google Gemini (`gemini-3.1-flash-lite`)  
**Prompt Template Version:** `1.0.0` (`prompts/sentiment_prompt.txt`)

---

## 1. Executive Summary

**SentimentPulse** is a full-stack Generative AI application that ingests individual product reviews, multi-review batches, and CSV spreadsheets; classifies each review into **Positive**, **Negative**, or **Neutral** using structured JSON validation; extracts key opinion phrases and aspect-level sentiments; persists results in SQLite; and presents actionable analytics through a responsive React + Vite dashboard.

To validate the live system end-to-end, **20 diverse product reviews** across **5 products** were analyzed through the running FastAPI backend and Google Gemini API (`gemini-3.1-flash-lite`), achieving a **100% completion rate (20/20 succeeded, 0 failed)**.

---

## 2. Live Dataset & Sentiment Overview (20 Reviews)

All metrics below are computed directly from the live SQLite database populated via `POST /api/analyze/csv` (`data/sample_reviews.csv`, 10 reviews) and `POST /api/analyze/batch` (10 additional reviews):

| Metric | Observed Value |
|---|---|
| **Total Reviews Analyzed** | **20** |
| **Completed / Failed** | **20 completed / 0 failed** |
| **Positive Reviews** | **10 (50.0%)** |
| **Negative Reviews** | **7 (35.0%)** |
| **Neutral Reviews** | **3 (15.0%)** |
| **Most Common Sentiment** | **Positive** |
| **Average Model Confidence (Estimate)** | **0.95** *(uncalibrated LLM estimate)* |
| **Distinct Products** | **5** |
| **Distinct Aspects Detected** | **9** |

### Batch Ingestion Runs

| Batch ID | Source | Submitted | Completed | Failed | Status | Model |
|---|---|---|---|---|---|---|
| `batch_3444d24bc83f` | CSV (`sample_reviews.csv`) | 10 | 10 | 0 | `completed` | `gemini-3.1-flash-lite` |
| `batch_be5c3bf11c29` | Multi-Review Batch | 10 | 10 | 0 | `completed` | `gemini-3.1-flash-lite` |

---

## 3. Product-Wise Sentiment Breakdown

| Product | Category | Total | Positive | Negative | Neutral | Positive Rate |
|---|---|---|---|---|---|---|
| **BrewMaster Espresso Mini** | Kitchen | 4 | 3 | 1 | 0 | **75.0%** |
| **AeroSound Pro Headphones** | Audio | 4 | 2 | 1 | 1 | **50.0%** |
| **ErgoFlow Mechanical Keyboard** | Peripherals | 4 | 2 | 1 | 1 | **50.0%** |
| **VoltCharge 65W GaN Adapter** | Accessories | 4 | 2 | 2 | 0 | **50.0%** |
| **Lumino Desk Lamp** | Home Office | 4 | 1 | 2 | 1 | **25.0%** |

---

## 4. Aspect-Level Sentiment Breakdown

Only aspects explicitly mentioned in the 20 reviews were extracted and aggregated:

| Aspect | Total Mentions | Positive | Neutral | Negative | Positive % | Negative % |
|---|---|---|---|---|---|---|
| **Performance** | 15 | 11 | 1 | 3 | 73.3% | 20.0% |
| **Design** | 5 | 4 | 0 | 1 | 80.0% | 20.0% |
| **Ease of Use** | 3 | 1 | 0 | 2 | 33.3% | 66.7% |
| **Product Quality** | 3 | 1 | 0 | 2 | 33.3% | 66.7% |
| **Customer Service** | 2 | 0 | 0 | 2 | 0.0% | 100.0% |
| **Price** | 2 | 1 | 0 | 1 | 50.0% | 50.0% |
| **Battery Life** | 1 | 1 | 0 | 0 | 100.0% | 0.0% |
| **Delivery** | 1 | 1 | 0 | 0 | 100.0% | 0.0% |
| **Packaging** | 1 | 0 | 0 | 1 | 0.0% | 100.0% |

---

## 5. Complete 20-Review Classification Log

Below are all 20 reviews classified live by `gemini-3.1-flash-lite`, demonstrating handling of **sarcasm**, **negation**, **mixed trade-offs**, **multilingual Spanish**, **informal slang**, **ultra-short text**, and **factual descriptions**:

| # | Product | Review Excerpt | Sentiment | Confidence | Key Aspects |
|---|---|---|---|---|---|
| 1 | AeroSound Pro Headphones | *"Battery life easily lasts 35 hours and the active noise cancellation blocks out office chatter completely. Best audio purchase this year."* | **Positive** | 1.00 | Battery Life (+), Performance (+) |
| 2 | AeroSound Pro Headphones | *"Oh wonderful, the left earcup stopped working after 4 days. Customer support asked me to pay for return shipping. Total waste of money."* | **Negative** | 1.00 | Product Quality (-), Customer Service (-) |
| 3 | AeroSound Pro Headphones | *"Arrived in standard cardboard box on Tuesday. Weighs 260g and connects via Bluetooth 5.3 or 3.5mm cable."* | **Neutral** | 0.95 | — *(purely factual)* |
| 4 | AeroSound Pro Headphones | *"Sound quality is crisp and comfortable for long flights, though the companion app crashes occasionally on Android."* | **Positive** | 0.90 | Performance (+), Ease of Use (-) |
| 5 | VoltCharge 65W GaN Adapter | *"Not bad at all! Charges my laptop and phone together without getting hot."* | **Positive** | 0.95 | Performance (+) |
| 6 | VoltCharge 65W GaN Adapter | *"It looks sleek and compact, but it makes a high-pitched coil whine whenever plugged in and charges way slower than advertised."* | **Negative** | 1.00 | Design (+), Performance (-) |
| 7 | BrewMaster Espresso Mini | *"Decent crema for the price point, setup took five minutes. Water tank is a bit small so I refill daily, still happy overall."* | **Positive** | 0.90 | Performance (+), Ease of Use (+) |
| 8 | BrewMaster Espresso Mini | *"Llegó rápido y funciona perfecto, el café sale muy caliente."* | **Positive** | 1.00 | Delivery (+), Performance (+) |
| 9 | Lumino Desk Lamp | *"Good brightness levels, terrible touch slider that barely registers my finger. Returning it tomorrow."* | **Negative** | 0.95 | Performance (+), Ease of Use (-) |
| 10 | Lumino Desk Lamp | *"Works."* | **Neutral** | 0.80 | Performance (~) |
| 11 | ErgoFlow Mechanical Keyboard | *"Tactile brown switches feel crisp and the aluminum frame has zero flex. Typing all day is genuinely comfortable."* | **Positive** | 0.98 | Performance (+), Product Quality (+) |
| 12 | ErgoFlow Mechanical Keyboard | *"Three keys started double-typing within two weeks and customer service stopped replying after asking for a video."* | **Negative** | 0.99 | Performance (-), Customer Service (-) |
| 13 | ErgoFlow Mechanical Keyboard | *"Comes with a braided USB-C cable, keycap puller, and Mac modifier keycaps inside the box."* | **Neutral** | 0.95 | — *(purely factual)* |
| 14 | ErgoFlow Mechanical Keyboard | *"Love the clean minimalist design and quiet acoustics, though the battery indicator LED is way too bright at night."* | **Positive** | 0.90 | Design (+), Performance (+) |
| 15 | VoltCharge 65W GaN Adapter | *"Tiny footprint for a 65W charger—saved tons of space in my travel pouch and fast-charges my MacBook Air."* | **Positive** | 0.98 | Design (+), Performance (+) |
| 16 | VoltCharge 65W GaN Adapter | *"Packaging arrived crushed and the folding prongs feel loose right out of the box. Returning for a refund."* | **Negative** | 0.99 | Packaging (-), Product Quality (-) |
| 17 | BrewMaster Espresso Mini | *"Honestly thought a compact machine would be weak, but I wasn't disappointed at all—rich shots every morning!"* | **Positive** | 0.97 | Performance (+) |
| 18 | BrewMaster Espresso Mini | *"Great stainless finish, terrible steam wand pressure that barely froths milk. Overpriced for what it delivers."* | **Negative** | 0.96 | Design (+), Performance (-), Price (-) |
| 19 | Lumino Desk Lamp | *"Warm and cool color temperature presets make late-night reading easy on the eyes. Worth every penny."* | **Positive** | 0.98 | Performance (+), Price (+) |
| 20 | Lumino Desk Lamp | *"tbh kinda mid, lighting is ok i guess, base takes up more desk space than expected"* | **Negative** | 0.85 | Design (-) |

---

## 6. Dashboard Screenshots

Captured directly from the live running dashboard (`http://127.0.0.1:5173/`) after classifying all 20 reviews via Gemini (`gemini-3.1-flash-lite`):

### Overview — KPI Strip & Sentiment Breakdown
![Overview Dashboard](docs/screenshots/01-overview.png)

### All Reviews — Searchable & Sortable Review Table
![All Reviews Table](docs/screenshots/02-all-reviews.png)

### Review Detail Dialog — Sarcasm & Topic Inspection
![Review Detail Dialog](docs/screenshots/03-review-detail-dialog.png)

### Trends & Charts — Polarity & Product Comparison
![Trends and Charts](docs/screenshots/04-trends-charts.png)

### Topics & Aspects — Mentioned Product Topics
![Topics and Aspects](docs/screenshots/05-topics-aspects.png)

### Past Uploads — CSV & Multi-Review Batch History
![Past Uploads History](docs/screenshots/06-past-uploads.png)

### Settings — Hidden API Key & Live Model Picker (26 Fetched Models)
![Settings Page](docs/screenshots/07-settings.png)

---

## 7. Automated Test & Build Verification

- **Backend Test Suite (`python -m pytest -v`)**: **23 passed, 0 failed**
  - `tests/test_api.py` (7 tests): Health/status, secret isolation, credential save/clear, live model fetch endpoint, single/batch/reviews/analytics flow, CSV preview/upload/validation errors, HTTP error mappings (`401`, `429`, `504`).
  - `tests/test_database.py` (2 tests): Persistence across DB re-initialization/restart, filtering, search, and analytics aggregations.
  - `tests/test_sentiment.py` (5 tests): Diverse sentiment categories, deduplication, invalid JSON retry + failure marking, partial batch failure preservation, retry recovery, rate-limit backoff & timeout handling.
  - `tests/test_validation.py` (9 tests): Prompt rendering, missing template error, valid JSON, controlled fence/comma repair, malformed JSON, unexpected structure, unsupported/missing labels, out-of-range confidence, missing & duplicate `review_id`s.
- **Frontend Production Build (`npm run build`)**: Passed cleanly (`dist/` bundled with Vite 6).
