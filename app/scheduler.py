"""Daily pipeline: generate clip -> caption -> post IG; scheduler 11:00 & 19:00."""
import threading
from datetime import datetime
from pathlib import Path

from . import captions, config as C, publisher, vids_worker

# 11-minute cooldown scheduler state (thread-safe via lock)
_jobs = {}
_lock = threading.Lock()


def run_pipeline(gender: str, post: bool = True) -> dict:
    """Generate one clip for gender ('girls'|'boys'), caption + optional IG post.
    Runs in a worker thread; safe to call from FastAPI background task.
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = Path(C.ROOT / "videos" / f"reel_{gender}_{ts}.mp4")
    result = {"started": ts, "gender": gender, "steps": {}}

    cfg = C.load()
    prompts = cfg.get("vids_prompts", {})
    prompt = prompts.get(gender) or prompts.get("default")
    if not prompt:
        result["steps"]["generate"] = "fail: koi prompt configured nahi hai"
        _record(result)
        return result

    # Step 1: generate
    try:
        C.log(f"[pipeline] video generation shuru ({gender})")
        r = vids_worker.generate_blocking(prompt, out_path, headless=False)
        result["steps"]["generate"] = {"ok": True, "file": r["file"]}
    except Exception as e:
        C.log(f"[pipeline] generation FAIL: {e}")
        result["steps"]["generate"] = {"ok": False, "error": str(e)}
        _record(result)
        return result

    # Step 2: caption
    cap = captions.generate(captions.hints_for_gender(gender))
    result["steps"]["caption"] = cap

    # Step 3: post
    if not post:
        result["steps"]["post"] = "skipped (post=false)"
        _record(result)
        return result
    try:
        C.log("[pipeline] IG post shuru")
        media_id = publisher.post_reel(out_path, cap, cfg)
        result["steps"]["post"] = {"ok": True, "media_id": media_id}
        C.log(f"[pipeline] PUBLISHED: {media_id}")
    except Exception as e:
        C.log(f"[pipeline] IG post FAIL: {e}")
        result["steps"]["post"] = {"ok": False, "error": str(e)}

    _record(result)
    return result


def _record(result: dict) -> None:
    with _lock:
        state = C.load_state()
        state.setdefault("jobs", []).insert(0, result)
        state["jobs"] = state["jobs"][:50]
        C.save_state(state)


# ---------------- Scheduler ----------------
def start_scheduler():
    """Background daemon thread: daily 11:00 & 19:00 IST runs (alternating gender)."""
    def loop():
        cfg = C.load()
        targets = set(cfg.get("schedule_times", ["11:00", "19:00"]))
        fired = set()  # (date, time) pairs
        job_count = 0
        while True:
            import time
            now = datetime.now()
            key = now.strftime("%H:%M")
            day = now.strftime("%Y-%m-%d")
            if key in targets and (day, key) not in fired and now.second < 50:
                fired.add((day, key))
                gender = "girls" if job_count % 2 == 0 else "boys"
                job_count += 1
                C.log(f"[scheduler] {key} run -> {gender}")
                try:
                    run_pipeline(gender, post=True)
                except Exception as e:
                    C.log(f"[scheduler] pipeline error: {e}")
            time.sleep(max(1, 60 - now.second + 1))

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
