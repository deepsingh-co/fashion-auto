"""RePlace v2.0 — Local-First FastAPI Entrypoint."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from apps.api.config import (
    BRAND_NAME,
    BRAND_TAGLINE,
    SKILLS_DIR,
    VIDEOS_DIR,
    WEB_DIR,
    safe_resolve,
)
from apps.api.routers import explore, gallery, health, settings, skills, studio

app = FastAPI(
    title=f"{BRAND_NAME} Local Studio API",
    description=BRAND_TAGLINE,
    version="2.5.0",
)

# Restrict CORS strictly to localhost origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def disable_stale_ui_cache(request, call_next):
    """Prevent browsers from serving stale local HTML/CSS/JS after updates."""
    response = await call_next(request)
    path = request.url.path or ""
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

# Mount API routers
app.include_router(health.router)
app.include_router(skills.router)
app.include_router(explore.router)
app.include_router(studio.router)
app.include_router(gallery.router)
app.include_router(settings.router)


@app.get("/media/skills/{filepath:path}")
def serve_skill_media(filepath: str):
    """Safely serve preview images from local skills/ folders."""
    target = safe_resolve(SKILLS_DIR, filepath)
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    if target.suffix.lower() not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported media type.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Skill preview not found.")
    return FileResponse(target)


@app.get("/media/videos/{filepath:path}")
def serve_video_media(filepath: str):
    """Safely stream rendered MP4 files from local videos/ folder."""
    target = safe_resolve(VIDEOS_DIR, filepath)
    if target.suffix.lower() != ".mp4":
        raise HTTPException(status_code=400, detail="Only MP4 videos can be streamed.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(target, media_type="video/mp4")


# Mount frontend static assets
(WEB_DIR / "assets" / "skills").mkdir(parents=True, exist_ok=True)
if (WEB_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIR / "assets")), name="assets")
if (WEB_DIR / "css").is_dir():
    app.mount("/css", StaticFiles(directory=str(WEB_DIR / "css")), name="css")
if (WEB_DIR / "js").is_dir():
    app.mount("/js", StaticFiles(directory=str(WEB_DIR / "js")), name="js")


@app.get("/")
def serve_spa_index():
    index_file = WEB_DIR / "index.html"
    if not index_file.is_file():
        return {"brand": BRAND_NAME, "tagline": BRAND_TAGLINE, "status": "api_only"}
    return FileResponse(index_file, media_type="text/html")


@app.get("/favicon.ico")
def serve_favicon():
    return Response(status_code=204)
