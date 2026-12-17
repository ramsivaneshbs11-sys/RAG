"""
scripts/test_api_client.py
──────────────────────────
Quick smoke client for verifying a running standalone UPSC RAG API instance.

Usage:
    python scripts/test_api_client.py
    API_KEY=your_key python scripts/test_api_client.py --query "What is cultural ecology?"
"""

import argparse
import json
import os
import sys
from pathlib import Path

import requests

BASE_URL = os.environ.get("RAG_API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.environ.get("API_KEY", "").strip()


def _headers() -> dict[str, str]:
    headers: dict[str, str] = {}
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    return headers


def check_health() -> None:
    resp = requests.get(f"{BASE_URL}/health", timeout=10)
    print(f"[HEALTH] {resp.status_code}: {resp.json()}")
    ready = requests.get(f"{BASE_URL}/health/ready", timeout=10)
    print(f"[READY]  {ready.status_code}: {json.dumps(ready.json(), indent=2)}")


def test_query(question: str, mode: str, session_id: str | None) -> None:
    payload = {"query": question, "mode": mode}
    if session_id:
        payload["session_id"] = session_id
    resp = requests.post(
        f"{BASE_URL}/api/v1/query",
        headers=_headers(),
        json=payload,
        timeout=60,
    )
    print(f"[QUERY] {resp.status_code}")
    print(json.dumps(resp.json(), indent=2))


def test_upload(classification: str) -> None:
    workspace_dir = Path(__file__).resolve().parent.parent
    inputs_dir = workspace_dir / "inputs"
    search_root = inputs_dir if inputs_dir.exists() else workspace_dir
    pdf_files = list(search_root.rglob("*.pdf"))

    if not pdf_files:
        print("[INFO] No PDF files found in inputs/ — skipping document upload test.")
        return

    test_pdf = pdf_files[0]
    print(f"[UPLOAD] Uploading {test_pdf} as '{classification}'...")
    with open(test_pdf, "rb") as f:
        files = [("files", (test_pdf.name, f, "application/pdf"))]
        data = {"classification": classification}
        resp = requests.post(
            f"{BASE_URL}/api/v1/documents",
            headers=_headers(),
            files=files,
            data=data,
            timeout=300,
        )
    print(f"[UPLOAD] Status Code: {resp.status_code}")
    print(json.dumps(resp.json(), indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="UPSC RAG Standalone API test client")
    parser.add_argument("--query", type=str, default=None, help="Run a query against /api/v1/query")
    parser.add_argument("--mode", type=str, default="prelims", help="Query mode (prelims|mains|current_affairs)")
    parser.add_argument("--session-id", type=str, default=None, help="Optional session ID")
    parser.add_argument("--upload", action="store_true", help="Upload first PDF found in inputs/")
    parser.add_argument("--classification", type=str, default="History", help="Classification for upload")
    args = parser.parse_args()

    try:
        check_health()
        if args.query:
            test_query(args.query, args.mode, args.session_id)
        if args.upload:
            test_upload(args.classification)
    except Exception as exc:
        print(f"[ERROR] Failed to connect to {BASE_URL}: {exc}")
        print("Start the standalone API with: python -m uvicorn app.main:app --reload")
        sys.exit(1)


if __name__ == "__main__":
    main()
