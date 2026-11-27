# SentimentPulse — Product Review Sentiment Analysis Dashboard

An end-to-end full-stack **Product Review Sentiment Analysis Dashboard** built with **React + Vite**, **FastAPI**, **SQLite**, and a **configurable Generative AI provider layer** (Google Gemini, Anthropic, or OpenAI).

---

## 1. Project Overview

Customer reviews across e-commerce and SaaS products contain nuanced language—sarcasm, negation, mixed pros/cons, informal phrasing, emojis, and multilingual feedback. Keyword-based sentiment rules routinely misclassify statements such as *"Good packaging, too bad the motor died in two days"* as positive.

**SentimentPulse** solves this by combining a versioned Generative AI prompt pipeline, strict structured JSON validation, SQLite persistence, and an interactive product-analytics dashboard.

### Objectives

- Accept single product reviews, multi-review batches, and validated CSV uploads.
- Classify every review into **Positive**, **Negative**, or **Neutral** using a Generative AI model via official APIs.
- Enforce structured JSON output with Pydantic validation, controlled repair, and one-shot structured retry.
- Persist reviews, classifications, aspect-level sentiments, model metadata, and batch runs in SQLite.
- Visualize sentiment distributions, time-series trends, product comparisons, and aspect-level feedback.
- Protect AI API credentials strictly in backend environment variables.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, Vite 6, Custom CSS Design System, Recharts, Lucide React |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, Pandas, Uvicorn |
| **Database** | SQLite (WAL mode, indexed tables) |
| **Generative AI** | Configurable provider abstraction (`google-genai` Gemini Interactions API, `anthropic`, `openai`) |
| **Testing** | Pytest, Pytest-Asyncio, FastAPI TestClient |
| **Deployment** | Frontend: Vercel / Netlify · Backend: Render (`render.yaml`) |

---

## 3. System Architecture & Workflow

```text
React + Vite Dashboard  ──(HTTPS / JSON / Multipart CSV)──▶  FastAPI Routes (/api/*)
                                                                    │
   ┌────────────────────────────────────────────────────────────────┤
   ▼                                                                ▼
CSV Service (Pandas)                                      Sentiment Service
• File type, size, empty row checks                       • Content-hash deduplication
• Column auto-detection & mapping                         • Chunked batch execution + backoff
                                                                    │
                                                                    ▼
                                                          Prompt Service + AI Provider
                                                          • Versioned prompt (/prompts/)
                                                          • Gemini / Anthropic / OpenAI
                                                                    │
                                                                    ▼
                                                          Validation Service (Pydantic)
                                                          • JSON extraction & repair
                                                          • Label, ID, confidence checks
                                                          • 1 structured retry on failure
                                                                    │
                                                                    ▼
                                                          SQLite DatabaseManager
                                                          • reviews & analysis_batches
                                                          • Aggregated analytics queries
```

### Application Workflow

1. **Input**: User submits a single review, multi-review text block, or `.csv` file (with preview & column confirmation).
2. **Deduplication**: Identical `(product_name, review_text)` pairs already marked `completed` in SQLite are reused unless `force_reanalyze` is enabled.
3. **Chunked Inference**: Pending reviews are formatted into the versioned prompt template (`prompts/sentiment_prompt.txt`) and sent in configurable chunks (`BATCH_CHUNK_SIZE`) with bounded concurrency and retry backoff on rate limits.
4. **Structured Validation**: Raw model output is parsed, verified against `AIBatchResponse` (labels, confidence `[0.0, 1.0]`, explanation, key phrases, aspects, exact `review_id` matching, duplicate/missing detection). Invalid output triggers one structured correction retry; persistent failures mark only affected reviews as `failed` while preserving valid items.
5. **Persistence & Analytics**: Results are saved to SQLite and immediately reflected across Overview, Explorer, Trends, and Aspect Analysis views.

---

## 4. AI Provider Integration & Prompt Engineering

### Configurable Provider Layer

Provider logic lives exclusively in `backend/services/ai_service.py`, completely separated from `backend/services/sentiment_service.py`:

- **`gemini`** (default): Uses the official `google-genai` SDK (`client.interactions.create` with `response_format={"type": "text", "mime_type": "application/json", "schema": ...}`, default model `gemini-4-hydrogen`).
- **`anthropic`**: Uses `anthropic.AsyncAnthropic` (`claude-3-5-haiku-latest` default).
- **`openai`**: Uses `openai.AsyncOpenAI` (`gpt-4o-mini` default).

Switch providers or models solely via `AI_PROVIDER` and `AI_MODEL` environment variables.

### Sentiment Classification Rules

