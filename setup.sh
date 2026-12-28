#!/usr/bin/env bash
# RePlace — 1-Command macOS/Linux Installer & Local Studio Launcher
# Repo: https://github.com/deepsingh-co/fashion-auto
# Usage: chmod +x setup.sh && ./setup.sh

set -euo pipefail

echo ""
echo "============================================================"
echo "  RePlace — Local AI Video Studio & Skills Hub (v2.0)"
echo "  Everything can be replaced, but not RePlace."
echo "============================================================"
echo ""

# 1. Check Python 3.11+
if ! command -v python3 >/dev/null 2>&1; then
  echo "[!] python3 not found. Please install Python 3.11+:"
  echo "    macOS:  brew install python@3.11"
  echo "    Ubuntu: sudo apt update && sudo apt install -y python3.11 python3.11-venv"
  exit 1
fi
echo "[OK] Found $(python3 --version)"

# 2. Check FFmpeg
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[!] FFmpeg not found. Attempting guidance..."
  if command -v brew >/dev/null 2>&1; then
    echo "    Installing FFmpeg via Homebrew..."
    brew install ffmpeg || echo "[WARN] Please install FFmpeg manually."
  else
    echo "    Install FFmpeg via: sudo apt install -y ffmpeg (or brew install ffmpeg)"
  fi
else
  echo "[OK] Found FFmpeg ($(ffmpeg -version | head -n1))"
fi

# 3. Create or reuse virtual environment
if [ ! -d ".venv" ]; then
  echo "[*] Creating local Python virtual environment (.venv)..."
  python3 -m venv .venv
fi

VENV_PY="./.venv/bin/python"
VENV_PIP="./.venv/bin/pip"

# 4. Install dependencies (official `mpt` package — NOT third-party MoneyPrinterTurbo)
echo "[*] Installing RePlace & official mpt dependencies..."
"$VENV_PIP" install --upgrade pip --quiet
if [ -f "requirements.txt" ]; then
  "$VENV_PIP" install -r requirements.txt
else
  "$VENV_PIP" install fastapi "uvicorn[standard]" httpx python-dotenv pydantic edge-tts pillow mpt
fi

# 5. Ensure local directories & .env exist
mkdir -p skills videos bgm/royalty-free data
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp .env.example .env
  echo "[OK] Created local .env from .env.example"
fi

# 6. Launch RePlace Local Server & Open Browser
URL="http://localhost:3000"
echo ""
echo "[*] Starting RePlace Local Studio at $URL ..."
(
  sleep 2
  if command -v open >/dev/null 2>&1; then
    open "$URL"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL"
  fi
) >/dev/null 2>&1 &

exec "$VENV_PY" -m uvicorn apps.api.main:app --host 127.0.0.1 --port 3000 --reload
