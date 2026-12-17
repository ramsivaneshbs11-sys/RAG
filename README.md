# 📚 UPSC RAG — Standalone API Platform

A production-ready **standalone FastAPI REST & SSE API** for **UPSC Civil Services Examination (CSE)** AI applications. Connect any web app, mobile app, chatbot, or workflow tool (Postman, n8n, Zapier, custom backends) via JSON/SSE endpoints, optional API key authentication, configurable CORS, and OpenAPI 3.1.0 docs.

*(Note: Legacy UI files in `frontend/` and `admin_page/` are retained in the repository for reference, while FastAPI and Docker run purely as a standalone API service.)*

---

## 🏛️ Standalone API Architecture

```
            External Apps (Web / Mobile / Postman / Scripts / Backends)
                                       │
                      REST (JSON) / SSE Streaming + CORS
                         Optional X-API-Key / Bearer Auth
                                       ▼
                     ┌───────────────────────────────────┐
                     │    FastAPI Standalone Service     │
                     │           (app/main.py)           │
                     └─────────────────┬─────────────────┘
                                       │
       ┌───────────────┬───────────────┼───────────────┬───────────────┐
       ▼               ▼               ▼               ▼               ▼
  RAG Query       Ingestion       Sessions        Daily News      Practice & Eval
  & SSE Stream    (v1 Docling     (History        (Scraper +      (MCQ, Mains
                   v2 Gemini)      CRUD)           Briefings)      & RAGAS Suite)
       │               │               │               │               │
       └───────────────┴───────────────┴───────────────┴───────────────┘
                                       ▼
       ┌───────────────────────────────────────────────────────────────┐
       │                     Storage & Model Tier                      │
       │  • Vector DB : Qdrant (Built-in + Dynamic Classifications)    │
       │  • Database  : PostgreSQL with automatic SQLite fallback      │
       │  • Caches    : SQLite response cache + article scrape cache   │
       │  • Embeddings: BAAI/bge-base-en-v1.5 (768-dim)                │
       │  • Reranker  : Fast score-fusion / optional MiniLM cross-enc  │
       │  • LLMs      : Groq + Gemini fallback chain                   │
       └───────────────────────────────────────────────────────────────┘
```

---

## ✨ Key Features

1. **Grounded RAG Q&A (`POST /api/v1/query` & `POST /api/v1/query/stream`)**
   - Pre-RAG intent router for instant greeting/casual handling (`DIRECT_RESPONSE`).
   - Mode-specific prompting for `prelims`, `mains`, and `current_affairs` (`summary`, `mcq`, `explain`, `mains`).
   - Anti-hallucination score gating, context-only constraints, and structured `rich_citations` (document name, pages, URL, snippet).
   - Real-time Server-Sent Events (SSE) progress and result streaming.
2. **Conversation Session Management (`/api/v1/sessions`)**
   - Multi-turn conversation memory via `session_id` on queries, plus endpoints to list sessions, fetch message history, and clear sessions.
3. **Dual PDF Ingestion & Dynamic Classifications (`/api/v1/documents`, `/api/v2/documents`, `/api/v1/classifications`)**
   - `v1`: Docling layout-aware parser for digital PDFs.
   - `v2`: Gemini multimodal VLM extraction for scanned/handwritten PDFs.
   - Single-document status lookup, bulk/single failed-document retry, full 4-layer deletion, and dynamic subject creation with custom Qdrant collections.
4. **Automated Daily Current Affairs (`/api/v1/daily-news`)**
   - 6-slot APScheduler sync (The Hindu + PIB) indexing to Qdrant (`current_affairs_collection`) and `data/daily_news.json` (toggleable via `ENABLE_NEWS_SCHEDULER`).
5. **UPSC MCQ Practice & Mains Answer Evaluator (`/api/v1/mcq/*`, `/api/v1/mains/evaluate`)**
   - Generate Prelims-style MCQs (Assertion-Reason, Match-Pairs, Multi-Statement, Direct) from topics or uploaded PDFs, plus quiz performance analysis.
   - Grade UPSC Mains answers (10/15 marks) with rubric breakdown, strengths, critical gaps, value-adds, and model answer generation.
6. **RAGAS Automated Evaluation Suite (`app/evaluation/ragas_evaluator.py`, `/api/v1/admin/benchmark/*`)**
   - Measures Faithfulness, Answer Relevance, Context Precision, Context Recall, Intent Accuracy, and Latency via API or CLI (`scripts/run_ragas_benchmark.py`).
