"""Direct local MP4 pipeline worker orchestrating BYOK scripts, stock footage / Pillow editorial cards, Edge TTS, royalty-free BGM, official mpt check, and FFmpeg."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from PIL import Image, ImageDraw, ImageFont

from apps.api.config import (
    BGM_DIR,
    JOBS_STORE_PATH,
    VIDEOS_DIR,
    get_env_value,
    is_allowed_outbound_url,
    safe_resolve,
    slugify_topic,
)
from apps.api.services.llm_router import generate_script, prepare_edited_script

_JOBS_LOCK = threading.Lock()
_JOBS: Dict[str, Dict[str, Any]] = {}


def _load_persisted_jobs() -> None:
    if not JOBS_STORE_PATH.is_file():
        return
    try:
        raw = json.loads(JOBS_STORE_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            _JOBS.update(raw)
    except Exception:
        pass


def _persist_jobs() -> None:
    try:
        # Keep last 40 jobs to keep store compact
        items = sorted(_JOBS.items(), key=lambda kv: kv[1].get("created_at", ""), reverse=True)[:40]
        JOBS_STORE_PATH.write_text(json.dumps(dict(items), indent=2), encoding="utf-8")
    except Exception:
        pass


_load_persisted_jobs()


def is_mpt_installed() -> bool:
    return importlib.util.find_spec("mpt") is not None


def is_edge_tts_installed() -> bool:
    return importlib.util.find_spec("edge_tts") is not None


def get_ffmpeg_path() -> Optional[str]:
    return shutil.which("ffmpeg")


def _dimensions_for_ratio(aspect_ratio: str) -> tuple[int, int]:
    if aspect_ratio == "16:9":
        return (1280, 720)
    if aspect_ratio == "1:1":
        return (1080, 1080)
    return (720, 1280)  # Fast, crisp 9:16 H.264 default for local rendering


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _render_editorial_scene_png(
    out_path: Path,
    topic: str,
    scene_text: str,
    scene_idx: int,
    total_scenes: int,
    width: int,
    height: int,
    subtitles_mode: str,
) -> None:
    """Render a crisp Editorial Cream & Crimson scene frame using Pillow."""
    bg = "#FAF7F2"
    ink = "#18181B"
    crimson = "#DC2626"
    amber = "#D97706"
    card_bg = "#FFFFFF"
    muted = "#52525B"

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    pad = max(36, width // 14)

    # Subtle margin frame lines
    draw.rectangle([pad // 2, pad // 2, width - pad // 2, height - pad // 2], outline="#E4DED3", width=2)

    # Masthead
    f_mono = _load_font(max(18, width // 36), bold=True)
    draw.rectangle([pad, pad, pad + 34, pad + 34], fill=crimson, outline=ink, width=2)
    draw.text((pad + 10, pad + 6), "R", fill="#FFFFFF", font=_load_font(20, bold=True))
    draw.text((pad + 46, pad + 8), "REPLACE / STUDIO", fill=ink, font=f_mono)
    counter = f"{scene_idx + 1:02d} / {total_scenes:02d}"
    cb = draw.textbbox((0, 0), counter, font=f_mono)
    draw.text((width - pad - (cb[2] - cb[0]), pad + 8), counter, fill=crimson, font=f_mono)

    # Progress bar segments
    bar_y = pad + 54
    seg_gap = 8
    total_bar_w = width - pad * 2
    seg_w = max(20, (total_bar_w - seg_gap * (total_scenes - 1)) // max(1, total_scenes))
    for i in range(total_scenes):
        x0 = pad + i * (seg_w + seg_gap)
        color = amber if i < scene_idx else (crimson if i == scene_idx else "#E4DED3")
        draw.rectangle([x0, bar_y, x0 + seg_w, bar_y + 8], fill=color)

    # Main editorial card with hard offset shadow
    card_top = bar_y + 42
    card_bottom = height - pad - (170 if height >= width else 110)
    shadow_off = 8
    draw.rectangle([pad + shadow_off, card_top + shadow_off, width - pad + shadow_off, card_bottom + shadow_off], fill=ink)
    draw.rectangle([pad, card_top, width - pad, card_bottom], fill=card_bg, outline=ink, width=3)

    # Crimson pill badge
    badge_label = "HOOK" if scene_idx == 0 else ("TAKEAWAY" if scene_idx == total_scenes - 1 else f"POINT 0{scene_idx}")
    f_badge = _load_font(max(16, width // 40), bold=True)
    bb = draw.textbbox((0, 0), badge_label, font=f_badge)
    bw = (bb[2] - bb[0]) + 32
    bh = (bb[3] - bb[1]) + 18
    bx = pad + 32
    by = card_top + 32
    draw.rectangle([bx, by, bx + bw, by + bh], fill=crimson, outline=ink, width=2)
    draw.text((bx + 16, by + 7), badge_label, fill="#FFFFFF", font=f_badge)

    # Topic eyebrow
    f_topic = _load_font(max(17, width // 38), bold=True)
    topic_lines = _wrap_text(draw, topic.upper(), f_topic, width - pad * 2 - 64)[:2]
    ty = by + bh + 22
    for ln in topic_lines:
        draw.text((pad + 32, ty), ln, fill=amber, font=f_topic)
        ty += max(26, width // 28)

    # Crimson vertical bar beside main narration text
    body_top = ty + 26
    font_size = max(28, min(46, width // 17))
    f_body = _load_font(font_size, bold=True)
    body_lines = _wrap_text(draw, scene_text, f_body, width - pad * 2 - 104)[:7]
    line_h = int(font_size * 1.32)
    draw.rectangle([pad + 32, body_top, pad + 40, body_top + max(60, len(body_lines) * line_h)], fill=crimson)
    for i, ln in enumerate(body_lines):
        draw.text((pad + 58, body_top + i * line_h), ln, fill=ink, font=f_body)

    # Optional caption capsule at bottom
    if subtitles_mode != "off":
        cap_bg = ink if subtitles_mode == "bold_karaoke" else "#FFFFFF"
        cap_fg = "#FFFFFF" if subtitles_mode == "bold_karaoke" else ink
        cap_h = 64
        cap_y = height - pad - cap_h - 42
        draw.rectangle([pad, cap_y, width - pad, cap_y + cap_h], fill=cap_bg, outline=ink, width=3)
        snippet = scene_text if len(scene_text) <= 58 else scene_text[:55].rsplit(" ", 1)[0] + "..."
        f_cap = _load_font(max(18, width // 36), bold=True)
        draw.text((pad + 22, cap_y + 18), snippet, fill=amber if subtitles_mode == "bold_karaoke" else cap_fg, font=f_cap)

    # Mandatory brand tagline footer
    f_foot = _load_font(max(14, width // 48), bold=False)
    tagline = "Everything can be replaced, but not RePlace."
    tb = draw.textbbox((0, 0), tagline, font=f_foot)
    draw.text(((width - (tb[2] - tb[0])) // 2, height - pad - 24), tagline, fill=muted, font=f_foot)

    img.save(out_path, format="PNG")


def _try_fetch_stock_clip(keywords: List[str], source: str, aspect_ratio: str, dest_mp4: Path) -> bool:
    """Optionally download a royalty-free stock clip from Pexels or Pixabay when API key is present."""
    query = " ".join(keywords[:2]) or "minimal workspace"
    orientation = "portrait" if aspect_ratio == "9:16" else ("landscape" if aspect_ratio == "16:9" else "square")

    if source == "pexels":
        key = get_env_value("PEXELS_API_KEY")
        if not key:
            return False
        url = "https://api.pexels.com/videos/search"
        if not is_allowed_outbound_url(url):
            return False
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(url, headers={"Authorization": key}, params={"query": query, "orientation": orientation, "per_page": 1})
                r.raise_for_status()
                vids = r.json().get("videos") or []
                if not vids:
                    return False
                files = vids[0].get("video_files") or []
                mp4_files = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link")]
                if not mp4_files:
                    return False
                mp4_files.sort(key=lambda f: f.get("width", 9999))
                dl_url = mp4_files[0]["link"]
                dl = client.get(dl_url, timeout=25.0)
                if dl.status_code == 200 and len(dl.content) > 10000:
                    dest_mp4.write_bytes(dl.content)
                    return True
        except Exception:
            return False

    if source == "pixabay":
        key = get_env_value("PIXABAY_API_KEY")
        if not key:
            return False
        url = "https://pixabay.com/api/videos/"
        if not is_allowed_outbound_url(url):
            return False
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(url, params={"key": key, "q": query, "per_page": 3})
                r.raise_for_status()
                hits = r.json().get("hits") or []
                if not hits:
                    return False
                small = (hits[0].get("videos") or {}).get("small") or {}
                dl_url = small.get("url")
                if not dl_url:
                    return False
                dl = client.get(dl_url, timeout=25.0)
                if dl.status_code == 200 and len(dl.content) > 10000:
                    dest_mp4.write_bytes(dl.content)
                    return True
        except Exception:
            return False

    return False


def _synthesize_voiceover(script_text: str, voice_engine: str, out_audio: Path) -> bool:
    """Synthesize narration via Edge TTS if installed, else return False (silent track fallback)."""
    if voice_engine == "edge_tts" and is_edge_tts_installed():
        try:
            import edge_tts

            async def _run() -> None:
                comm = edge_tts.Communicate(script_text, voice="en-US-AndrewNeural")
                await comm.save(str(out_audio))

            asyncio.run(_run())
            return out_audio.is_file() and out_audio.stat().st_size > 500
        except Exception:
            return False

    if voice_engine == "elevenlabs":
        key = get_env_value("ELEVENLABS_API_KEY")
        if key:
            try:
                voice_id = "21m00Tcm4TlvDq8ikWAM"
                url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
                with httpx.Client(timeout=25.0) as client:
                    r = client.post(
                        url,
                        headers={"xi-api-key": key, "Content-Type": "application/json"},
                        json={"text": script_text[:1500], "model_id": "eleven_monolingual_v1"},
                    )
                    if r.status_code == 200 and len(r.content) > 1000:
                        out_audio.write_bytes(r.content)
                        return True
            except Exception:
                return False

    return False


def _get_audio_duration(ffmpeg_path: str, audio_path: Path) -> Optional[float]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not audio_path.is_file():
        return None
    try:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        val = float(res.stdout.strip())
        return val if val > 0.5 else None
    except Exception:
        return None


def _update_job(job_id: str, **fields: Any) -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job.update(fields)
        job["updated_at"] = datetime.now(timezone.utc).isoformat()
        _persist_jobs()


def _set_step(job_id: str, step_key: str, status: str, detail: str = "") -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        steps = job.setdefault("steps", {})
        steps[step_key] = {"status": status, "detail": detail}
        job["updated_at"] = datetime.now(timezone.utc).isoformat()
        _persist_jobs()


def _execute_single_job(job_id: str, override_script: Optional[str] = None) -> None:
    with _JOBS_LOCK:
        job = dict(_JOBS.get(job_id) or {})
    if not job:
        return

    topic = job["topic"]
    provider = job["llm_provider"]
    footage_source = job["footage_source"]
    voice_engine = job["voice_engine"]
    aspect_ratio = job["aspect_ratio"]
    subtitles_mode = job["subtitles_mode"]
    bgm_track = job.get("bgm_track") or ""

    ffmpeg = get_ffmpeg_path()
    if not ffmpeg:
        _update_job(job_id, status="failed", error="FFmpeg is not installed on PATH. Run .\\setup.ps1 first.", progress=0)
        return

    try:
        # ── Step 1: Script ────────────────────────────────────────────────
        _update_job(job_id, status="running", progress=10, current_step="1_script")
        _set_step(job_id, "1_script", "running", "Generating script...")

        if override_script:
            script_text, scenes, keywords = prepare_edited_script(topic, override_script)
            script_note = "Using your edited script for re-render."
            provider_used = "edited"
        else:
            res = generate_script(topic, provider=provider, aspect_ratio=aspect_ratio)
            script_text = res["script"]
            scenes = res["scenes"]
            keywords = res["keywords"]
            script_note = res.get("note", "")
            provider_used = res.get("provider_used", provider)

        if not scenes:
            scenes = [script_text or topic]

        _update_job(
            job_id,
            script=script_text,
            scenes=scenes,
            provider_used=provider_used,
            note=script_note,
            progress=25,
        )
        _set_step(job_id, "1_script", "done", f"{len(scenes)} visual beats ready ({provider_used})")

        width, height = _dimensions_for_ratio(aspect_ratio)
        with tempfile.TemporaryDirectory(prefix="replace_studio_") as tmp_dir:
            tmp = Path(tmp_dir)

            # ── Step 2: Stock Clips / Editorial Cards ─────────────────────
            _update_job(job_id, current_step="2_clips", progress=35)
            _set_step(job_id, "2_clips", "running", f"Preparing scenes ({footage_source})...")

            stock_clip = tmp / "stock.mp4"
            has_stock = _try_fetch_stock_clip(keywords, footage_source, aspect_ratio, stock_clip)
            frame_paths: List[Path] = []
            for idx, sc_text in enumerate(scenes):
                p = tmp / f"scene_{idx:02d}.png"
                _render_editorial_scene_png(p, topic, sc_text, idx, len(scenes), width, height, subtitles_mode)
                frame_paths.append(p)

            clip_detail = "Stock clip fetched" if has_stock else f"{len(frame_paths)} Editorial Cream scene cards rendered"
            _set_step(job_id, "2_clips", "done", clip_detail)
            _update_job(job_id, progress=50)

            # ── Step 3: Voiceover ─────────────────────────────────────────
            _update_job(job_id, current_step="3_voice", progress=58)
            _set_step(job_id, "3_voice", "running", f"Synthesizing voiceover ({voice_engine})...")

            vo_path = tmp / "voice.mp3"
            has_vo = _synthesize_voiceover(script_text, voice_engine, vo_path)
            vo_duration = _get_audio_duration(ffmpeg, vo_path) if has_vo else None
            total_duration = vo_duration if vo_duration else max(10.0, len(scenes) * 3.0)
            per_scene_dur = max(2.0, total_duration / max(1, len(frame_paths)))

            vo_detail = f"Narration ready ({total_duration:.1f}s)" if has_vo else f"Silent bed timing ({total_duration:.1f}s — install edge-tts for neural voice)"
            _set_step(job_id, "3_voice", "done", vo_detail)
            _update_job(job_id, progress=72)

            # ── Step 4: Subtitles & Royalty-Free BGM ──────────────────────
            _update_job(job_id, current_step="4_subtitles_bgm", progress=78)
            _set_step(job_id, "4_subtitles_bgm", "running", "Configuring captions & royalty-free BGM...")

            bgm_path: Optional[Path] = None
            if bgm_track and bgm_track.lower() not in ("none", "off", ""):
                try:
                    candidate = safe_resolve(BGM_DIR, bgm_track)
                    if candidate.is_file():
                        bgm_path = candidate
                except Exception:
                    bgm_path = None

            bgm_detail = f"BGM: {bgm_path.name}" if bgm_path else "No BGM (add CC0 MP3s to bgm/royalty-free/)"
            _set_step(job_id, "4_subtitles_bgm", "done", f"Subs: {subtitles_mode} • {bgm_detail}")
            _update_job(job_id, progress=85)

            # ── Step 5: Render Final MP4 ──────────────────────────────────
            _update_job(job_id, current_step="5_render", progress=90)
            _set_step(job_id, "5_render", "running", "Encoding H.264 MP4 with FFmpeg...")

            out_slug = f"{slugify_topic(topic)}-{job_id[:6]}"
            out_filename = f"{out_slug}.mp4"
            out_mp4 = VIDEOS_DIR / out_filename

            # Build scene concat file for smooth crisp Editorial Cream MP4
            concat_file = tmp / "concat.txt"
            lines: List[str] = []
            for p in frame_paths:
                escaped = str(p).replace("\\", "/").replace("'", "'\\''")
                lines.append(f"file '{escaped}'")
                lines.append(f"duration {per_scene_dur:.3f}")
            last_escaped = str(frame_paths[-1]).replace("\\", "/").replace("'", "'\\''")
            lines.append(f"file '{last_escaped}'")
            concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

            cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file)]
            if has_vo and bgm_path:
                cmd += [
                    "-i", str(vo_path),
                    "-stream_loop", "-1", "-i", str(bgm_path),
                    "-filter_complex", "[2:a]volume=0.14[bg];[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                    "-map", "0:v:0", "-map", "[aout]",
                ]
            elif has_vo:
                cmd += ["-i", str(vo_path), "-map", "0:v:0", "-map", "1:a:0"]
            elif bgm_path:
                cmd += ["-stream_loop", "-1", "-i", str(bgm_path), "-map", "0:v:0", "-map", "1:a:0", "-filter:a", "volume=0.3"]
            else:
                # Generate clean silent stereo track for universal player compatibility
                cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-map", "0:v:0", "-map", "1:a:0"]

            cmd += [
                "-t", f"{total_duration:.2f}",
                "-vf", f"scale={width}:{height},fps=30,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(out_mp4),
            ]

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if proc.returncode != 0 or not out_mp4.is_file():
                err_tail = (proc.stderr or "")[-400:]
                raise RuntimeError(f"FFmpeg render failed: {err_tail}")

        _set_step(job_id, "5_render", "done", f"Saved videos/{out_filename}")
        _update_job(
            job_id,
            status="completed",
            progress=100,
            current_step="done",
            video_filename=out_filename,
            video_url=f"/media/videos/{out_filename}",
            mpt_available=is_mpt_installed(),
        )
    except Exception as exc:
        _update_job(job_id, status="failed", error=str(exc), current_step="failed")


def _run_batch_worker(job_ids: List[str]) -> None:
    for jid in job_ids:
        _execute_single_job(jid)


def enqueue_studio_jobs(
    topic: str,
    batch_topics: List[str],
    llm_provider: str = "gemini",
    footage_source: str = "pexels",
    voice_engine: str = "edge_tts",
    aspect_ratio: str = "9:16",
    subtitles_mode: str = "bold_karaoke",
    bgm_track: str = "",
) -> Dict[str, Any]:
    all_topics = []
    if topic and topic.strip():
        all_topics.append(topic.strip())
    for bt in batch_topics or []:
        t = (bt or "").strip()
        if t and t not in all_topics:
            all_topics.append(t)

    if not all_topics:
        all_topics = ["Why Local-First AI Video Studios Win"]

    if aspect_ratio not in ("9:16", "16:9", "1:1"):
        aspect_ratio = "9:16"
    if subtitles_mode not in ("bold_karaoke", "clean_capsule", "off"):
        subtitles_mode = "bold_karaoke"

    job_ids: List[str] = []
    now = datetime.now(timezone.utc).isoformat()
    with _JOBS_LOCK:
        for t in all_topics:
            jid = uuid.uuid4().hex[:12]
            _JOBS[jid] = {
                "job_id": jid,
                "topic": t,
                "llm_provider": llm_provider,
                "footage_source": footage_source,
                "voice_engine": voice_engine,
                "aspect_ratio": aspect_ratio,
                "subtitles_mode": subtitles_mode,
                "bgm_track": bgm_track,
                "status": "queued",
                "progress": 0,
                "current_step": "queued",
                "script": "",
                "scenes": [],
                "video_url": None,
                "video_filename": None,
                "note": "",
                "error": None,
                "created_at": now,
                "updated_at": now,
                "steps": {
                    "1_script": {"status": "pending", "detail": "Waiting"},
                    "2_clips": {"status": "pending", "detail": "Waiting"},
                    "3_voice": {"status": "pending", "detail": "Waiting"},
                    "4_subtitles_bgm": {"status": "pending", "detail": "Waiting"},
                    "5_render": {"status": "pending", "detail": "Waiting"},
                },
            }
            job_ids.append(jid)
        _persist_jobs()

    worker = threading.Thread(target=_run_batch_worker, args=(job_ids,), daemon=True)
    worker.start()

    return {
        "job_id": job_ids[0],
        "job_ids": job_ids,
        "queued_count": len(job_ids),
    }


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def list_jobs(limit: int = 12) -> List[Dict[str, Any]]:
    with _JOBS_LOCK:
        items = sorted(_JOBS.values(), key=lambda j: j.get("created_at", ""), reverse=True)
        return [dict(j) for j in items[:limit]]


def regenerate_job(job_id: str, edited_script: str) -> Optional[Dict[str, Any]]:
    with _JOBS_LOCK:
        if job_id not in _JOBS:
            return None
        _JOBS[job_id]["status"] = "queued"
        _JOBS[job_id]["progress"] = 5
        _JOBS[job_id]["error"] = None
        _JOBS[job_id]["video_url"] = None
        _JOBS[job_id]["steps"] = {
            "1_script": {"status": "pending", "detail": "Re-applying edited script"},
            "2_clips": {"status": "pending", "detail": "Waiting"},
            "3_voice": {"status": "pending", "detail": "Waiting"},
            "4_subtitles_bgm": {"status": "pending", "detail": "Waiting"},
            "5_render": {"status": "pending", "detail": "Waiting"},
        }
        _persist_jobs()

    worker = threading.Thread(target=_execute_single_job, args=(job_id, edited_script), daemon=True)
    worker.start()
    return get_job(job_id)
