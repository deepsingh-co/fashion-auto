"""Central configuration, .env management, and security guardrails for RePlace v2.0."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse

from dotenv import dotenv_values, load_dotenv
from fastapi import HTTPException

# Paths
ROOT_DIR = Path(__file__).resolve().parents[2]
APPS_DIR = ROOT_DIR / "apps"
WEB_DIR = APPS_DIR / "web"
SKILLS_DIR = ROOT_DIR / "skills"
VIDEOS_DIR = ROOT_DIR / "videos"
BGM_DIR = ROOT_DIR / "bgm" / "royalty-free"
DATA_DIR = ROOT_DIR / "data"
ENV_PATH = ROOT_DIR / ".env"
EXPLORE_CACHE_PATH = DATA_DIR / "explore_cache.json"
LEGACY_JOBS_STORE_PATH = DATA_DIR / "studio_jobs.json"
JOBS_STORE_PATH = DATA_DIR / "jobs.json"

# Ensure required runtime directories exist
for _d in (SKILLS_DIR, VIDEOS_DIR, BGM_DIR, DATA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Load .env into os.environ (without overriding already-set process env vars)
if ENV_PATH.exists():
    load_dotenv(ENV_PATH, override=False)

BRAND_NAME = "RePlace"
BRAND_TAGLINE = "Everything can be replaced, but not RePlace."
DEFAULT_GITHUB_REPO_URL = "https://github.com/deepsingh-co/fashion-auto"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_DISCORD_URL = ""

# Explicit allowlist of keys allowed to be read/updated via Settings API
SECRET_ENV_KEYS: List[str] = [
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "XAI_API_KEY",
    "OPENAI_API_KEY",
    "DEEPSEEK_API_KEY",
    "PEXELS_API_KEY",
    "PIXABAY_API_KEY",
    "ELEVENLABS_API_KEY",
]

NON_SECRET_ENV_KEYS: List[str] = [
    "OLLAMA_BASE_URL",
    "DISCORD_INVITE_URL",
    "GITHUB_REPO_URL",
    "GEMINI_MODEL",
    "GEMINI_TTS_MODEL",
    "GEMINI_TTS_VOICE",
]

ALLOWED_ENV_KEYS: List[str] = SECRET_ENV_KEYS + NON_SECRET_ENV_KEYS

# Explicit SSRF allowlist for outbound HTTP requests
ALLOWED_OUTBOUND_HOSTS = {
    "claudeskills.info",
    "www.claudeskills.info",
    "raw.githubusercontent.com",
    "api.github.com",
    "api.pexels.com",
    "pixabay.com",
}

# Strict slug / filename validation regex
_SAFE_SLUG_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
_SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")


def sanitize_slug(value: str, fallback: str = "") -> str:
    """Validate and sanitize a skill slug or directory name."""
    raw = (value or "").strip()
    if not raw or ".." in raw or "/" in raw or "\\" in raw:
        if fallback:
            return fallback
        raise HTTPException(status_code=400, detail="Invalid identifier or path traversal detected.")
    if not _SAFE_SLUG_RE.match(raw):
        if fallback:
            return fallback
        raise HTTPException(status_code=400, detail="Identifier contains disallowed characters.")
    return raw.lower()


def slugify_topic(text: str, max_len: int = 48) -> str:
    """Turn arbitrary topic text into a filesystem-safe slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    if not cleaned:
        cleaned = "replace-video"
    return cleaned[:max_len].strip("-") or "replace-video"


def safe_resolve(base_dir: Path, relative_path: str) -> Path:
    """Resolve a relative path inside base_dir and reject any traversal."""
    if not relative_path or "\x00" in relative_path:
        raise HTTPException(status_code=400, detail="Invalid path.")
    # Reject drive letters or leading slashes
    if relative_path.startswith(("/", "\\")) or ":" in relative_path:
        raise HTTPException(status_code=400, detail="Absolute paths are not allowed.")
    parts = [p for p in re.split(r"[\\/]+", relative_path) if p]
    if not parts or any(p in (".", "..") or not _SAFE_FILENAME_RE.match(p) for p in parts):
        raise HTTPException(status_code=400, detail="Invalid path segment or path traversal detected.")
    base_resolved = base_dir.resolve()
    target = (base_resolved.joinpath(*parts)).resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path escapes allowed directory.") from exc
    return target