7. **External App Security & Discovery**
   - Optional API Key authentication (`API_KEYS` in `.env`) supporting `X-API-Key` and `Authorization: Bearer`.
   - Configurable CORS (`CORS_ORIGINS`, `CORS_ALLOW_CREDENTIALS`).
   - Service discovery (`GET /`), liveness (`GET /health`), readiness (`GET /health/ready`), and OpenAPI 3.1.0 schema (`/openapi.json`, `/docs`, `/redoc`).

---

## ⚡ Quick Start

### 1. Start Qdrant Vector Database
```bash
docker run -d --name qdrant_db -p 6333:6333 -p 6334:6334 -v qdrant_storage:/qdrant/storage qdrant/qdrant:latest
```
*(Or `docker start qdrant_db` if the container already exists.)*

### 2. Configure Environment & Install Dependencies
```bash
pip install -r requirements.txt
cp .env.example .env
```
Update `.env` with your `GEMINI_API_KEY`, `GROQ_API_KEY`, and optionally set `API_KEYS` for authentication.

### 3. Run the Standalone API
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Or launch with Docker Compose (API + Qdrant):
```bash
docker compose up -d --build
```
Or use the helper launch scripts:
- **Windows:** `.\start_dev.bat`
- **Linux / macOS:** `./start_dev.sh`

See [HOW_TO_RUN.md](HOW_TO_RUN.md) for detailed environment variable descriptions and runtime options.

---

## 🔌 Connecting External Applications

- **Base URL:** `http://localhost:8000` *(or `http://<your-server-ip>:8000` on LAN/cloud)*
- **Authentication:** Optional. If `API_KEYS` is empty in `.env`, all endpoints are open. When `API_KEYS` is set, include either header on `/api/*` requests:
  - `X-API-Key: <your-key>`
  - `Authorization: Bearer <your-key>`
- **Postman / Insomnia / SDK Generators:** Import `http://localhost:8000/openapi.json` once while the server is running to load all paths, schemas, and auth definitions automatically.

### Example: Python (`requests`)
```python
import requests

resp = requests.post(
    "http://localhost:8000/api/v1/query",
    headers={"X-API-Key": "your-key"},  # omit if API_KEYS is empty
    json={
        "query": "What is cultural ecology?",
        "mode": "prelims",
        "session_id": "user-1",
    },
    timeout=60,
)
data = resp.json()
print(data["answer"])
```

### Example: JavaScript (`fetch`)
```javascript
const res = await fetch("http://localhost:8000/api/v1/query", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    // "X-API-Key": "your-key", // uncomment if API_KEYS is set in .env
  },
  body: JSON.stringify({
    query: "Explain the Non-Cooperation Movement",
    mode: "mains",
    session_id: "web-user-1",
  }),
});
const data = await res.json();
```

---

## 🚀 API Endpoints Reference

