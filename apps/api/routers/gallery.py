"""GET /api/gallery & DELETE /api/gallery/{filename} — Manage rendered MP4s and imported skills."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from fastapi import APIRouter, HTTPException

from apps.api.config import VIDEOS_DIR, safe_resolve
from apps.api.services.skills_catalog import list_all_skills

router = APIRouter(prefix="/api/gallery", tags=["gallery"])


@router.get("")
def get_gallery():
    videos: List[Dict] = []
    if VIDEOS_DIR.is_dir():
        for mp4 in sorted(VIDEOS_DIR.rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                rel = mp4.resolve().relative_to(VIDEOS_DIR.resolve()).as_posix()
                stat = mp4.stat()
                title = mp4.parent.name if mp4.stem.startswith("draft_") and mp4.parent != VIDEOS_DIR else mp4.stem
                videos.append(
                    {
                        "filename": rel,
                        "display_name": title.replace("-", " ").replace("_", " ").title(),
                        "group": mp4.parts[len(VIDEOS_DIR.parts)] if len(mp4.parts) > len(VIDEOS_DIR.parts) + 1 else "studio",
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                        "video_url": f"/media/videos/{rel}",
                    }
                )
            except Exception:
                continue

    imported_skills = [s for s in list_all_skills() if s.get("source") == "imported"]
    return {
        "total_videos": len(videos),
        "total_imported_skills": len(imported_skills),
        "videos": videos,
        "imported_skills": imported_skills,
    }


@router.delete("/{filename:path}")
def delete_gallery_video(filename: str):
    target = safe_resolve(VIDEOS_DIR, filename)
    if target.suffix.lower() != ".mp4":
        raise HTTPException(status_code=400, detail="Only .mp4 files can be deleted from Gallery.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Video file not found.")
    target.unlink()
    return {"ok": True, "deleted": filename}