def is_allowed_outbound_url(url: str) -> bool:
    """Enforce SSRF allowlist on outbound HTTP URLs."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in ALLOWED_OUTBOUND_HOSTS


def read_env_map() -> Dict[str, str]:
    """Read local .env values without mutating environment."""
    values: Dict[str, str] = {}
    if ENV_PATH.exists():
        raw = dotenv_values(ENV_PATH)
        for k, v in raw.items():
            if k and v is not None:
                values[k] = str(v)
    return values


def get_env_value(key: str, default: str = "") -> str:
    """Get a single config key from .env or process environment."""
    env_map = read_env_map()
    if key in env_map and env_map[key] != "":
        return env_map[key].strip()
    val = (os.environ.get(key) or "").strip()
    if not val and key == "GEMINI_API_KEY":
        val = (env_map.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    return val or default


def get_key_status() -> Dict[str, bool]:
    """Return boolean configuration status for each secret key — NEVER plaintext."""
    return {key: bool(get_env_value(key)) for key in SECRET_ENV_KEYS}


def get_github_repo_url() -> str:
    url = get_env_value("GITHUB_REPO_URL", DEFAULT_GITHUB_REPO_URL).rstrip("/")
    if not url.startswith("https://github.com/"):
        return DEFAULT_GITHUB_REPO_URL
    return url


def get_discord_url() -> str:
    return get_env_value("DISCORD_INVITE_URL", DEFAULT_DISCORD_URL)


def get_ollama_base_url() -> str:
    url = get_env_value("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).rstrip("/")
    if not (url.startswith("http://localhost") or url.startswith("http://127.0.0.1")):
        return DEFAULT_OLLAMA_BASE_URL
    return url


def get_key_status() -> Dict[str, bool]:
    """Return boolean configuration status for each secret key — NEVER plaintext."""
    return {key: bool(get_env_value(key)) for key in SECRET_ENV_KEYS}


def update_env_values(updates: Dict[str, str]) -> List[str]:
    """Safely update only allowlisted keys in .env, preserving all other lines."""
    sanitized_updates: Dict[str, str] = {}
    for key, value in updates.items():
        if key not in ALLOWED_ENV_KEYS:
            raise HTTPException(status_code=400, detail=f"Setting key '{key}' is not permitted.")
        if value is None:
            continue
        clean_val = str(value).strip().replace("\r", "").replace("\n", "")
        # Never allow empty string to silently overwrite a secret unless explicitly sent via clear flag
        if key in SECRET_ENV_KEYS and clean_val == "":
            continue
        # Basic safety for URL fields
        if key == "GITHUB_REPO_URL" and clean_val and not clean_val.startswith("https://github.com/"):
            raise HTTPException(status_code=400, detail="GITHUB_REPO_URL must start with https://github.com/")
        if key == "DISCORD_INVITE_URL" and clean_val and not (
            clean_val.startswith("https://discord.gg/")
            or clean_val.startswith("https://discord.com/invite/")
        ):
            raise HTTPException(
                status_code=400,
                detail="DISCORD_INVITE_URL must be a valid https://discord.gg/ or https://discord.com/invite/ link.",
            )
        if key == "OLLAMA_BASE_URL" and clean_val and not (
            clean_val.startswith("http://localhost") or clean_val.startswith("http://127.0.0.1")
        ):
            raise HTTPException(status_code=400, detail="OLLAMA_BASE_URL must point to localhost or 127.0.0.1.")
        sanitized_updates[key] = clean_val

    if not sanitized_updates:
        return []

    existing_lines: List[str] = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    seen_keys = set()
    new_lines: List[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        k = line.split("=", 1)[0].strip()
        if k in sanitized_updates:
            new_lines.append(f"{k}={sanitized_updates[k]}")
            seen_keys.add(k)
        else:
            new_lines.append(line)

    for k, v in sanitized_updates.items():
        if k not in seen_keys:
            if new_lines and new_lines[-1].strip() != "":
                new_lines.append("")
            new_lines.append(f"{k}={v}")

    content = "\n".join(new_lines).rstrip("\n") + "\n"
    ENV_PATH.write_text(content, encoding="utf-8")

    # Sync process env for immediate use
    for k, v in sanitized_updates.items():
        os.environ[k] = v

    return list(sanitized_updates.keys())


def clear_secret_key(key: str) -> None:
    """Clear a single allowlisted secret key from .env."""
    if key not in SECRET_ENV_KEYS:
        raise HTTPException(status_code=400, detail=f"Key '{key}' cannot be cleared.")
    if not ENV_PATH.exists():
        return
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    new_lines = []
    for line in lines:
        if "=" in line and not line.strip().startswith("#"):
            k = line.split("=", 1)[0].strip()
            if k == key:
                new_lines.append(f"{k}=")
                continue
        new_lines.append(line)
    ENV_PATH.write_text("\n".join(new_lines).rstrip("\n") + "\n", encoding="utf-8")
    os.environ.pop(key, None)


def list_royalty_free_bgm() -> List[Dict[str, str]]:
    """Return cleared audio files from bgm/royalty-free/ only."""
    allowed_exts = {".mp3", ".wav", ".m4a", ".ogg"}
    tracks: List[Dict[str, str]] = []
    if not BGM_DIR.exists():
        return tracks
    for p in sorted(BGM_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in allowed_exts and _SAFE_FILENAME_RE.match(p.name):
            label = p.stem.replace("-", " ").replace("_", " ").title()
            tracks.append({"filename": p.name, "label": label})
    return tracks