- **Positive**: Primarily expresses satisfaction, praise, recommendation, or favorable opinions.
- **Negative**: Primarily expresses dissatisfaction, complaints, defects, disappointment, or unfavorable opinions.
- **Neutral**: Primarily factual, descriptive without emotional stance, or genuinely balanced/mixed without a dominant leaning.
- Handles **sarcasm**, **negation**, **mixed trade-offs**, **short reviews**, **typos**, **informal slang**, **emojis**, and **multilingual reviews**.
- **Confidence Disclaimer**: When provided by the model, `confidence` (`0.0`–`1.0`) is an LLM-generated subjective estimate, **not** a statistically calibrated probability, and is labeled as such in the UI and API.

### Structured JSON Schema

```json
{
  "results": [
    {
      "review_id": "rev_001",
      "sentiment": "Positive",
      "confidence": 0.92,
      "explanation": "The customer expresses clear satisfaction with build quality and reliability.",
      "key_phrases": ["solid build", "works reliably"],
      "aspects": [
        {
          "aspect": "Product Quality",
          "sentiment": "Positive"
        }
      ]
    }
  ]
}
```

### Final Prompt Template (`prompts/sentiment_prompt.txt`)

```text
# Prompt Version: 1.0.0
# Task: Product Review Sentiment & Aspect Classification

You are an expert product review sentiment analyst. Your task is to classify the overall sentiment expressed in each customer product review and extract grounded opinion evidence.

## Allowed Primary Sentiment Labels
Every review MUST receive exactly one of these three labels:
- "Positive": The review primarily expresses satisfaction, praise, recommendation, or favorable opinions.
- "Negative": The review primarily expresses dissatisfaction, complaints, defects, disappointment, or unfavorable opinions.
- "Neutral": The review is primarily factual, descriptive without emotional stance, or genuinely balanced/mixed with no dominant positive or negative leaning.

## Classification Rules
1. Evaluate the *overall communicative intent* of the review, not individual positive or negative keywords in isolation.
   - Example: "The packaging was nice, too bad the motor died in two days and support ignored me" -> Negative (do NOT classify as Positive because of "nice").
   - Example: "Not bad at all, actually exceeded my expectations" -> Positive (handle negation properly).
   - Example: "Oh great, another charger that stops working after a week 🙄" -> Negative (detect sarcasm and emoji context).
2. Handle mixed reviews by determining the dominant overall sentiment and briefly explaining the trade-off in `explanation`. Use "Neutral" only when positive and negative points are truly balanced or the review is purely factual.
3. Handle very short reviews, typos, slang, informal phrasing, emojis, and non-English reviews accurately based on the meaning expressed.
4. Ground all outputs strictly in the provided review text. NEVER invent facts, product features, or aspects not mentioned or clearly implied by the review.
5. `confidence` must be a float between 0.0 and 1.0 representing your subjective certainty in the classification (this is a model estimate, not a calibrated statistical probability).
6. `explanation` must be a concise 1-2 sentence explanation referencing the reviewer's stated experience.
7. `key_phrases` must contain 1 to 5 short verbatim or near-verbatim phrases from the review that drove the classification (for extremely short reviews, 1 phrase is sufficient).
8. `aspects` is an optional list of specific product/service aspects clearly mentioned in the review (such as "Product Quality", "Price", "Delivery", "Packaging", "Customer Service", "Performance", "Ease of Use", "Battery Life", "Design"). If no distinct aspect is mentioned, return an empty list `[]`. Do NOT fabricate aspects.

## Output Requirements (STRICT)
- Return ONLY a single valid JSON object.
- Do NOT wrap the JSON in Markdown code fences (no ```json or ```).
- Do NOT include any commentary, preamble, or trailing text outside the JSON object.
- Every input review MUST have exactly one corresponding entry in `results`, with the exact matching `review_id`.
- Do NOT duplicate or omit any `review_id`.

## Required JSON Schema
{
  "results": [
    {
      "review_id": "<exact review_id from input>",
      "sentiment": "Positive | Negative | Neutral",
      "confidence": 0.0,
      "explanation": "<1-2 concise sentences grounded in the review>",
      "key_phrases": ["<phrase 1>", "<phrase 2>"],
      "aspects": [
        {
          "aspect": "<aspect name>",
          "sentiment": "Positive | Negative | Neutral"
        }
      ]
    }
  ]
}

## Reviews to Analyze
{reviews_payload}
```

---

## 5. Backend API Endpoints

Interactive Swagger UI is served at `/docs` (ReDoc at `/redoc`).

