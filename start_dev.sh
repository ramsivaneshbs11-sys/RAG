#!/usr/bin/env bash
# ==============================================================================
# UPSC RAG Assistant — Linux & macOS Startup Script
# ==============================================================================
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo ""
echo "================================================="
echo "   UPSC CHATBOT & RAG — LINUX STARTUP SCRIPT    "
echo "================================================="
echo ""
echo "Select execution mode:"
echo "  [1] Unified Backend Mode (RECOMMENDED) — Serves UI + API on :8000"
echo "      (Runs only backend; serves pre-built React frontend + FastAPI together)"
echo "  [2] Dev Mode (Dual) — Backend on :8000 + Vite Frontend on :5173 (Hot Reload)"
echo "  [3] Rebuild UI & Run — Runs 'npm run build' first, then starts backend on :8000"
echo "  [4] Full Docker Compose — Starts Qdrant + App containers in background"
echo ""
read -p "Enter choice [1-4] (Default: 1): " MODE
MODE=${MODE:-1}

# Ensure Qdrant is running if not in docker-compose mode
if [ "$MODE" != "4" ]; then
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
        echo "Starting Unified FastAPI Server (Backend + Frontend)..."
        echo "Access Full Web Application at: http://localhost:8000"
        echo "API Swagger Documentation at:   http://localhost:8000/docs"
        echo ""
        python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
        ;;

    2)
        echo ""
        echo "Clearing ports 8000 and 5173..."
        kill_port 8000
        kill_port 5173

        cleanup() {
            echo ""
            echo "Stopping servers..."
            kill_port 8000
            kill_port 5173
            exit 0
        }
        trap cleanup SIGINT SIGTERM

        echo "[1/2] Starting Backend on http://localhost:8000..."
        python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
        BACKEND_PID=$!

        sleep 2
        echo "[2/2] Starting Frontend with Vite HMR on http://localhost:5173..."
        cd frontend && npm run dev &
        FRONTEND_PID=$!

        echo ""
        echo "================================================="
        echo "  Dev servers running!"
        echo "  Frontend (Vite) : http://localhost:5173"
        echo "  Backend (API)   : http://localhost:8000"
        echo "  Press Ctrl+C to terminate both servers."
        echo "================================================="
        wait $BACKEND_PID $FRONTEND_PID
        ;;

    3)
        echo ""
        echo "Building React frontend for production..."
        cd frontend
        npm install
        npm run build
        cd ..
        echo "Frontend build completed successfully ✓"
        echo "Starting Unified FastAPI Server on :8000..."
        kill_port 8000
        python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
        ;;

    4)
        echo ""
        echo "Launching all services with Docker Compose..."
        docker compose up -d --build
        echo ""
        echo "Containers started! Access app at: http://localhost:8000"
        echo "View logs with: docker compose logs -f"
        ;;

    *)
        echo "Invalid option. Exiting."
        exit 1
        ;;
esac
