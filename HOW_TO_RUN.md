# 🚀 UPSC RAG — Standalone API Execution Guide

This application runs as a **pure standalone FastAPI REST + SSE API** (`app/main.py`) on port `8000` so external web, mobile, automation, or backend apps can connect directly.

*(The legacy `frontend/` and `admin_page/` folders remain in the repository for reference, but are no longer bundled into FastAPI or Docker.)*

---

## 🛠️ Prerequisites

1. **Docker** (for Qdrant Vector Database on port `6333`)
2. **Python** (v3.10 or higher)
3. **PostgreSQL** *(Optional)*: If PostgreSQL is unavailable, the API automatically falls back to local SQLite (`data/upsc_rag.db`).

---

## ⚙️ Environment Configuration (`.env`)

Copy `.env.example` to `.env` and configure your keys:

```env
# ── Standalone API Auth & CORS ──
# Optional comma-separated API keys. Leave empty to disable auth locally.
API_KEYS=your_app_key_1,your_app_key_2

# Allowed origins for browser-based apps ("*" or comma-separated URLs)
CORS_ORIGINS=*
CORS_ALLOW_CREDENTIALS=false

# Lifecycle toggles
PRELOAD_MODELS=true
ENABLE_NEWS_SCHEDULER=true

# ── Core LLM Providers ──
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b

# ── Qdrant Vector Database ──
QDRANT_HOST=localhost
QDRANT_PORT=6333

# ── Relational Database (Optional — falls back to SQLite) ──
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/upsc_rag

# ── News Search Engine API Keys (Optional) ──
TAVILY_API_KEY=your_tavily_api_key_here
SERPER_API_KEY=your_serper_api_key_here
```

---

## 💻 Running the Standalone API

### Option 1: Manual Python / Uvicorn (Windows / Linux / macOS)

1. **Start Qdrant container**:
   ```bash
   docker start qdrant_db
   ```
   *(First time: `docker run -d --name qdrant_db -p 6333:6333 -p 6334:6334 -v qdrant_storage:/qdrant/storage qdrant/qdrant:latest`)*

2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Start the Standalone API Server**:
   ```bash
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

4. **Verify endpoints**:
   - **Service Discovery (JSON)**: `http://localhost:8000/`
   - **Swagger API Docs**: `http://localhost:8000/docs`
   - **ReDoc API Docs**: `http://localhost:8000/redoc`
   - **OpenAPI Spec**: `http://localhost:8000/openapi.json`
   - **Liveness Check**: `http://localhost:8000/health`
   - **Readiness Check (DB + Qdrant)**: `http://localhost:8000/health/ready`

---

### Option 2: 1-Click Launch Scripts

- **Windows**: `.\start_dev.bat`
- **Linux / macOS**: `./start_dev.sh`

---

### Option 3: Docker Compose (API + Qdrant)

```bash
docker compose up -d --build
```
- API Base: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Stop containers: `docker compose down`

---

## 🔌 Connecting External Apps

When `API_KEYS` is set in `.env`, send the key in **either** header on `/api/*` requests:

- `X-API-Key: your_app_key_1`
- `Authorization: Bearer your_app_key_1`

### Example: `curl`

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_app_key_1" \
  -d '{
    "query": "What is cultural ecology?",
    "mode": "prelims",
    "session_id": "mobile-app-user-42"
  }'
```

### Example: Python (`requests`)

```python
import requests

resp = requests.post(
    "http://localhost:8000/api/v1/query",
    headers={"X-API-Key": "your_app_key_1"},
    json={
        "query": "Explain the Non-Cooperation Movement",
        "mode": "mains",
        "session_id": "web-client-1",
    },
    timeout=60,
)
print(resp.json()["answer"])
```

### Example: JavaScript (`fetch`)

```javascript
const res = await fetch("http://localhost:8000/api/v1/query", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer your_app_key_1",
  },
  body: JSON.stringify({
    query: "What are today's UPSC current affairs highlights?",
    mode: "current_affairs",
    sub_mode: "summary",
  }),
});
const data = await res.json();
```

---

## 🧪 Testing & Smoke Check

```bash
# Run automated pytest suite
pytest tests/ -v

# Smoke test a running API instance
python scripts/test_api_client.py --query "What is cultural ecology?"
```