### System & Configuration
- `GET /api/health` — Liveness, SQLite connectivity, and safe AI readiness status.
- `GET /api/status` — Detailed backend status and stored review counts.
- `GET /api/config` — Non-sensitive runtime configuration (never exposes API keys).

### Sentiment Analysis
- `POST /api/analyze/single` — Analyze one review (`product_name`, optional `product_category`, `review_text`, `force_reanalyze`).
- `POST /api/analyze/batch` — Analyze up to `MAX_BATCH_REVIEWS` reviews in chunked batches.
- `POST /api/analyze/csv/preview` — Validate CSV file, auto-detect columns, skip empty rows, and return preview rows.
- `POST /api/analyze/csv` — Process a validated CSV upload through the AI classification pipeline.
- `POST /api/analyze/retry/{review_id}` — Retry classification for an existing/failed review.
- `GET /api/batches` — List historical batch and CSV processing runs.

### Review History
- `GET /api/reviews` — List reviews with `sentiment`, `product_name`, `status`, `search`, `date_from`, `date_to`, `sort_by`, `sort_order`, `limit`, and `offset`.
- `GET /api/reviews/{review_id}` — Fetch full inspection details for one review.
- `DELETE /api/reviews/{review_id}` — Delete a persisted review record.
- `GET /api/products` — List distinct product names in SQLite.

### Analytics
- `GET /api/analytics/summary` — Total, completed, failed, Positive/Negative/Neutral counts & percentages, average confidence, latest timestamp.
- `GET /api/analytics/trends` — Daily sentiment volume and breakdown over time.
- `GET /api/analytics/products` — Product-wise sentiment counts and positive rate.
- `GET /api/analytics/aspects` — Aspect-level sentiment stats aggregated solely from validated AI outputs.

---

## 6. Database Structure (SQLite)

Initialized automatically in `backend/database/db.py` with WAL mode and indexes on `content_hash`, `sentiment`, `product_name`, `status`, `analyzed_at`, `created_at`, and `batch_id`:

- **`reviews`**: `review_id`, `content_hash`, `product_name`, `product_category`, `review_text`, `sentiment`, `confidence`, `explanation`, `key_phrases_json`, `aspects_json`, `status`, `error_details`, `ai_provider`, `ai_model`, `prompt_version`, `batch_id`, `source_type`, `created_at`, `analyzed_at`.
- **`analysis_batches`**: `batch_id`, `source_type`, `filename`, `total_submitted`, `success_count`, `failed_count`, `deduplicated_count`, `status`, `ai_provider`, `ai_model`, `prompt_version`, `error_summary`, `created_at`, `completed_at`.

API keys are never stored in SQLite.

---

## 7. Dashboard Features & CSV Upload Instructions

### Dashboard Sections
1. **Overview**: KPI strip, sentiment distribution donut + horizontal bars, trend timeline, product comparison, aspect summary, and recent classifications.
2. **Analyze Reviews**: Single-review submission with quick test examples, inline validation, loading state, and full structured result display.
3. **Bulk Analysis**: Multi-review text input (`---` or blank-line separated) and CSV upload with column mapping, empty-row filtering, preview confirmation, and partial-failure reporting.
4. **Review Explorer**: Searchable, filterable (sentiment, product, status), sortable table with native `<dialog>` detail inspection and retry/delete actions.
5. **Sentiment Analytics**: Product & date-range scoped distribution, daily trends, Positive vs Negative polarity contrast, and product comparison.
6. **Aspect Analysis**: Aspect sentiment chart and metrics table aggregated strictly from validated model outputs.
7. **Analysis History**: Persistent batch/CSV job logs and chronological review history.
8. **Settings**: Read-only safe backend, provider, model, credential-readiness, and limit diagnostics.

### CSV Upload Instructions
- Sample file included at `data/sample_reviews.csv`.
- Upload any `.csv` file (up to `MAX_CSV_SIZE_MB`, default 5 MB; up to `MAX_BATCH_REVIEWS`, default 100 valid rows).
- Recommended headers: `product_name`, `product_category` (optional), `review_text` (or `review`, `comment`, `feedback`, `text`).
- Empty rows are automatically skipped; you can adjust detected column mappings in the preview panel before confirming AI processing.

---

## 8. Error Handling & API Security

- **Input validation**: Empty/whitespace reviews, oversized text, invalid file extensions, empty CSVs, missing review columns, and oversized batches return structured `422` / `413` responses.
- **AI failures**: Invalid keys (`401`), rate limits (`429` with exponential backoff), timeouts (`504`), provider outages (`503`), and malformed JSON (repaired or retried once, otherwise marked `failed` without fabricating data).
- **Secrets protection**: `.env` is gitignored; API keys stay exclusively in backend environment variables; `/api/config` returns only boolean readiness (`ai_configured`).
- **CORS & Rate Limiting**: Strict `CORS_ORIGINS` allowlist and sliding-window rate limiter on `/api/analyze/*`.

