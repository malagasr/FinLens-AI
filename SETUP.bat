@echo off
title FinLens AI - Setup
color 0B
cls

echo.
echo  ============================================================
echo    FinLens AI - One-Time Setup
echo  ============================================================
echo.
echo  This script will:
echo    [1] Verify Python is installed
echo    [2] Verify Ollama is installed
echo    [3] Install Python dependencies
echo    [4] Download AI models (~10 GB, one-time)
echo.
echo  Press any key to begin setup...
pause >nul

echo.
echo  ============================================================
echo    Step 1 of 4: Checking Python
echo  ============================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo  [ERROR] Python is not installed or not in PATH.
    echo.
    echo  Please install Python 3.10+ from:
    echo    https://www.python.org/downloads/
    echo.
    echo  IMPORTANT: Check "Add Python to PATH" during install.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo  [OK] %%v detected
echo.

echo  ============================================================
echo    Step 2 of 4: Checking Ollama
echo  ============================================================
echo.
ollama --version >nul 2>&1
if errorlevel 1 (
    color 0E
    echo  [WARNING] Ollama is not installed or not in PATH.
    echo.
    echo  Please install Ollama from:
    echo    https://ollama.com/download
    echo.
    echo  After installing, re-run this setup script.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('ollama --version 2^>^&1') do echo  [OK] %%v detected
echo.

echo  ============================================================
echo    Step 3 of 4: Installing Python Dependencies
echo  ============================================================
echo.
echo  Installing: fastapi, uvicorn, aiohttp, pdfplumber, openpyxl...
echo.
pip install -r "%~dp0requirements.txt" --quiet
if errorlevel 1 (
    color 0C
    echo.
    echo  [ERROR] Failed to install Python packages.
    echo  Try running: pip install -r requirements.txt
    pause
    exit /b 1
)
echo.
echo  [OK] All Python dependencies installed.
echo.

echo  ============================================================
echo    Step 4 of 4: Downloading AI Models
echo  ============================================================
echo.
echo  This downloads two free, open-source AI models.
echo  Total size: ~10 GB (one-time download, cached after)
echo.
echo  ----------------------------------------------------------
echo  [1/2] Downloading llama3 (text analysis, tax Q&A)...
echo  ----------------------------------------------------------
echo.
ollama pull llama3
echo.
echo  ----------------------------------------------------------
echo  [2/2] Downloading qwen2.5vl:7b (image/receipt reading)...
echo  ----------------------------------------------------------
echo.
ollama pull qwen2.5vl:7b
echo.

REM Create output directory
if not exist "%~dp0output" mkdir "%~dp0output"

color 0A
cls
echo.
echo  ============================================================
echo.
echo    SETUP COMPLETE!
echo.
echo  ============================================================
echo.
echo    Everything is ready. To launch FinLens AI:
echo.
echo      Double-click  FinLens.bat
echo.
echo    This will start the app and open your browser.
echo.
echo  ============================================================
echo.
pause
