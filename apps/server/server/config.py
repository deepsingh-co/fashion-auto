"""Configuration for the RePlace local server.

All values come from environment variables (loaded from the repo-root .env
file when present). Functions read the environment on every call so tests
can override paths safely.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent          # apps/server
ROOT_DIR = Path(__file__).resolve().parents[3]               # repo root
load_dotenv(ROOT_DIR / ".env", override=False)

APP_NAME = "RePlace"
HOST = "127.0.0.1"
PORT = int(os.environ.get("REPLACE_PORT", "8000"))
SESSION_COOKIE = "replace_session"
SESSION_TTL_HOURS = 72
OAUTH_STATE_TTL_MINUTES = 10

META_GRAPH_VERSION = "v21.0"


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def data_dir() -> Path:
    path = Path(_env("REPLACE_DATA_DIR", str(ROOT_DIR / "data")))
    path.mkdir(parents=True, exist_ok=True)
    return path


def videos_dir() -> Path:
    path = Path(_env("REPLACE_VIDEOS_DIR", str(ROOT_DIR / "videos")))
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def web_dir() -> Path:
    return ROOT_DIR / "apps" / "web"


def skills_dir() -> Path:
    return ROOT_DIR / "skills"


def fonts_dir() -> Path:
    return SERVER_DIR / "assets" / "fonts"


def db_path() -> Path:
    return data_dir() / "replace.db"


def app_base_url() -> str:
    return _env("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def app_origin() -> str:
    from urllib.parse import urlparse

    parsed = urlparse(app_base_url())
    return f"{parsed.scheme}://{parsed.netloc}"


def cookie_secure() -> bool:
    return _env("COOKIE_SECURE", "0") == "1"


def google_client_id() -> str:
    return _env("GOOGLE_CLIENT_ID")


def google_client_secret() -> str:
    return _env("GOOGLE_CLIENT_SECRET")


def google_login_configured() -> bool:
    return bool(google_client_id() and google_client_secret())


def meta_app_id() -> str:
    return _env("META_APP_ID")


def meta_app_secret() -> str:
    return _env("META_APP_SECRET")


def meta_configured() -> bool:
    return bool(meta_app_id() and meta_app_secret())


def gemini_model() -> str:
    return _env("GEMINI_MODEL", "gemini-3.5-flash-lite")


def gemini_tts_enabled() -> bool:
    return _env("REPLACE_GEMINI_TTS", "1") != "0"


def gemini_tts_model() -> str:
    return _env("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview")


def gemini_tts_voice() -> str:
    return _env("GEMINI_TTS_VOICE", "Kore") or "Kore"


def audio_cache_dir() -> Path:
    path = data_dir() / "audio_cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def studio_drafts_dir() -> Path:
    path = videos_dir() / "_studio_drafts"
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def groq_api_key() -> str:
    return _env("GROQ_API_KEY")


def groq_model() -> str:
    return _env("GROQ_MODEL", "llama-3.3-70b-versatile")


def gemini_env_api_key() -> str:
    return _env("GEMINI_API_KEY")


def output_watch_dir() -> str:
    return _env("OUTPUT_WATCH_DIR")


def gemini_api_base() -> str:
    return _env("GEMINI_API_BASE", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")


def youtube_privacy() -> str:
    value = _env("YOUTUBE_PRIVACY", "private").lower()
    return value if value in {"private", "unlisted", "public"} else "private"


def public_media_base_url() -> str:
    return _env("PUBLIC_MEDIA_BASE_URL").rstrip("/")


def redirect_uri(kind: str) -> str:
    """kind: google_login | youtube | meta"""
    paths = {
        "google_login": "/api/auth/google/callback",
        "youtube": "/api/connect/youtube/callback",
        "meta": "/api/connect/meta/callback",
    }
    return f"{app_base_url()}{paths[kind]}"


def all_redirect_uris() -> dict:
    return {kind: redirect_uri(kind) for kind in ("google_login", "youtube", "meta")}
