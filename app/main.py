"""Fashion-Auto Studio - Long Video → Shorts → IG + YouTube (localhost dashboard)."""
import threading
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi import Query

from . import clipper, config as C, connections, publisher

app = FastAPI(title="Fashion-Auto Studio")

# mount static
app.mount("/static", StaticFiles(directory=str(C.ROOT / "static")), name="static")
app.mount("/clips", StaticFiles(directory=str(C.CLIPS_DIR)), name="clips")

# ---------- in-memory job state ----------
_job = {"running": False, "started": None, "result": None, "kind": None}
_job_lock = threading.Lock()


# ---------- pages ----------
@app.get("/", response_class=HTMLResponse)
def landing():
    """Landing page with Start button."""
    return FileResponse(C.ROOT / "static" / "landing.html")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    """Main dashboard: paste link, extract clips, post."""
    return FileResponse(C.ROOT / "static" / "dashboard.html")


# ---------- api ----------
@app.get("/api/status")
def status():
    conn = connections.check()
    state = C.load_state()
    return {
        "instagram": conn["instagram"],
        "youtube": conn["youtube"],
        "clips_count": len(state.get("clips", [])),
        "posts_count": len(state.get("posts", [])),
        "job": {k: _job[k] for k in ("running", "started", "kind")},
    }


@app.post("/api/extract")
def extract(video_url: str = Query(...), min_sec: int = 30, max_sec: int = 60):
    """Download long video and cut into short clips."""
    try:
        result = clipper.extract_clips(video_url, min_sec=min_sec, max_sec=max_sec)
        # persist clips in state
        state = C.load_state()
        state.setdefault("clips", []).append({
            "job_id": result["job_id"],
            "source_url": video_url,
            "duration": result["duration"],
            "clips": result["clips"],
            "created_at": time.strftime("%Y-%m-%d %H:%M"),
        })
        C.save_state(state)
        return {"ok": True, **result}
    except Exception as e:
        C.log(f"[api] extract FAIL: {e}")
        raise HTTPException(500, str(e))


@app.get("/api/clips")
def list_clips():
    state = C.load_state()
    return {"clips": state.get("clips", [])}


@app.get("/api/clip-file/{clip_id}")
def clip_file(clip_id: str):
    p = clipper.get_clip_file(clip_id)
    if not p or not p.exists():
        raise HTTPException(404, "clip not found")
    return FileResponse(p, media_type="video/mp4")


@app.get("/api/clip-thumb/{clip_id}")
def clip_thumb(clip_id: str):
    for p in C.CLIPS_DIR.glob(f"{clip_id}.*"):
        if p.suffix.lower() in (".jpg", ".png", ".webp"):
            return FileResponse(p, media_type="image/jpeg")
    raise HTTPException(404, "thumb not found")


@app.post("/api/post")
def post_clip_endpoint(clip_id: str = Query(...),
                       post_ig: bool = Query(True),
                       post_yt: bool = Query(False),
                       caption: str = Query("")):
    """Post one clip to IG and/or YouTube."""
    state = C.load_state()
    # find clip path
    clip_path = clipper.get_clip_file(clip_id)
    if not clip_path:
        raise HTTPException(404, "clip file not found")
    if not caption:
        caption = f"New fashion drop ✨\n\n#reels #fashion #style #Shorts"

    cfg = C.load()
    result = publisher.post_clip(str(clip_path), caption, cfg, state,
                                 post_ig=post_ig, post_yt=post_yt)

    # record post
    state.setdefault("posts", []).append({
        "clip_id": clip_id,
        "caption": caption,
        "result": result,
        "created_at": time.strftime("%Y-%m-%d %H:%M"),
    })
    C.save_state(state)
    return {"ok": True, "result": result}


@app.get("/api/auth/yt")
def yt_auth():
    cfg = C.load()
    if not cfg.get("youtube_client_id"):
        raise HTTPException(400, "youtube_client_id not configured in config.json")
    url = publisher.yt_oauth_url(cfg["youtube_client_id"])
    return {"auth_url": url}


@app.post("/api/auth/yt/callback")
def yt_callback(code: str = Query(...)):
    cfg = C.load()
    tokens = publisher.yt_exchange_code(
        cfg["youtube_client_id"], cfg.get("youtube_client_secret", ""), code
    )
    state = C.load_state()
    # fetch channel title
    channel_title = "YouTube Channel"
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        creds = Credentials(token=tokens["access_token"],
                            refresh_token=tokens.get("refresh_token"),
                            token_uri="https://oauth2.googleapis.com/token",
                            client_id=cfg["youtube_client_id"],
                            client_secret=cfg.get("youtube_client_secret", ""))
        yt = build("youtube", "v3", credentials=creds)
        ch = yt.channels().list(part="snippet", mine=True).execute()
        if ch.get("items"):
            channel_title = ch["items"][0]["snippet"]["title"]
    except Exception:
        pass
    state["youtube"] = {
        "access_token": tokens["access_token"],
        "refresh_token": tokens.get("refresh_token"),
        "expires_in": tokens.get("expires_in"),
        "channel_title": channel_title,
        "connected_at": time.strftime("%Y-%m-%d %H:%M"),
    }
    C.save_state(state)
    return {"ok": True, "channel": channel_title}


@app.get("/api/posts")
def list_posts():
    state = C.load_state()
    return {"posts": state.get("posts", [])}


@app.get("/api/logs")
def logs():
    p = C.LOGS_DIR / "dashboard.log"
    if not p.exists():
        return {"log": ""}
    tail = p.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]
    return {"log": "\n".join(tail)}
