@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Career Scout AI - One-Click Launcher
cd /d "%~dp0"

echo ============================================================
echo   Career Scout AI - Production Agent Launcher
echo ============================================================
echo.

if not exist ".env" (
    if exist ".env.example" (
        echo [Setup] Creating .env from .env.example...
        copy /Y ".env.example" ".env" >nul
    )
)

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo [Setup] Virtual environment not found. Creating .venv...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [Error] Python is not installed or not on PATH.
        pause
        exit /b 1
    )
    python -m venv .venv
    if errorlevel 1 (
        echo [Error] Failed to create Python virtual environment.
        pause
        exit /b 1
    )
    echo [Setup] Installing backend dependencies...
    "%PYTHON_EXE%" -m pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo [Error] Failed to install backend dependencies.
        pause
        exit /b 1
    )
)

set "REBUILD_UI=0"
if /I "%~1"=="--rebuild" set "REBUILD_UI=1"
if not exist "frontend\dist\index.html" set "REBUILD_UI=1"

if "%REBUILD_UI%"=="1" (
    where npm >nul 2>&1
    if errorlevel 1 (
        if not exist "frontend\dist\index.html" (
            echo [Error] Node.js/npm is required to build the frontend UI.
            pause
            exit /b 1
        )
    ) else (
        if not exist "frontend\node_modules" (
            echo [Setup] Installing frontend dependencies...
            pushd frontend
            call npm install
            if errorlevel 1 (
                popd
                echo [Error] Failed to install frontend dependencies.
                pause
                exit /b 1
            )
            popd
        )
        echo [Build] Building Career Scout AI web dashboard...
        pushd frontend
        call npm run build
        if errorlevel 1 (
            popd
            echo [Error] Frontend build failed.
            pause
            exit /b 1
        )
        popd
    )
)

set "URL=http://127.0.0.1:8000"
set "PYTHONPATH=%CD%\backend"

"%PYTHON_EXE%" -c "import urllib.request; opener = urllib.request.build_opener(urllib.request.ProxyHandler({})); opener.open('%URL%/api/health', timeout=1.5)" >nul 2>&1
if not errorlevel 1 (
    echo [Info] Career Scout AI is already running at %URL%
    echo [Info] Opening dashboard in your default browser...
    start "" "%URL%"
    exit /b 0
)

echo [Ready] Unified Web UI + AI Agent Server: %URL%
echo [Ready] API Documentation:                 %URL%/docs
echo [Ready] Press Ctrl+C in this window to stop the server.
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul & start "" "%URL%""

"%PYTHON_EXE%" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo [Error] Server exited unexpectedly. Check the error output above.
    pause
    exit /b 1
)
endlocal
