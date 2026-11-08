"""Long video → Short clips extraction (30s-60s) using yt-dlp + ffmpeg."""
import subprocess
import uuid
import shutil
from pathlib import Path

from . import config as C


def _ffmpeg_bin() -> str:
    """imageio-ffmpeg se ffmpeg exe path nikaalein (Windows pe PATH mein hamesha nahi hota)."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _yt_dlp_bin() -> str:
    """yt-dlp exe ya python -m yt_dlp fallback."""
    yt = shutil.which("yt-dlp")
    if yt:
        return yt
    return None  # hum caller mein python -m yt_dlp use karenge


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    # Windows pe list command ko string mein convert karna surakshit hai subprocess ke liye
    return subprocess.run(cmd, capture_output=True, text=True)


def _run_yt_dlp(args: list[str]) -> subprocess.CompletedProcess:
    """yt-dlp ko python module ke taur par chalaaye taaki PATH issue na aaye."""
    import sys
    return subprocess.run(
        [sys.executable, "-m", "yt_dlp"] + args,
        capture_output=True, text=True
    )


def _ffprobe(path: Path) -> str:
    ff = _ffmpeg_bin()
    # ffprobe same folder mein hota hai ffmpeg ke saath
    import os
    fprobe = ff.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe")
    if not os.path.exists(fprobe):
        fprobe = "ffprobe"
    return subprocess.run(
        [fprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True
    )


def extract_clips(video_url: str, min_sec: int = 30, max_sec: int = 60) -> dict:
    """
    Download long video, cut into short clips at scene changes,
    generate thumbnails. Returns clip list with local paths.
    """
    C.VIDEOS_DIR.mkdir(exist_ok=True)
    C.CLIPS_DIR.mkdir(exist_ok=True)

    job_id = str(uuid.uuid4())[:8]
    source_path = C.VIDEOS_DIR / f"source_{job_id}.mp4"

    # 1. Download long video (best mp4 <= 1080p)
    C.log(f"[clipper] downloading: {video_url}")
    dl = _run_yt_dlp([
        "-f", "mp4[height<=1080]/best", "-o", str(source_path),
        "--no-playlist", video_url
    ])
    if dl.returncode != 0 or not source_path.exists():
        raise RuntimeError(f"Download failed: {dl.stderr[-500:]}")

    # 2. Get duration
    probe = _ffprobe(source_path)
    try:
        duration = float(probe.stdout.strip())
    except Exception:
        duration = 0.0

    # 3. Detect scene changes for natural cut points
    ff = _ffmpeg_bin()
    scene_cmd = [
        ff, "-y", "-i", str(source_path),
        "-vf", "select='gt(scene,0.35)',showinfo",
        "-f", "null", "-"
    ]
    sc = _run(scene_cmd)
    # parse showinfo timestamps (seconds)
    cuts = [0.0]
    for line in sc.stderr.splitlines():
        if "pts_time" in line:
            try:
                t = float(line.split("pts_time:")[1].split(" ")[0])
                cuts.append(round(t, 2))
            except Exception:
                pass
    cuts.append(duration)
    cuts = sorted(set(cuts))

    # 4. Build clips 30s-60s between scene changes
    clips = []
    i = 0
    while i < len(cuts) - 1:
        start = cuts[i]
        # find end within min_sec..max_sec
        end = start
        j = i + 1
        while j < len(cuts) and cuts[j] - start < min_sec:
            j += 1
        if j < len(cuts):
            end = cuts[j]
        else:
            end = duration
        if end - start < min_sec:
            break
        if end - start > max_sec:
            end = start + max_sec

        clip_id = f"{job_id}_{len(clips)}"
        clip_path = C.CLIPS_DIR / f"{clip_id}.mp4"
        thumb_path = C.CLIPS_DIR / f"{clip_id}.jpg"

        cut_cmd = [
            ff, "-y", "-ss", str(start), "-to", str(end), "-i", str(source_path),
            "-c", "copy", "-avoid_negative_ts", "1", str(clip_path)
        ]
        _run(cut_cmd)

        thumb_cmd = [
            ff, "-y", "-ss", str(start + 1), "-i", str(source_path),
            "-vframes", "1", "-vf", "scale=320:-1", str(thumb_path)
        ]
        _run(thumb_cmd)

        clips.append({
            "id": clip_id,
            "file": str(clip_path),
            "thumb": str(thumb_path) if thumb_path.exists() else None,
            "start": round(start, 1),
            "end": round(end, 1),
            "duration": round(end - start, 1),
        })
        i = j + 1

    C.log(f"[clipper] {len(clips)} clips extracted from {duration:.0f}s video")

    return {
        "job_id": job_id,
        "source_file": str(source_path),
        "duration": round(duration, 1),
        "clips": clips,
    }


def get_clip_file(clip_id: str) -> Path | None:
    for p in C.CLIPS_DIR.glob(f"{clip_id}.*"):
        if p.suffix == ".mp4":
            return p
    return None
