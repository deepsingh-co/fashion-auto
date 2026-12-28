"""GET /api/health — System readiness probe for RePlace Local Engine auto-detect."""

from __future__ import annotations

import platform
import shutil

import httpx
from fastapi import APIRouter

from apps.api.config import BRAND_NAME, BRAND_TAGLINE, get_ollama_base_url, list_royalty_free_bgm
from apps.api.services.mpt_runner import is_edge_tts_installed, is_mpt_installed
from apps.api.services.skills_catalog import count_local_skill_folders

router = APIRouter(prefix="/api", tags=["health"])


def _check_ollama_running() -> bool:
    try:
        with httpx.Client(timeout=1.2) as client:
            r = client.get(f"{get_ollama_base_url()}/api/tags")
            return r.status_code == 200
    except Exception:
        return False


@router.get("/health")
def get_health():
    py_ver = platform.python_version()
    mpt_ok = is_mpt_installed()
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    edge_tts_ok = is_edge_tts_installed()
    ollama_ok = _check_ollama_running()
    local_skills = count_local_skill_folders()
    bgm_count = len(list_royalty_free_bgm())

    return {
        "status": "ok",
        "brand": BRAND_NAME,
        "tagline": BRAND_TAGLINE,
        "python": py_ver,
        "mpt_installed": mpt_ok,
        "ffmpeg_installed": ffmpeg_ok,
        "edge_tts_installed": edge_tts_ok,
        "ollama_running": ollama_ok,
        "engine_ready": ffmpeg_ok,  # FFmpeg powers local MP4 rendering; mpt enhances stock workflows
        "full_mpt_ready": mpt_ok and ffmpeg_ok,
        "skills_count": local_skills,
        "showcase_skills_count": 16,
        "bgm_count": bgm_count,
    }
