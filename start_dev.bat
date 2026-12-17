@echo off
title UPSC RAG — Standalone API Server
color 0A

echo.
echo  =========================================
echo    UPSC RAG — STANDALONE API SERVER
echo  =========================================
echo.
echo  Starting FastAPI REST + SSE API on :8000
echo    [1] Dev mode        — Hot reload (--reload)
echo    [2] Production mode — Standard uvicorn server
echo.
set /p MODE="  Press [2] for production mode, or ENTER for dev mode: "

REM ── Clear port 8000 if occupied ──
echo  [*] Clearing port 8000...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" 2^>nul') do (
    taskkill /PID %%a /F >nul 2>&1
)
timeout /t 1 >nul

if "%MODE%"=="2" goto production

:dev_mode
echo.
echo  [*] Launching Standalone RAG API (Hot Reload) on :8000...
start "UPSC RAG API (Dev)" cmd /k "cd /d %~dp0 && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --log-level info"
goto show_urls

:production
echo.
echo  [*] Launching Standalone RAG API (Production) on :8000...
start "UPSC RAG API (Prod)" cmd /k "cd /d %~dp0 && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level info"

:show_urls
echo.
echo  =========================================
echo    STANDALONE API RUNNING!
echo  =========================================
echo.
echo    API Base  : http://localhost:8000
echo    Swagger   : http://localhost:8000/docs
echo    ReDoc     : http://localhost:8000/redoc
echo    OpenAPI   : http://localhost:8000/openapi.json
echo    Health    : http://localhost:8000/health
echo    Readiness : http://localhost:8000/health/ready
echo.
echo  Press any key to open Swagger API Docs in browser...
pause >nul
start http://localhost:8000/docs
