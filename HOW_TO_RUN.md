# 🚀 UPSC RAG Learning Assistant — Execution Guide

This document provides complete instructions on how to run the application across **Linux**, **Windows**, and **Docker** environments.

---

## 💡 How It Works Under The Hood (Unified Backend Mode)

**When you run only the backend, the entire application (Frontend + Backend) runs together on port `8000`!**

* The React frontend is compiled into `frontend/dist/`.
* FastAPI (`app/main.py`) directly mounts `frontend/dist/assets/` and features an SPA catch-all route (`/{full_path:path}`) serving `index.html` for all client-side routes (`/home`, `/chat`, `/news`, `/admin`, etc.).
* **Result**: You do **not** need Node.js, `npm install`, or a separate frontend server in normal usage or production. Starting FastAPI on port `8000` gives you both the full glassmorphic web UI and all API endpoints at [http://localhost:8000](http://localhost:8000).

---

## 🛠️ Prerequisites

1. **Docker** (Required for Qdrant Vector Database)
   * Runs `qdrant_db` on port `6333`.
2. **Python** (v3.10 or higher)
3. **Node.js** (v18+) *(Only needed if you modify React code in `frontend/src/` and need to rebuild)*
4. **PostgreSQL** *(Optional)*: If PostgreSQL is not running, the application **automatically falls back to a local SQLite database** (`data/upsc_rag.db`) with zero configuration!

---

## 🐧 Running on Linux / macOS

### Option 1: 1-Click Interactive Script (Recommended)
We provide an automated script that handles Qdrant checking, port cleanup, and startup options:

```bash
chmod +x start_dev.sh
./start_dev.sh
```
* Select `[1]` to launch the **Unified Backend Mode** (serves full UI + API on `http://localhost:8000`).
* Select `[2]` if you are actively editing React files and want Vite Hot Reload on `http://localhost:5173`.
* Select `[3]` to rebuild the frontend with `npm run build` and launch on `http://localhost:8000`.
* Select `[4]` to launch everything with Docker Compose.

---

### Option 2: Manual Terminal (Run Backend Only) ⭐
To run directly without scripts:

1. **Start Qdrant container**:
   ```bash
   docker start qdrant_db
   ```
   *(If not created yet: `docker run -d --name qdrant_db -p 6333:6333 -p 6334:6334 -v qdrant_storage:/qdrant/storage qdrant/qdrant:latest`)*

2. **Activate your Python environment and install dependencies**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Start the Unified Backend Server**:
   ```bash
   python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

4. **Open in browser**:
   * **Full Web Application & Chat**: [http://localhost:8000](http://localhost:8000)
   * **Swagger API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
   * **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)

---

### Option 3: Full Docker Deployment
Run everything (FastAPI + Pre-built UI + Qdrant) in isolated containers:

```bash
docker compose up -d --build
```
* Access the app at: [http://localhost:8000](http://localhost:8000)
* Stop containers: `docker compose down`

---

## 💻 Running on Windows

### Option 1: 1-Click Batch Script
In the project root, simply double-click or run:
```powershell
.\start_dev.bat
```
* Press `ENTER` for Dev Mode (Backend on `:8000` + Vite on `:5173` with Hot Reload).
* Press `P` for Production Mode (Builds frontend and serves everything unified on `:8000`).

---

### Option 2: Manual Backend Only (PowerShell / Command Prompt)
1. Start Qdrant:
   ```powershell
   docker start qdrant_db
   ```
2. Start FastAPI:
   ```powershell
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
3. Open [http://localhost:8000](http://localhost:8000) in your browser.

---

## 🎨 If You Edit Frontend Code (`frontend/src/`)

If you modify React components or styles in `frontend/src/`:

* **To update the unified backend UI**:
  ```bash
  cd frontend
  npm run build
  cd ..
  ```
  The newly built bundle in `frontend/dist/` will be immediately served by FastAPI on port `8000`!

* **For real-time development (Hot Module Reloading - HMR)**:
  Run backend and frontend concurrently:
  * **Terminal 1 (Backend)**: `uvicorn app.main:app --reload --port 8000`
  * **Terminal 2 (Frontend)**: `cd frontend && npm run dev` (Access at `http://localhost:5173`)

---

## ⚙️ Environment Configuration (`.env`)

Ensure your `.env` file in the root directory contains the necessary API keys:

```env
# ── Core LLM Providers ──
# Gemini 3.8 Flash API key (Required for primary mentor answers & scanned VLM ingestion)
# https://aistudio.google.com/app/apikey
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash

# Groq API key (Fast query intent routing & alternative generation)
# https://console.groq.com/keys
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-specdec

# ── Qdrant Vector Database ──
QDRANT_HOST=localhost
QDRANT_PORT=6333

# ── Relational Database (Optional - defaults to SQLite fallback if unavailable) ──
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/upsc_rag

# ── News Search Engine API Keys (Optional) ──
TAVILY_API_KEY=your_tavily_api_key_here
SERPER_API_KEY=your_serper_api_key_here
```

---

## 🔧 Useful Commands & Shortcuts

| Action | Command (Linux / macOS) | Command (Windows) |
|:---|:---|:---|
| **Run Unified App (UI + API)** | `python3 -m uvicorn app.main:app --port 8000 --reload` | `python -m uvicorn app.main:app --port 8000 --reload` |
| **Rebuild Frontend Bundle** | `cd frontend && npm run build` | `cd frontend && npm run build` |
| **Check Qdrant Dashboard** | [http://localhost:6333/dashboard](http://localhost:6333/dashboard) | [http://localhost:6333/dashboard](http://localhost:6333/dashboard) |
| **Extract a Scanned PDF via Gemini** | `python3 scripts/gemini_batch_extract.py "book.pdf"` | `python scripts/gemini_batch_extract.py "book.pdf"` |
| **Batch Ingest Scanned Books** | `python3 scripts/run_scanned_ingestion.py` | `python scripts/run_scanned_ingestion.py` |
| **Run Test Suite** | `pytest tests/ -v` | `pytest tests/ -v` |
| **Trigger Daily News Scraper** | `python3 pipeline/daily_news_scraper.py` | `python pipeline/daily_news_scraper.py` |

---

## ❓ Troubleshooting

- **Port 8000 is already in use**:
  * **Linux**: `fuser -k 8000/tcp` or `kill -9 $(lsof -t -i:8000)`
  * **Windows**: `netstat -ano | findstr :8000` then `taskkill /PID <PID> /F` (or run `.\start_dev.bat`)
- **UI shows "React UI not built yet" (503)**:
  * Run `cd frontend && npm install && npm run build` to compile the frontend assets into `frontend/dist`.
- **Qdrant Connection Refused**:
  * Ensure Docker is running, then run `docker start qdrant_db`.
- **PostgreSQL Connection Failed**:
  * No action required! The application automatically catches connection failures and uses local SQLite (`data/upsc_rag.db`) seamlessly.
- **"Answer generation temporarily unavailable"**:
  * Check that `GEMINI_API_KEY` is present and valid in your `.env` file.
