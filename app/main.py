"""Fashion-Auto Studio - FastAPI dashboard backend."""
import threading
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import captions, config as C, connections, publisher, vids_worker

app = FastAPI(title="Fashion-Auto Studio")

@app.on_event("startup")
def startup():
    from .scheduler import start_scheduler
    start_scheduler()
    C.log("[app] dashboard startup - scheduler active")

# ---------- long-running job tracking ----------
_job = {"running": False, "started": None, "result": None, "kind": None, "gender": None}
_job_lock = threading.Lock()


@app.get("/")
def home():
    return FileResponse(Path(C.ROOT / "static" / "index.html"))


@app.get("/api/status")
def status():
    cfg = C.load()
    state = C.load_state()
    try:
        conn = connections.check()
    except Exception as e:
        conn = {"valid": False, "error": str(e)}
    return {
        "ig_connected": bool(conn.get("valid")),
        "ig_info": conn,
        "ig_username": cfg.get("ig_username"),
        "schedule_times": cfg.get("schedule_times", ["11:00", "19:00"]),
        "job": {k: _job[k] for k in ("running", "started", "kind", "gender")},
        "last_jobs": state.get("jobs", [])[:5],
    }


@app.get("/api/videos")
def list_videos():
    C.VIDEOS_DIR.mkdir(exist_ok=True)
    vids = []
    for f in sorted(C.VIDEOS_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        size_kb = f.stat().st_size // 1024
        vids.append({"name": f.name, "size_kb": size_kb, "mtime": f.stat().st_mtime})
    return {"videos": vids}


@app.post("/api/generate")
def generate_now(gender: str = "girls", post: bool = True):
    """Start Vids generation (+ optional IG post) in background."""
    with _job_lock:
        if _job["running"]:
            raise HTTPException(409, "Ek job already chal raha hai")
        _job.update({"running": True, "started": time.strftime("%H:%M:%S"),
                     "result": None, "kind": "pipeline", "gender": gender})

    def work():
        try:
            res = _do_pipeline(gender, post)
            with _job_lock:
                _job["result"] = res
        except Exception as e:
            with _job_lock:
                _job["result"] = {"error": str(e)}
        finally:
            with _job_lock:
                _job["running"] = False

    threading.Thread(target=work, daemon=True).start()
    return {"started": True, "gender": gender, "post": post}


def _do_pipeline(gender: str, post: bool) -> dict:
    from .scheduler import run_pipeline
    return run_pipeline(gender, post=post)


@app.get("/api/generate/status")
def generate_status():
    with _job_lock:
        return _job


@app.post("/api/post")
def post_now(name: str, caption: str = ""):
    """Post an already-downloaded video from videos/ folder."""
    path = C.VIDEOS_DIR / name
    if not path.exists():
        raise HTTPException(404, "Video nahi mili")
    if not caption:
        caption = captions.generate()
    cfg = C.load()
    try:
        media_id = publisher.post_reel(path, caption, cfg)
    except Exception as e:
        C.log(f"[api] manual post FAIL: {e}")
        raise HTTPException(500, str(e))
    return {"posted": True, "media_id": media_id, "caption": caption}


@app.post("/api/connections/test")
def test_connection():
    try:
        return connections.check()
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/logs")
def logs():
    p = C.LOGS_DIR / "dashboard.log"
    if not p.exists():
        return {"log": ""}
    tail = p.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
    return {"log": "\n".join(tail)}


@app.get("/api/schedule")
def get_schedule():
    cfg = C.load()
    return {"schedule_times": cfg.get("schedule_times", ["11:00", "19:00"])}


@app.post("/api/schedule")
def set_schedule(times: list[str] = ["11:00", "19:00"]):
    cfg = C.load()
    cfg["schedule_times"] = times
    C.save(cfg)
    return {"ok": True, "schedule_times": times}
