@echo off
setlocal EnableExtensions
rem RePlace - one-command local start for Windows.
rem Creates .venv, installs dependencies, copies .env, opens the browser.
cd /d "%~dp0\.."

if "%REPLACE_PORT%"=="" (set "PORT=8000") else (set "PORT=%REPLACE_PORT%")
set "URL=http://127.0.0.1:%PORT%"

rem 1. Locate Python
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo RePlace needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)

rem 2. Virtual environment
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment in .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo Could not create the virtual environment.
    pause
    exit /b 1
  )
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"

rem 3. Dependencies (installed only when something is missing)
"%VENV_PY%" -c "import fastapi, uvicorn, httpx, cryptography, PIL, openpyxl, dotenv, imageio_ffmpeg" >nul 2>nul
if errorlevel 1 (
  echo Installing dependencies ^(one-time^) ...
  "%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
  "%VENV_PY%" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Dependency installation failed. Check your internet connection and try again.
    pause
    exit /b 1
  )
)

rem 4. .env (never overwrites an existing file)
if not exist ".env" (
  copy /y ".env.example" ".env" >nul
  echo Created .env from .env.example - add your Google OAuth values when you're ready.
)

rem 5. Open the browser once the local server answers on /api/health
start "" /min powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "for ($i = 0; $i -lt 90; $i++) { try { Invoke-WebRequest -UseBasicParsing -Uri '%URL%/api/health' -TimeoutSec 1 | Out-Null; Start-Process '%URL%'; break } catch { Start-Sleep -Milliseconds 500 } }"

echo Starting RePlace on %URL% - keep this window open. Press Ctrl+C to stop.
"%VENV_PY%" -m uvicorn main:app --app-dir apps/server --host 127.0.0.1 --port %PORT%

if errorlevel 1 (
  echo.
  echo RePlace stopped with an error. Read the message above for details.
  pause
)
endlocal
