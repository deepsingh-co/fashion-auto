"""Studio pipeline endpoints — direct form, batch queue, job polling, edit script & re-render."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.api.config import list_royalty_free_bgm
from apps.api.services.mpt_runner import (
    enqueue_studio_jobs,
    get_job,
    list_jobs,
    regenerate_job,
)

router = APIRouter(prefix="/api/studio", tags=["studio"])


class GeneratePayload(BaseModel):
    topic: str = Field(default="", max_length=500)
    batch_topics: List[str] = Field(default_factory=list, max_length=12)
    llm_provider: str = Field(default="gemini")
    footage_source: str = Field(default="pexels")
    voice_engine: str = Field(default="edge_tts")
    aspect_ratio: str = Field(default="9:16")
    subtitles_mode: str = Field(default="bold_karaoke")
    bgm_track: Optional[str] = Field(default="")


class RegeneratePayload(BaseModel):
    script: str = Field(..., min_length=5, max_length=4000)


@router.post("/generate")
def post_generate(payload: GeneratePayload):
    if not payload.topic.strip() and not any((t or "").strip() for t in payload.batch_topics):
        raise HTTPException(status_code=400, detail="Enter at least one video topic to generate.")
    result = enqueue_studio_jobs(
        topic=payload.topic,
        batch_topics=payload.batch_topics,
        llm_provider=payload.llm_provider,
        footage_source=payload.footage_source,
        voice_engine=payload.voice_engine,
        aspect_ratio=payload.aspect_ratio,
        subtitles_mode=payload.subtitles_mode,
        bgm_track=payload.bgm_track or "",
    )
    return {"status": "queued", **result}


@router.get("/jobs")
def get_recent_jobs():
    return {"jobs": list_jobs(limit=15), "bgm_tracks": list_royalty_free_bgm()}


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