| Category | Method | Endpoint | Description |
|:---|:---|:---|:---|
| **Discovery** | `GET` | `/` | Standalone API metadata and endpoint directory |
| **System** | `GET` | `/health` | Fast liveness check |
| **System** | `GET` | `/health/ready` | Deep readiness check (DB, Qdrant, LLM config) |
| **Query** | `POST` | `/api/v1/query` | Grounded RAG Q&A with citations & session memory |
| **Query** | `POST` | `/api/v1/query/stream` | Server-Sent Events (SSE) streaming RAG pipeline |
| **Sessions** | `GET` | `/api/v1/sessions` | List active conversation sessions |
| **Sessions** | `GET` | `/api/v1/sessions/{session_id}` | Get chronological messages for a session |
| **Sessions** | `DELETE` | `/api/v1/sessions/{session_id}` | Clear conversation history for a session |
| **Documents (v1)** | `POST` | `/api/v1/documents` | Upload & index PDFs using Docling |
| **Documents (v1)** | `POST` | `/api/v1/documents/folder` | Batch-ingest PDFs from a server folder |
| **Documents (v2)** | `POST` | `/api/v2/documents` | Upload & index scanned PDFs using Gemini VLM |
| **Documents (v2)** | `POST` | `/api/v2/documents/folder` | Batch-ingest scanned PDFs from a server folder |
| **Documents** | `GET` | `/api/v1/documents` | List indexed documents (filterable by class/status) |
| **Documents** | `GET` | `/api/v1/documents/{document_id}` | Get metadata & ingestion status for one document |
| **Documents** | `POST` | `/api/v1/documents/retry-failed` | Retry all failed ingestions |
| **Documents** | `POST` | `/api/v1/documents/{document_id}/retry` | Retry a single failed document |
| **Documents** | `DELETE` | `/api/v1/documents/{document_id}` | Purge document vectors, DB record & files |
| **Subjects** | `GET` | `/api/v1/classifications` | List dynamic classifications |
| **Subjects** | `GET` | `/api/v1/classifications/{name}` | Get details for one dynamic classification |
| **Subjects** | `POST` | `/api/v1/classifications` | Register a new subject & Qdrant collection |
| **Subjects** | `DELETE` | `/api/v1/classifications/{name}` | Delete a dynamic classification & drop collection |
| **Daily News** | `GET` | `/api/v1/daily-news` | Fetch curated daily current affairs articles |
| **Daily News** | `GET` | `/api/v1/daily-news/day/{date}` | Full daily briefing for a specific date (`YYYY-MM-DD`) |
| **Daily News** | `GET` | `/api/v1/daily-news/dates` | Available news dates |
| **Daily News** | `GET` | `/api/v1/daily-news/important` | Today's high-priority articles |
| **Daily News** | `GET` | `/api/v1/daily-news/article/{article_id}` | Fetch a single news article by ID |
| **Daily News** | `GET` | `/api/v1/daily-news/analysis/{date}` | Fetch day analysis for a date |
| **Daily News** | `GET` | `/api/v1/daily-news/stats` | Daily news article statistics |
| **Daily News** | `POST` | `/api/v1/daily-news/run-pipeline` | Trigger daily news sync manually |
| **Daily News** | `DELETE` | `/api/v1/daily-news/cleanup` | Remove expired news data |
| **MCQ** | `POST` | `/api/v1/mcq/upload-pdf` | Extract text from PDF for MCQ generation |
| **MCQ** | `POST` | `/api/v1/mcq/generate` | Generate UPSC Prelims MCQs from topic or PDF |
| **MCQ** | `POST` | `/api/v1/mcq/analyze-performance` | Analyze quiz accuracy & revision areas |
| **Mains** | `POST` | `/api/v1/mains/evaluate` | Evaluate Mains answers against UPSC rubrics |
| **Admin** | `GET` | `/api/v1/admin/storage/stats` | Qdrant vector counts, DB records & cache file sizes |
| **Admin** | `GET` | `/api/v1/admin/cache/stats` | Response & article cache telemetry |
| **Admin** | `DELETE` | `/api/v1/admin/cache/response` | Clear SQLite response cache |
| **Admin** | `DELETE` | `/api/v1/admin/cache/articles` | Clear scraped article cache |
| **Admin** | `DELETE` | `/api/v1/admin/cache/all` | Purge response and article caches |
| **Admin** | `GET` | `/api/v1/admin/benchmark/latest` | Latest RAGAS benchmark scorecard |
| **Admin** | `POST` | `/api/v1/admin/benchmark/run` | Execute RAGAS benchmark suite |

---

## 📁 Repository Structure

```
.
├── app/
│   ├── main.py                     # Standalone FastAPI entry point (CORS, auth, lifespan, health)
│   ├── api/routes/                 # REST & SSE route handlers
│   ├── core/                       # Config & optional API key authentication
│   ├── database/                   # SQLAlchemy models, PostgreSQL + SQLite fallback
│   ├── evaluation/                 # RAGAS benchmark evaluator
│   ├── retrieval/                  # Intent router, classifier, search, reranker, generator, caches
│   └── services/                   # Embeddings, Qdrant, ingestion & news scraper services
├── extraction/                     # PDF validation, Docling & Gemini extractors
├── preprocessing/                  # Cleaning & layout-aware chunking
├── pipeline/                       # Daily news scraper & scheduler scripts
├── scripts/                        # Benchmark, batch ingestion & API smoke client scripts
├── tests/                          # Automated pytest unit & API integration tests
├── frontend/ & admin_page/         # Legacy UI sources (excluded from Docker & FastAPI runtime)
├── Dockerfile                      # Pure Python standalone API image
├── docker-compose.yml              # Qdrant + Standalone API orchestration
├── HOW_TO_RUN.md                   # Execution & client integration guide
└── README.md                       # Project documentation
```

---

## 🛠️ CLI Utilities & Benchmarking

| Task | Command |
|:---|:---|
| **Run RAGAS Benchmark Suite** | `python scripts/run_ragas_benchmark.py --sample 5` (or `--all`) |
| **Smoke Test Running API** | `python scripts/test_api_client.py --query "What is cultural ecology?"` |
| **Batch Ingest Scanned Books** | `python scripts/run_scanned_ingestion.py` |
| **Ingest Preprocessed Chunks** | `python scripts/ingest_to_qdrant.py` |
| **Trigger Daily News Scraper** | `python pipeline/daily_news_scraper.py` |

---

## 🧪 Testing

```bash
.\venv\Scripts\python.exe -m pytest tests/test_standalone_api.py -v
```

Run the full test suite:
```bash
.\venv\Scripts\python.exe -m pytest tests/ -v
```