---

## 9. Local Setup & Running

### 1. Configure Environment Variables

```bash
cd ProductSentimentDashboard
cp .env.example .env
```

Edit `.env` and set your chosen provider and API key:
- For **Gemini** (default): set `AI_PROVIDER=gemini`, `AI_MODEL=gemini-4-hydrogen`, and `GEMINI_API_KEY=...`
- For **Anthropic**: set `AI_PROVIDER=anthropic`, `AI_MODEL=claude-3-5-haiku-latest`, and `ANTHROPIC_API_KEY=...`
- For **OpenAI**: set `AI_PROVIDER=openai`, `AI_MODEL=gpt-4o-mini`, and `OPENAI_API_KEY=...`

### 2. Install & Start Backend (FastAPI)

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Backend Swagger docs: `http://127.0.0.1:8000/docs`  
Backend health check: `http://127.0.0.1:8000/api/health`

### 3. Install & Start Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Frontend URL: `http://localhost:5173` (Vite proxies `/api` requests to `http://127.0.0.1:8000`).

---

## 10. Running Automated Tests

```bash
cd ProductSentimentDashboard
python -m pytest -v
```

Test suites cover:
- `tests/test_validation.py`: Prompt rendering, valid JSON, controlled fence/comma repair, malformed JSON, unsupported/missing labels, out-of-range confidence, missing/duplicate `review_id`s.
- `tests/test_sentiment.py`: Diverse review sentiments, deduplication, JSON retry + failure marking, partial batch failure preservation, retry recovery, rate-limit backoff, timeout handling.
- `tests/test_database.py`: SQLite persistence across restarts, search/filtering, and analytics aggregations.
- `tests/test_api.py`: FastAPI endpoints, CSV preview/upload/validation errors, provider HTTP error mappings, and secret isolation.

---

## 11. Public Deployment Instructions

> Note: Public hosting account tokens (`RENDER_API_KEY`, `VERCEL_TOKEN`, `NETLIFY_AUTH_TOKEN`) were not present in the local build environment, so live cloud deployment was not executed automatically. Complete deployment configurations (`render.yaml`, `frontend/vercel.json`, `frontend/netlify.toml`) are included below.

### Backend Deployment (Render)

1. Push `ProductSentimentDashboard/` to a GitHub repository.
2. In Render, choose **New + -> Blueprint** (or **Web Service**) pointing to the repo (`render.yaml` is preconfigured):
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/api/health`
3. Set environment variables in Render Dashboard:
   - `APP_ENV=production`
   - `AI_PROVIDER=gemini` (or `anthropic` / `openai`)
   - `AI_MODEL=gemini-4-hydrogen`
   - `GEMINI_API_KEY=<your-key>` (Secret)
   - `CORS_ORIGINS=https://your-frontend-domain.vercel.app`
4. **Storage Limitation Note**: Render's Free tier uses an ephemeral filesystem, meaning SQLite data in `./data/sentiment_reviews.db` resets whenever the service restarts or redeploys. For persistent production storage on Render, attach a Render Persistent Disk mounted at `/opt/render/project/src/data` (available on paid Starter+ plans) or point `DATABASE_PATH` to the mounted disk path.

### Frontend Deployment (Vercel or Netlify)

1. Import the repository into **Vercel** or **Netlify** with **Root Directory** set to `frontend`.
2. Build settings (also configured in `frontend/vercel.json` and `frontend/netlify.toml`):
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Set the production environment variable:
   - `VITE_API_BASE_URL=https://your-backend-service.onrender.com`
4. Deploy, then copy the live frontend URL into `CORS_ORIGINS` on Render and verify:
   - `GET https://<backend>/api/health` returns `{"status":"healthy","ai_configured":true,...}`
   - Submitting a review in the live UI classifies via the AI API and updates Overview charts.

---

## 12. Known Limitations

- **Ephemeral SQLite on Free Hosting**: Without a persistent disk mount, free container hosts wipe local `.db` files on redeploy/sleep.
- **In-Memory Rate Limiter**: The per-IP sliding-window limiter resets on server restart and is scoped per worker process.
- **Uncalibrated Confidence**: LLM-returned `confidence` values are subjective model estimates, not statistically calibrated probabilities.
- **Synchronous Batch Latency**: Very large CSVs (up to 100 rows) execute in bounded concurrent chunks over a single HTTP request; scaling beyond ~200 rows should introduce a background job queue.
