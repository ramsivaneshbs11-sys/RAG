# ═══════════════════════════════════════════════════════════════════════════════
# Standalone UPSC RAG API — Python / FastAPI Production Image
#   Pure backend API service (no Node.js / frontend build step).
# ═══════════════════════════════════════════════════════════════════════════════
FROM python:3.11-slim AS backend

# System packages needed by heavy ML & PDF deps (Docling, sentence-transformers, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        g++ \
        libgomp1 \
        libpq-dev \
        poppler-utils \
        tesseract-ocr \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python dependencies ────────────────────────────────────────────────────────
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# ── Application source code ───────────────────────────────────────────────────
COPY . .

# ── Runtime environment ───────────────────────────────────────────────────────
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HUB_DISABLE_SYMLINKS=1 \
    PORT=8000

EXPOSE 8000

# ── Healthcheck so Docker / ECS / ALB knows when the API is ready ─────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# ── Start standalone API server (single worker keeps SQLite & APScheduler safe) ─
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
