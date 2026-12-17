"""
tests/test_standalone_api.py
────────────────────────────
Integration tests for the standalone UPSC RAG FastAPI application.

Covers:
  - Root JSON discovery (GET /) & JSON 404 on unknown routes (SPA catch-all removed)
  - Health (GET /health) & Readiness (GET /health/ready) probes
  - Optional API key authentication via X-API-Key & Authorization: Bearer
  - OpenAPI security schemes & CORS headers
  - Chat session history endpoints (list, get, delete, 404)
  - Single document lookup & dynamic classification validation
  - Daily news JSON path isolation
  - Query direct-route & SSE streaming smoke tests
"""

import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ.setdefault("PRELOAD_MODELS", "false")
os.environ.setdefault("ENABLE_NEWS_SCHEDULER", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import config
from app.database.session import Base, get_db
from app.database.models import ChatMessage, Document
from app.database.classification_models import Classification
from app.main import app


# ── In-memory SQLite fixture for isolated API tests ──────────────────────────

@pytest.fixture()
def api_client(tmp_path, monkeypatch):
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.delenv("API_KEYS", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(config, "API_KEYS", [])

    # Keep response cache isolated to tmp_path
    from app.retrieval import response_cache
    response_cache.init_cache(
        db_path=tmp_path / "test_response_cache.db",
        ttl_seconds=60,
        max_entries=50,
        enabled=False,
    )

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.main.PRELOAD_MODELS", False), patch("app.main.ENABLE_NEWS_SCHEDULER", False):
        with TestClient(app) as client:
            yield client, TestingSession

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


# ── Discovery, Health & No-SPA Behavior ──────────────────────────────────────

class TestDiscoveryAndHealth:
    def test_root_returns_json_metadata(self, api_client):
        client, _ = api_client
        resp = client.get("/")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/json")
        body = resp.json()
        assert body["status"] == "running"
        assert body["docs_url"] == "/docs"
        assert body["endpoints"]["sessions"] == "/api/v1/sessions"
        assert body["endpoints"]["query"] == "/api/v1/query"

    def test_unknown_route_returns_json_404_not_spa(self, api_client):
        client, _ = api_client
        resp = client.get("/home/does-not-exist")
        assert resp.status_code == 404
        assert resp.headers["content-type"].startswith("application/json")
        assert resp.json()["detail"] == "Not Found"

    def test_health_liveness(self, api_client):
        client, _ = api_client
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"

    def test_health_ready_ok_when_qdrant_reachable(self, api_client):
        client, _ = api_client
        fake_qdrant = MagicMock()
        fake_qdrant.get_collections.return_value = SimpleNamespace(
            collections=[SimpleNamespace(name="history_collection")]
        )
        with patch("app.main.get_qdrant_client", return_value=fake_qdrant):
            resp = client.get("/health/ready")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["dependencies"]["database"]["status"] == "connected"
        assert body["dependencies"]["qdrant"]["status"] == "connected"
        assert "history_collection" in body["dependencies"]["qdrant"]["collections"]

    def test_health_ready_degraded_when_qdrant_down(self, api_client):
        client, _ = api_client
        with patch("app.main.get_qdrant_client", side_effect=ConnectionError("refused")):
            resp = client.get("/health/ready")
        assert resp.status_code == 503
        body = resp.json()
        assert body["status"] == "degraded"
        assert body["dependencies"]["qdrant"]["status"] == "error"

    def test_cors_preflight_allows_external_apps(self, api_client):
        client, _ = api_client
        resp = client.options(
            "/api/v1/query",
            headers={
                "Origin": "https://external-app.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-API-Key, Content-Type",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") in ("*", "https://external-app.example.com")


# ── Optional API Key Authentication ──────────────────────────────────────────

class TestApiKeyAuth:
    def test_open_mode_when_no_api_keys_configured(self, api_client):
        client, _ = api_client
        resp = client.get("/api/v1/sessions")
        assert resp.status_code == 200

    def test_protected_routes_require_valid_key_when_enabled(self, api_client, monkeypatch):
        client, _ = api_client
        monkeypatch.setenv("API_KEYS", "app-key-1,app-key-2")

        # Public endpoints remain accessible without credentials
        assert client.get("/").status_code == 200
        assert client.get("/health").status_code == 200
        assert client.get("/openapi.json").status_code == 200

        # Missing key -> 401
        r_missing = client.get("/api/v1/sessions")
        assert r_missing.status_code == 401

        # Wrong key -> 401
        r_wrong = client.get("/api/v1/sessions", headers={"X-API-Key": "wrong-key"})
        assert r_wrong.status_code == 401

        # Valid X-API-Key -> 200
        r_header = client.get("/api/v1/sessions", headers={"X-API-Key": "app-key-1"})
        assert r_header.status_code == 200

        # Valid Bearer token -> 200
        r_bearer = client.get(
            "/api/v1/sessions",
            headers={"Authorization": "Bearer app-key-2"},
        )
        assert r_bearer.status_code == 200

    def test_openapi_schema_includes_security_schemes(self, api_client):
        client, _ = api_client
        app.openapi_schema = None  # force fresh generation
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        schemes = resp.json()["components"]["securitySchemes"]
        assert "ApiKeyAuth" in schemes
        assert "BearerAuth" in schemes


# ── Chat Session History API ─────────────────────────────────────────────────

class TestSessionsApi:
    def test_session_lifecycle_list_get_delete(self, api_client):
        client, TestingSession = api_client

        # Seed two sessions
        with TestingSession() as db:
            db.add_all([
                ChatMessage(session_id="app-sess-1", role="user", content="What is Polity?"),
                ChatMessage(
                    session_id="app-sess-1",
                    role="assistant",
                    content=json.dumps({
                        "answer": "Indian Polity covers governance and the Constitution.",
                        "answered": True,
                        "citations": ["chk_1"],
                    }),
                ),
                ChatMessage(session_id="app-sess-2", role="user", content="Explain Gupta Empire"),
            ])
            db.commit()

        # List sessions
        list_resp = client.get("/api/v1/sessions")
        assert list_resp.status_code == 200
        list_data = list_resp.json()
        assert list_data["total"] == 2
        session_ids = {s["session_id"] for s in list_data["sessions"]}
        assert session_ids == {"app-sess-1", "app-sess-2"}

        # Get specific session messages
        get_resp = client.get("/api/v1/sessions/app-sess-1")
        assert get_resp.status_code == 200
        get_data = get_resp.json()
        assert get_data["total"] == 2
        assert get_data["messages"][0]["role"] == "user"
        assert get_data["messages"][0]["content"] == "What is Polity?"
        assert get_data["messages"][1]["role"] == "assistant"
        assert get_data["messages"][1]["content"] == "Indian Polity covers governance and the Constitution."
        assert get_data["messages"][1]["metadata"]["citations"] == ["chk_1"]

        # Delete session
        del_resp = client.delete("/api/v1/sessions/app-sess-1")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted_messages"] == 2

        # Confirm gone
        assert client.get("/api/v1/sessions/app-sess-1").status_code == 404
        assert client.delete("/api/v1/sessions/app-sess-1").status_code == 404


# ── Documents & Dynamic Classifications ──────────────────────────────────────

class TestDocumentsAndDynamicClassifications:
    def test_get_single_document_and_404(self, api_client):
        client, TestingSession = api_client
        with TestingSession() as db:
            db.add(Document(
                id="doc-uuid-123",
                original_filename="spectrum.pdf",
                classification="History",
                file_path="uploads/history/doc-uuid-123.pdf",
                status="ingested",
            ))
            db.commit()

        resp = client.get("/api/v1/documents/doc-uuid-123")
        assert resp.status_code == 200
        assert resp.json()["original_filename"] == "spectrum.pdf"
        assert resp.json()["status"] == "ingested"

        assert client.get("/api/v1/documents/does-not-exist").status_code == 404

    def test_dynamic_classification_accepted_by_v1_upload(self, api_client):
        client, TestingSession = api_client
        with TestingSession() as db:
            db.add(Classification(
                name="Geography",
                collection_name="geography_collection",
                anchors=["monsoon", "plate tectonics", "indian rivers"],
                description="Geography syllabus",
                qdrant_status="active",
            ))
            db.commit()

        fake_result = {
            "document_id": "new-geo-id",
            "original_filename": "geo.pdf",
            "classification": "Geography",
            "status": "ingested",
        }
        with patch("app.api.routes.documents.run_single_ingest", return_value=fake_result) as mock_ingest:
            resp = client.post(
                "/api/v1/documents",
                data={"classification": "Geography"},
                files=[("files", ("geo.pdf", b"%PDF-1.4 sample", "application/pdf"))],
            )
        assert resp.status_code == 201
        assert resp.json()[0]["classification"] == "Geography"
        mock_ingest.assert_called_once()


# ── Query, News & Mains Standalone Smoke Tests ───────────────────────────────

class TestEndpointSmoke:
    def test_query_greeting_direct_route(self, api_client):
        client, _ = api_client
        from app.retrieval.intent_router import ROUTE_DIRECT
        resp = client.post("/api/v1/query", json={"query": "Hello"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["rag_bypassed"] is True
        assert body["answered"] is True
        assert body["routing"] == ROUTE_DIRECT

    def test_query_stream_greeting_sse(self, api_client):
        client, _ = api_client
        resp = client.post("/api/v1/query/stream", json={"query": "Hi"})
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        assert '"type": "result"' in resp.text
        assert '"type": "done"' in resp.text

    def test_daily_news_reads_project_json_path(self, api_client, tmp_path, monkeypatch):
        client, _ = api_client
        from app.api.routes import news as news_route
        from datetime import datetime

        today = datetime.now().strftime("%Y-%m-%d")
        news_file = tmp_path / "daily_news.json"
        news_file.write_text(
            json.dumps({
                today: {
                    "title": f"Briefing {today}",
                    "overview": "Test overview",
                    "articles": [
                        {
                            "id": "art1",
                            "title": "RBI Monetary Policy Update",
                            "date": today,
                            "tag": "Economy",
                            "priority": "high",
                            "isImportant": True,
                            "summary": "Repo rate unchanged.",
                        }
                    ],
                }
            }),
            encoding="utf-8",
        )
        monkeypatch.setattr(news_route, "DAILY_NEWS_JSON_PATH", news_file)

        resp = client.get("/api/v1/daily-news")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["articles"][0]["id"] == "art1"

    def test_mains_evaluate_fallback_without_llm_or_qdrant(self, api_client, monkeypatch):
        client, _ = api_client
        from app.api.routes import mains_evaluator
        monkeypatch.setattr(mains_evaluator, "GROQ_API_KEY", "")
        monkeypatch.setattr(mains_evaluator, "GEMINI_API_KEY", "")

        with patch("app.api.routes.mains_evaluator._is_qdrant_online", return_value=False):
            resp = client.post(
                "/api/v1/mains/evaluate",
                json={
                    "question": "Discuss the significance of cooperative federalism in India.",
                    "user_answer": (
                        "Cooperative federalism ensures collaboration between the Union and States "
                        "through institutions like the GST Council and NITI Aayog. "
                        "In conclusion, strengthening inter-state councils improves governance."
                    ),
                    "max_marks": 10,
                    "subject": None,
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "success"
        assert body["max_score"] == 10.0
        assert len(body["rubric_breakdown"]) == 4
