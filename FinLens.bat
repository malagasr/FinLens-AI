@echo off
title FinLens AI
color 0B
cd /d "%~dp0"

echo.
echo  ============================================================
echo    FinLens AI - Starting...
echo  ============================================================
echo.

REM Check Ollama is available
ollama --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo  [ERROR] Ollama is not installed. Run SETUP.bat first.
    pause
    exit /b 1
)

REM Start Ollama serve in background (if not already running)
echo  [1/3] Starting Ollama engine...
tasklist /FI "IMAGENAME eq ollama.exe" 2>nul | find /I "ollama.exe" >nul
if errorlevel 1 (
    start /B "" ollama serve >nul 2>&1
    timeout /t 3 /nobreak >nul
    echo         Ollama started.
) else (
    echo         Ollama already running.
)
echo.

REM Warm up the primary model
echo  [2/3] Loading AI model into memory...
echo         (This may take 10-30 seconds on first launch)
ollama run llama3 "hi" >nul 2>&1
echo         Model ready.
echo.

REM Create output dir if missing
if not exist "%~dp0output" mkdir "%~dp0output"

REM Launch the web app
echo  [3/3] Starting FinLens AI web app...
echo.
echo  ============================================================
echo.
echo    FinLens AI is running!
echo.
echo    Open in browser:  http://localhost:8000
echo.
echo    Keep this window open while using the app.
echo    Press Ctrl+C to stop.
echo.
echo  ============================================================
echo.

REM Open browser after a short delay
start "" http://localhost:8000

REM Start uvicorn (this blocks until Ctrl+C)
python -m uvicorn webapp.app:app --host 0.0.0.0 --port 8000
