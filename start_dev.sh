#!/usr/bin/env bash
# ==============================================================================
# UPSC RAG Standalone API — Linux & macOS Startup Script
# ==============================================================================
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo ""
echo "================================================="
echo "   UPSC RAG — STANDALONE API STARTUP SCRIPT      "
echo "================================================="
echo ""
echo "Select execution mode:"
echo "  [1] Standalone API (Dev with --reload) — :8000"
echo "  [2] Standalone API (Production)        — :8000"
echo "  [3] Docker Compose (API + Qdrant)      — background containers"
echo ""
read -p "Enter choice [1-3] (Default: 1): " MODE
MODE=${MODE:-1}

# Ensure Qdrant is running if not in docker-compose mode
if [ "$MODE" != "3" ]; then
    if command -v docker &> /dev/null; then
        if [ ! "$(docker ps -q -f name=qdrant_db)" ]; then
            if [ "$(docker ps -aq -f status=exited -f name=qdrant_db)" ]; then
                echo "Starting existing qdrant_db container..."
                docker start qdrant_db >/dev/null 2>&1 || true
            else
                echo "Launching Qdrant vector database container..."
                docker run -d --name qdrant_db -p 6333:6333 -p 6334:6334 -v qdrant_storage:/qdrant/storage qdrant/qdrant:latest >/dev/null 2>&1 || true
            fi
        else
            echo "Qdrant vector database is running ✓"
        fi
    else
        echo "Docker not detected. Ensure Qdrant is accessible on localhost:6333."
    fi
fi

# Activate virtual environment if present
if [ -d "venv" ]; then
    source venv/bin/activate
elif [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Helper to kill port on Linux
kill_port() {
    local port=$1
    if command -v fuser &> /dev/null; then
        fuser -k ${port}/tcp >/dev/null 2>&1 || true
    elif command -v lsof &> /dev/null; then
        local pid=$(lsof -t -i:${port} 2>/dev/null)
        [ -n "$pid" ] && kill -9 $pid >/dev/null 2>&1 || true
    fi
}

case "$MODE" in
    1)
        echo ""
        echo "Clearing port 8000 if occupied..."
        kill_port 8000
        echo "Starting Standalone FastAPI Server (Dev --reload)..."
        echo "API Base URL : http://localhost:8000"
        echo "Swagger Docs : http://localhost:8000/docs"
        echo "Readiness    : http://localhost:8000/health/ready"
        echo ""
        python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
        ;;

    2)
        echo ""
        echo "Clearing port 8000 if occupied..."
        kill_port 8000
        echo "Starting Standalone FastAPI Server (Production)..."
        echo "API Base URL : http://localhost:8000"
        echo "Swagger Docs : http://localhost:8000/docs"
        echo ""
        python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
        ;;

    3)
        echo ""
        echo "Launching Standalone API + Qdrant with Docker Compose..."
        docker compose up -d --build
        echo ""
        echo "Containers started!"
        echo "  API Base : http://localhost:8000"
        echo "  Swagger  : http://localhost:8000/docs"
        echo "  Logs     : docker compose logs -f"
        ;;

    *)
        echo "Invalid option. Exiting."
        exit 1
        ;;
esac
