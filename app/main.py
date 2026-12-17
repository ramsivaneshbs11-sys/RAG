"""
app/main.py
────────────
Standalone FastAPI REST & SSE application entry point.

Start server:
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Interactive docs:
    http://localhost:8000/docs
    http://localhost:8000/redoc
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
import logging
import os
from pathlib import Path
import sys

# ── Ensure workspace root is on sys.path ───────────────────────────────────
_WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(_WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(_WORKSPACE_ROOT))

# Disable HuggingFace symlinks on Windows (required for Docling models)
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
import sqlalchemy as sa

from app.core.auth import is_auth_enabled, verify_api_key
from app.core.config import (
    API_TITLE,
    API_VERSION,
    CORS_ALLOW_CREDENTIALS,
    CORS_ORIGINS,
    ENABLE_NEWS_SCHEDULER,
    GEMINI_API_KEY,
    GROQ_API_KEY,
    PRELOAD_MODELS,
    QDRANT_HOST,
    QDRANT_PORT,
    RESPONSE_CACHE_ENABLED,
    RESPONSE_CACHE_MAXSIZE,
    RESPONSE_CACHE_SQLITE_PATH,
    RESPONSE_CACHE_TTL_SECONDS,
)
from app.database import classification_models  # noqa: F401 — registers Classification table with Base
from app.database.session import Base, engine
from app.api.routes import admin as admin_route
from app.api.routes import classifications as classification_route
from app.api.routes import documents
from app.api.routes import extract_page as extract_page_v2
from app.api.routes import mains_evaluator as mains_route
from app.api.routes import mcq as mcq_route
from app.api.routes import news as news_route
from app.api.routes import query as query_route
from app.api.routes import query_stream as query_stream_route
from app.api.routes import sessions as sessions_route
from app.services.qdrant_service import ensure_collections, get_qdrant_client

# ── Logging ───────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan: tables + Qdrant + models + cache + optional scheduler ───────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up standalone UPSC RAG API — creating database tables if needed …")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready ✓")

    logger.info("Verifying Qdrant collections …")
    ensure_collections()

    if PRELOAD_MODELS:
        logger.info("Pre-loading cross-encoder reranker …")
        from app.retrieval.reranker import preload_reranker
        preload_reranker()

        logger.info("Pre-loading BGE embedding model …")
        from app.services.embedding_service import _get_model as preload_embedding
        preload_embedding()
    else:
        logger.info("PRELOAD_MODELS=false — skipping eager model loading.")

    # ── Initialise response cache ─────────────────────────────────────────
    from app.retrieval.response_cache import init_cache as init_response_cache
    init_response_cache(
        db_path=RESPONSE_CACHE_SQLITE_PATH,
        ttl_seconds=RESPONSE_CACHE_TTL_SECONDS,
        max_entries=RESPONSE_CACHE_MAXSIZE,
        enabled=RESPONSE_CACHE_ENABLED,
    )
    logger.info(
        f"Response cache ready ✔ "
        f"(enabled={RESPONSE_CACHE_ENABLED}, ttl={RESPONSE_CACHE_TTL_SECONDS}s)"
    )

    scheduler = None
    catchup_task = None

    if ENABLE_NEWS_SCHEDULER:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        from app.api.routes.news import _load_db
        from app.services.news_scraper_service import sync_all_daily_news

        pipeline_dir = str(_WORKSPACE_ROOT / "pipeline")
        if pipeline_dir not in sys.path:
            sys.path.insert(0, pipeline_dir)

        async def _startup_news_catchup():
            try:
                today_str = datetime.now().strftime("%Y-%m-%d")
                db = _load_db()
                if today_str not in db:
                    logger.info(
                        f"DailyNewsSync: Today's news ({today_str}) not found on startup. "
                        "Triggering background sync..."
                    )
                    loop = asyncio.get_running_loop()
                    await loop.run_in_executor(None, sync_all_daily_news)
                    logger.info(f"DailyNewsSync: Startup background sync for {today_str} completed ✓")
                else:
                    logger.info(f"DailyNewsSync: Today's news ({today_str}) already present ✓")
            except Exception as exc:
                logger.warning(f"DailyNewsSync: Startup news catch-up error: {exc}")

        catchup_task = asyncio.create_task(_startup_news_catchup())

        scheduler = AsyncIOScheduler()
        scheduler.add_job(
            sync_all_daily_news,
            "cron",
            hour="6,9,12,15,18,21",
            minute=0,
            id="daily_news_scraper",
            replace_existing=True,
        )
        scheduler.start()
        logger.info(
            "Daily news scraper scheduled for automated runs at 06:00, 09:00, 12:00, 15:00, 18:00, 21:00 daily ✓"
        )
    else:
        logger.info("ENABLE_NEWS_SCHEDULER=false — background news scheduler disabled.")

    logger.info(
        f"Standalone API ready ✓ (auth_enabled={is_auth_enabled()}, cors_origins={CORS_ORIGINS})"
    )

    yield

    if catchup_task and not catchup_task.done():
        catchup_task.cancel()
    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
    logger.info("Shutting down …")


# ── FastAPI app ───────────────────────────────────────────────────────────
app = FastAPI(
    title=API_TITLE,
    description=(
        "Standalone REST & SSE API service for UPSC RAG ingestion, retrieval, "
        "conversation sessions, daily news, MCQ practice, and Mains evaluation.\n\n"
        "## Authentication\n"
        "When `API_KEYS` (or `API_KEY`) is configured in `.env`, pass either:\n"
        "- `X-API-Key: <your-key>`\n"
        "- `Authorization: Bearer <your-key>`\n\n"
        "## Core Endpoints\n"
        "- `POST /api/v1/query` & `POST /api/v1/query/stream` — Grounded RAG Q&A (JSON & SSE)\n"
        "- `GET/DELETE /api/v1/sessions` — Conversation session history management\n"
        "- `POST /api/v1/documents` (Docling) & `POST /api/v2/documents` (Gemini VLM) — PDF ingestion\n"
        "- `GET/POST/DELETE /api/v1/classifications` — Dynamic subject collections\n"
        "- `GET/POST /api/v1/daily-news` — Daily current affairs feed & scraper\n"
        "- `POST /api/v1/mcq/*` & `POST /api/v1/mains/evaluate` — Practice & answer evaluation\n"
        "- `GET/DELETE /api/v1/admin/*` — Cache, storage stats, and RAGAS benchmarks\n"
    ),
    version=API_VERSION,
    lifespan=lifespan,
)

# ── CORS Middleware ──────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Dynamic OpenAPI Fix for Swagger UI File Uploads ──────────────────────────
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Recursively find application/octet-stream properties and change to format: binary
    def fix_binary_format(d):
        if isinstance(d, dict):
            if d.get("contentMediaType") == "application/octet-stream":
                d["format"] = "binary"
                del d["contentMediaType"]
            for v in d.values():
                fix_binary_format(v)
        elif isinstance(d, list):
            for v in d:
                fix_binary_format(v)

    fix_binary_format(openapi_schema)
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi

# ── Routers (all protected by optional API key auth) ──────────────────────
_auth_deps = [Depends(verify_api_key)]

app.include_router(documents.router, dependencies=_auth_deps)
app.include_router(extract_page_v2.router, dependencies=_auth_deps)
app.include_router(query_route.router, dependencies=_auth_deps)
app.include_router(query_stream_route.router, dependencies=_auth_deps)
app.include_router(sessions_route.router, dependencies=_auth_deps)
app.include_router(classification_route.router, dependencies=_auth_deps)
app.include_router(news_route.router, dependencies=_auth_deps)
app.include_router(mcq_route.router, dependencies=_auth_deps)
app.include_router(mains_route.router, dependencies=_auth_deps)
app.include_router(admin_route.router, dependencies=_auth_deps)


# ── Root Discovery & Health Endpoints (public) ────────────────────────────

@app.get("/", tags=["health"], summary="API service discovery")
def root_info():
    """Return standalone API metadata, docs URLs, and available endpoint prefixes."""
    return {
        "service": API_TITLE,
        "version": API_VERSION,
        "status": "running",
        "auth_enabled": is_auth_enabled(),
        "docs_url": "/docs",
        "redoc_url": "/redoc",
        "openapi_url": "/openapi.json",
        "health_url": "/health",
        "readiness_url": "/health/ready",
        "endpoints": {
            "query": "/api/v1/query",
            "query_stream": "/api/v1/query/stream",
            "sessions": "/api/v1/sessions",
            "documents_v1": "/api/v1/documents",
            "documents_v2": "/api/v2/documents",
            "classifications": "/api/v1/classifications",
            "daily_news": "/api/v1/daily-news",
            "mcq": "/api/v1/mcq",
            "mains_evaluate": "/api/v1/mains/evaluate",
            "admin": "/api/v1/admin",
        },
    }


@app.get("/health", tags=["health"], summary="Liveness check")
def health_check():
    """Lightweight liveness check for load balancers and container orchestrators."""
    return {"status": "ok", "service": API_TITLE, "version": API_VERSION}


@app.get("/health/ready", tags=["health"], summary="Readiness check (DB + Qdrant + LLMs)")
def readiness_check():
    """
    Verify backing dependencies (Database and Qdrant) and report configuration readiness.
    Returns HTTP 200 when ready, or HTTP 503 if a core store is unavailable.
    """
    db_status: dict[str, str] = {"backend": engine.dialect.name}
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
        db_status["status"] = "connected"
        db_ok = True
    except Exception as exc:
        db_status["status"] = "error"
        db_status["error"] = str(exc)

    qdrant_status: dict[str, object] = {"host": QDRANT_HOST, "port": QDRANT_PORT}
    qdrant_ok = False
    try:
        client = get_qdrant_client()
        cols = [c.name for c in client.get_collections().collections]
        qdrant_status["status"] = "connected"
        qdrant_status["collections"] = cols
        qdrant_ok = True
    except Exception as exc:
        qdrant_status["status"] = "error"
        qdrant_status["error"] = str(exc)

    ready = db_ok and qdrant_ok
    payload = {
        "status": "ready" if ready else "degraded",
        "service": API_TITLE,
        "version": API_VERSION,
        "auth_enabled": is_auth_enabled(),
        "dependencies": {
            "database": db_status,
            "qdrant": qdrant_status,
        },
        "providers": {
            "groq_configured": bool(GROQ_API_KEY and GROQ_API_KEY.strip()),
            "gemini_configured": bool(GEMINI_API_KEY and GEMINI_API_KEY.strip()),
        },
    }
    return JSONResponse(status_code=200 if ready else 503, content=payload)
