#!/usr/bin/env bash
# RePlace — one-command local start for macOS / Linux / WSL / Git Bash.
# Creates .venv, installs dependencies, copies .env, opens the browser.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

PORT="${REPLACE_PORT:-8000}"
URL="http://127.0.0.1:${PORT}"

say() { printf '\033[1;31m>\033[0m %s\n' "$*"; }

# 1. Find Python 3.10+
PYTHON_BIN=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  fi
done
if [ -z "$PYTHON_BIN" ]; then
  echo "RePlace needs Python 3.10 or newer. Install it, then run this script again." >&2
  exit 1
fi

# 2. Virtual environment
if [ ! -x ".venv/bin/python" ]; then
  say "Creating virtual environment in .venv ..."
  "$PYTHON_BIN" -m venv .venv
fi
VENV_PY=".venv/bin/python"

# 3. Dependencies (installed only when something is missing)
if ! "$VENV_PY" -c 'import fastapi, uvicorn, httpx, cryptography, PIL, openpyxl, dotenv, imageio_ffmpeg' >/dev/null 2>&1; then
  say "Installing dependencies (one-time) ..."
  "$VENV_PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
  "$VENV_PY" -m pip install -r requirements.txt
fi

# 4. .env (never overwrites an existing file)
if [ ! -f ".env" ]; then
  cp .env.example .env
  say "Created .env from .env.example — add your Google OAuth values when you're ready."
fi

# 5. Open the browser once the local server answers on /api/health
(
  for _ in $(seq 1 90); do
    if "$VENV_PY" -c "import urllib.request; urllib.request.urlopen('${URL}/api/health', timeout=1)" >/dev/null 2>&1; then
      if command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$URL" >/dev/null 2>&1 || true
      elif command -v open >/dev/null 2>&1; then
        open "$URL" >/dev/null 2>&1 || true
      elif command -v wslview >/dev/null 2>&1; then
        wslview "$URL" >/dev/null 2>&1 || true
      fi
      exit 0
    fi
    sleep 0.5
  done
) &

say "Starting RePlace on ${URL} — keep this window open. Press Ctrl+C to stop."
exec "$VENV_PY" -m uvicorn main:app --app-dir apps/server --host 127.0.0.1 --port "$PORT"
