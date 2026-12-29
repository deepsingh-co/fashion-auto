"""GET/POST /api/settings & GET /api/settings/fork-sync — Zero-leakage .env configuration."""

from __future__ import annotations

import subprocess
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.api.config import (
    ROOT_DIR,
    SECRET_ENV_KEYS,
    clear_secret_key,
    get_discord_url,
    get_env_value,
    get_github_repo_url,
    get_key_status,
    get_ollama_base_url,
    is_allowed_outbound_url,
    list_royalty_free_bgm,
    update_env_values,
)
from apps.api.services.llm_router import DEFAULT_GEMINI_MODEL, test_gemini_connection

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdatePayload(BaseModel):
    updates: Dict[str, Optional[str]] = Field(default_factory=dict)
    clear_keys: list[str] = Field(default_factory=list)


class TestGeminiPayload(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=256)
    save: bool = Field(default=False)


def _settings_response():
    key_status = get_key_status()
    masked_display = {k: ("•••• (saved locally)" if v else "") for k, v in key_status.items()}
    return {
        "keys_configured": key_status,
        "keys_masked": masked_display,
        "secret_keys": SECRET_ENV_KEYS,
        "ollama_base_url": get_ollama_base_url(),
        "discord_invite_url": get_discord_url(),
        "github_repo_url": get_github_repo_url(),
        "gemini_model": get_env_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
        "bgm_tracks": list_royalty_free_bgm(),
    }


@router.post("/test-gemini")
def post_test_gemini(payload: TestGeminiPayload):
    """Test Gemini API connectivity (and optionally persist a valid key to local .env)."""
    candidate = (payload.api_key or "").strip()
    result = test_gemini_connection(api_key=candidate or None)
    if result.get("ok") and payload.save and candidate:
        update_env_values({"GEMINI_API_KEY": candidate})
        result["saved"] = True
    else:
        result["saved"] = False
    return result


@router.get("")
def get_settings():
    return _settings_response()


@router.post("")
def post_settings(payload: SettingsUpdatePayload):
    for key in payload.clear_keys:
        clear_secret_key(key)
    clean_updates = {k: v for k, v in payload.updates.items() if v is not None}
    updated = update_env_values(clean_updates)
    resp = _settings_response()
    resp["updated_keys"] = updated
    resp["cleared_keys"] = payload.clear_keys
    return resp


def _local_git_head() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=5,
        )
        return res.stdout.strip() if res.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


@router.get("/fork-sync")
async def get_fork_sync():
    repo_url = get_github_repo_url()
    parsed = urlparse(repo_url)
    path_parts = [p for p in parsed.path.strip("/").split("/") if p]
    owner_repo = f"{path_parts[0]}/{path_parts[1]}" if len(path_parts) >= 2 else "deepsingh-co/fashion-auto"
    local_sha = _local_git_head()

    api_url = f"https://api.github.com/repos/{owner_repo}/commits/main"
    if not is_allowed_outbound_url(api_url):
        raise HTTPException(status_code=400, detail="Disallowed repository URL.")

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.get(api_url, headers={"Accept": "application/vnd.github+json", "User-Agent": "RePlace-LocalStudio/2.0"})
            if r.status_code == 200:
                data = r.json()
                remote_sha = str(data.get("sha") or "")[:7]
                commit_msg = str(((data.get("commit") or {}).get("message") or "").splitlines()[0])
                commit_date = str((((data.get("commit") or {}).get("author") or {}).get("date")) or "")
                up_to_date = bool(local_sha and remote_sha and local_sha.startswith(remote_sha[:7]))
                return {
                    "ok": True,
                    "repo": owner_repo,
                    "repo_url": repo_url,
                    "local_commit": local_sha,
                    "remote_commit": remote_sha,
                    "latest_message": commit_msg,
                    "latest_date": commit_date,
                    "up_to_date": up_to_date,
                }
            return {
                "ok": False,
                "repo": owner_repo,
                "repo_url": repo_url,
                "local_commit": local_sha,
                "message": f"GitHub API returned status {r.status_code}. Fork the repo or check connectivity.",
            }
    except Exception:
        return {
            "ok": False,
            "offline": True,
            "repo": owner_repo,
            "repo_url": repo_url,
            "local_commit": local_sha,
            "message": "Offline mode — could not reach api.github.com. Run `git pull upstream main` when online.",
        }
