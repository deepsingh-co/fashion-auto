"""Studio pipeline endpoints — skill-first direct form, batch queue, 6-stage job polling, edit script & re-render."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.api.config import get_env_value, get_key_status, list_royalty_free_bgm
from apps.api.services.llm_router import DEFAULT_GEMINI_MODEL
from apps.api.services.mpt_runner import (
    enqueue_studio_jobs,
    get_job,
    is_edge_tts_installed,
    list_jobs,
    regenerate_job,
)
from apps.api.services.skill_renderer import _find_playwright_python

router = APIRouter(prefix="/api/studio", tags=["studio"])

_VALID_QUALITIES = {"full_1080p", "draft_720p"}
_VALID_LANGUAGES = {"hinglish", "english"}
_VALID_VISUAL_MODES = {"skill_code_only", "skill_code_plus_ai", "stock_hybrid"}


class GeneratePayload(BaseModel):
    skill_id: str = Field(..., min_length=1, max_length=120)
    topic: str = Field(default="", max_length=500)
    batch_topics: List[str] = Field(default_factory=list, max_length=12)
    llm_provider: str = Field(default="gemini")
    footage_source: str = Field(default="pexels")
    voice_engine: str = Field(default="edge_tts")
    aspect_ratio: str = Field(default="9:16")
    subtitles_mode: str = Field(default="bold_karaoke")
    bgm_track: Optional[str] = Field(default="")
    render_quality: str = Field(default="full_1080p")
    language: str = Field(default="hinglish")
    ai_visuals_mode: str = Field(default="skill_code_plus_ai")


class RegeneratePayload(BaseModel):
    script: str = Field(..., min_length=5, max_length=4000)


@router.post("/generate")
def post_generate(payload: GeneratePayload):
    clean_skill_id = payload.skill_id.strip()
    if not clean_skill_id:
        raise HTTPException(status_code=400, detail="Pick a video skill first!")
    if not payload.topic.strip() and not any((t or "").strip() for t in payload.batch_topics):
        raise HTTPException(status_code=400, detail="Enter at least one video topic to generate.")
    if payload.render_quality not in _VALID_QUALITIES:
        raise HTTPException(status_code=400, detail="Invalid render_quality. Use full_1080p or draft_720p.")
    if payload.language not in _VALID_LANGUAGES:
        raise HTTPException(status_code=400, detail="Invalid language. Use hinglish or english.")
    if payload.ai_visuals_mode not in _VALID_VISUAL_MODES:
        raise HTTPException(status_code=400, detail="Invalid ai_visuals_mode.")

    result = enqueue_studio_jobs(
        skill_id=clean_skill_id,
        topic=payload.topic,
        batch_topics=payload.batch_topics,
        llm_provider=payload.llm_provider,
        footage_source=payload.footage_source,
        voice_engine=payload.voice_engine,
        aspect_ratio=payload.aspect_ratio,
        subtitles_mode=payload.subtitles_mode,
        bgm_track=payload.bgm_track or "",
        render_quality=payload.render_quality,
        language=payload.language,
        ai_visuals_mode=payload.ai_visuals_mode,
    )
    return {"status": "queued", **result}


@router.get("/jobs")
def get_recent_jobs():
    return {
        "jobs": list_jobs(limit=15),
        "bgm_tracks": list_royalty_free_bgm(),
        "providers_configured": get_key_status(),
        "gemini_model": get_env_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
        "edge_tts_installed": is_edge_tts_installed(),
        "chromium_available": bool(_find_playwright_python()),
    }


@router.get("/jobs/{job_id}")
def get_studio_job(job_id: str):
    if not job_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.post("/jobs/{job_id}/regenerate")
def post_regenerate_job(job_id: str, payload: RegeneratePayload):
    if not job_id.isalnum():
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    job = regenerate_job(job_id, payload.script)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {"status": "queued", "job": job}
