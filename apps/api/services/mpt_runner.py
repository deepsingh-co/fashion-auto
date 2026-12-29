"""Direct local MP4 pipeline worker orchestrating BYOK scripts, stock footage compositing / Editorial Cream motion cards, Gemini TTS & Edge TTS narration, loudnorm audio, royalty-free BGM, and FFmpeg."""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont

from apps.api.config import (
    JOBS_STORE_PATH,
    LEGACY_JOBS_STORE_PATH,
    get_env_value,
)
from apps.api.services.llm_router import generate_skill_scene_plan, prepare_edited_script
from apps.api.services.skill_dna import load_skill_dna
from apps.api.services.skill_renderer import render_skill_video

_JOBS_LOCK = threading.Lock()
_JOBS: Dict[str, Dict[str, Any]] = {}


def _load_persisted_jobs() -> None:
    source = JOBS_STORE_PATH if JOBS_STORE_PATH.is_file() else LEGACY_JOBS_STORE_PATH
    if not source.is_file():
        return
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            _JOBS.update(raw)
    except Exception:
        pass


def _persist_jobs() -> None:
    try:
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
    return (720, 1280)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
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


def _fit_body_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    max_height: int,
    start_size: int,
    min_size: int = 20,
) -> Tuple[Any, List[str], int]:
    """Scale body font down until all wrapped lines fit cleanly inside the card bounds."""
    for sz in range(start_size, min_size - 1, -2):
        font = _load_font(sz, bold=True)
        lines = _wrap_text(draw, text, font, max_width)
        line_h = int(sz * 1.32)
        if len(lines) * line_h <= max_height:
            return font, lines, line_h
    font = _load_font(min_size, bold=True)
    line_h = int(min_size * 1.32)
    max_lines = max(1, max_height // line_h)
    lines = _wrap_text(draw, text, font, max_width)[:max_lines]
    return font, lines, line_h


def _render_editorial_scene_png(
    out_path: Path,
    topic: str,
    scene_text: str,
    scene_idx: int,
    total_scenes: int,
    width: int,
    height: int,
    subtitles_mode: str,
    transparent_bg: bool = False,
) -> None:
    """Render a crisp Editorial Cream & Crimson scene frame (opaque card or RGBA overlay for stock clips)."""
    bg = (0, 0, 0, 0) if transparent_bg else "#FAF7F2"
    ink = "#18181B"
    crimson = "#DC2626"
    amber = "#D97706"
    card_bg = (255, 255, 255, 232) if transparent_bg else "#FFFFFF"
    muted = "#FAF7F2" if transparent_bg else "#52525B"
    head_fg = "#FFFFFF" if transparent_bg else ink

    img = Image.new("RGBA", (width, height), bg) if transparent_bg else Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    pad = max(34, min(width, height) // 16)
    is_landscape = width > height

    # Subtle margin frame lines on opaque editorial cards
    if not transparent_bg:
        draw.rectangle([pad // 2, pad // 2, width - pad // 2, height - pad // 2], outline="#E4DED3", width=2)

    # Masthead
    logo_sz = 34 if not is_landscape else 30
    f_mono = _load_font(max(16, min(width, height) // 38), bold=True)
    draw.rectangle([pad, pad, pad + logo_sz, pad + logo_sz], fill=crimson, outline=ink, width=2)
    draw.text((pad + logo_sz // 3 - 1, pad + 5), "R", fill="#FFFFFF", font=_load_font(max(16, logo_sz - 12), bold=True))
    draw.text((pad + logo_sz + 12, pad + 6), "REPLACE / STUDIO", fill=head_fg, font=f_mono)
    counter = f"{scene_idx + 1:02d} / {total_scenes:02d}"
    cb = draw.textbbox((0, 0), counter, font=f_mono)
    draw.text((width - pad - (cb[2] - cb[0]), pad + 6), counter, fill=amber if transparent_bg else crimson, font=f_mono)

    # Progress bar segments
    bar_y = pad + logo_sz + 18
    seg_gap = 8
    total_bar_w = width - pad * 2
    seg_w = max(20, (total_bar_w - seg_gap * (total_scenes - 1)) // max(1, total_scenes))
    for i in range(total_scenes):
        x0 = pad + i * (seg_w + seg_gap)
        color = amber if i < scene_idx else (crimson if i == scene_idx else ("#52525B" if transparent_bg else "#E4DED3"))
        draw.rectangle([x0, bar_y, x0 + seg_w, bar_y + 7], fill=color)

    # Compute non-overlapping vertical zones (works cleanly for 9:16, 16:9, and 1:1)
    footer_h = 34
    tagline_y = height - pad - 22
    cap_h = 58 if not is_landscape else 52
    cap_gap = 18
    cap_y = tagline_y - 16 - cap_h if subtitles_mode != "off" else tagline_y - 12
    card_bottom = (cap_y - cap_gap) if subtitles_mode != "off" else (tagline_y - footer_h)
    card_top = (bar_y + (int(height * 0.34) if (transparent_bg and not is_landscape) else 28))
    if card_bottom - card_top < 180:
        card_top = bar_y + 24

    # Main editorial card with hard offset shadow
    shadow_off = 8
    draw.rectangle(
        [pad + shadow_off, card_top + shadow_off, width - pad + shadow_off, card_bottom + shadow_off],
        fill=(24, 24, 27, 210) if transparent_bg else ink,
    )
    draw.rectangle([pad, card_top, width - pad, card_bottom], fill=card_bg, outline=ink, width=3)

    # Crimson pill badge
    badge_label = "HOOK" if scene_idx == 0 else ("TAKEAWAY" if scene_idx == total_scenes - 1 else f"POINT 0{scene_idx}")
    f_badge = _load_font(max(14, min(width, height) // 44), bold=True)
    bb = draw.textbbox((0, 0), badge_label, font=f_badge)
    bw = (bb[2] - bb[0]) + 28
    bh = (bb[3] - bb[1]) + 14
    bx = pad + 28
    by = card_top + 24
    draw.rectangle([bx, by, bx + bw, by + bh], fill=crimson, outline=ink, width=2)
    draw.text((bx + 14, by + 5), badge_label, fill="#FFFFFF", font=f_badge)

    # Topic eyebrow
    f_topic = _load_font(max(15, min(width, height) // 40), bold=True)
    topic_lines = _wrap_text(draw, topic.upper(), f_topic, width - pad * 2 - 56)[:2]
    ty = by + bh + 18
    for ln in topic_lines:
        draw.text((pad + 28, ty), ln, fill=amber, font=f_topic)
        ty += max(22, min(width, height) // 30)

    # Crimson vertical bar beside auto-fitted narration text
    body_top = ty + 20
    avail_h = max(60, card_bottom - body_top - 26)
    avail_w = width - pad * 2 - 96
    start_sz = 44 if not is_landscape else 38
    f_body, body_lines, line_h = _fit_body_text(draw, scene_text, avail_w, avail_h, start_size=start_sz, min_size=20)
    bar_h = max(50, len(body_lines) * line_h)
    draw.rectangle([pad + 28, body_top, pad + 36, min(card_bottom - 20, body_top + bar_h)], fill=crimson)
    for i, ln in enumerate(body_lines):
        draw.text((pad + 52, body_top + i * line_h), ln, fill=ink, font=f_body)

    # Optional caption capsule at bottom
    if subtitles_mode != "off":
        cap_bg = ink if subtitles_mode == "bold_karaoke" else "#FFFFFF"
        cap_fg = amber if subtitles_mode == "bold_karaoke" else ink
        draw.rectangle([pad, cap_y, width - pad, cap_y + cap_h], fill=cap_bg, outline=ink, width=3)
        max_chars = 82 if is_landscape else 52
        snippet = scene_text if len(scene_text) <= max_chars else scene_text[: max_chars - 3].rsplit(" ", 1)[0] + "..."
        f_cap = _load_font(max(16, min(width, height) // 40), bold=True)
        sb = draw.textbbox((0, 0), snippet, font=f_cap)
        sx = pad + 20
        sy = cap_y + max(8, (cap_h - (sb[3] - sb[1])) // 2 - 2)
        draw.text((sx, sy), snippet, fill=cap_fg, font=f_cap)

    # Mandatory brand tagline footer
    f_foot = _load_font(max(13, min(width, height) // 52), bold=False)
    tagline = "Everything can be replaced, but not RePlace."
    tb = draw.textbbox((0, 0), tagline, font=f_foot)
    draw.text(((width - (tb[2] - tb[0])) // 2, tagline_y), tagline, fill=muted, font=f_foot)

    img.save(out_path, format="PNG")


def _try_fetch_stock_clip(keywords: List[str], source: str, aspect_ratio: str, dest_mp4: Path) -> bool:
    """Download a royalty-free stock clip from Pexels or Pixabay when API key is configured."""
    if source == "editorial_cards":
        return False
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
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                r = client.get(url, headers={"Authorization": key}, params={"query": query, "orientation": orientation, "per_page": 2})
                r.raise_for_status()
                vids = r.json().get("videos") or []
                if not vids:
                    return False
                files = vids[0].get("video_files") or []
                mp4_files = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link") and int(f.get("width") or 0) >= 480]
                if not mp4_files:
                    return False
                mp4_files.sort(key=lambda f: abs(int(f.get("width") or 720) - 720))
                dl_url = mp4_files[0]["link"]
                dl = client.get(dl_url, timeout=30.0)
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
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                r = client.get(url, params={"key": key, "q": query, "per_page": 3})
                r.raise_for_status()
                hits = r.json().get("hits") or []
                if not hits:
                    return False
                videos = hits[0].get("videos") or {}
                chosen = videos.get("medium") or videos.get("small") or {}
                dl_url = chosen.get("url")
                if not dl_url:
                    return False
                dl = client.get(dl_url, timeout=30.0)
                if dl.status_code == 200 and len(dl.content) > 10000:
                    dest_mp4.write_bytes(dl.content)
                    return True
        except Exception:
            return False

    return False


def _pick_edge_voice(script_text: str) -> str:
    """Select an appropriate neural voice for Hindi/Hinglish vs English scripts."""
    if re.search(r"[\u0900-\u097F]", script_text or ""):
        return "hi-IN-MadhurNeural"
    hinglish_markers = {"hai", "nahi", "kya", "kaise", "aur", "liye", "aap", "mera", "bahut", "wala"}
    words = set(re.findall(r"[a-z]+", (script_text or "").lower()))
    if len(words.intersection(hinglish_markers)) >= 2:
        return "en-IN-PrabhatNeural"
    return "en-US-AndrewNeural"


def _synthesize_gemini_tts(script_text: str, out_audio: Path) -> Tuple[bool, str]:
    """Synthesize narration via Gemini TTS Interactions API (returns WAV/PCM -> MP3 via FFmpeg)."""
    key = get_env_value("GEMINI_API_KEY")
    if not key:
        return False, "GEMINI_API_KEY missing"
    tts_model = get_env_value("GEMINI_TTS_MODEL", "gemini-3.8-flash-lite-tts")
    tts_voice = get_env_value("GEMINI_TTS_VOICE", "Kore")
    url = "https://generativelanguage.googleapis.com/v1beta/interactions"
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    try:
        payload = {
            "model": tts_model,
            "input": [{
                "type": "user_input",
                "content": [{
                    "type": "text",
                    "text": script_text[:2000],
                    "annotations": [{"type": "speech_metadata", "style": "clear, engaging creator narration"}],
                }],
            }],
            "response_format": {"type": "audio", "mime_type": "audio/wav", "sample_rate": 24000},
            "generation_config": {"speech_config": [{"voice": tts_voice}]},
        }
        with httpx.Client(timeout=45.0) as client:
            r = client.post(url, headers=headers, json=payload)
            if r.status_code != 200:
                return False, f"Gemini TTS HTTP {r.status_code}"
            data = r.json()
            audio_b64 = ((data.get("output_audio") or {}).get("data")) or ""
            if not audio_b64:
                for out_item in (data.get("outputs") or []):
                    for part in (out_item.get("content") or []):
                        if isinstance(part, dict) and part.get("type") == "audio" and part.get("data"):
                            audio_b64 = part["data"]
                            break
            if not audio_b64:
                return False, "Gemini TTS returned no audio data"
            raw_wav = base64.b64decode(audio_b64)
            wav_path = out_audio.with_suffix(".wav")
            wav_path.write_bytes(raw_wav)
            ffmpeg = get_ffmpeg_path()
            if ffmpeg:
                subprocess.run(
                    [ffmpeg, "-y", "-i", str(wav_path), "-c:a", "libmp3lame", "-b:a", "128k", str(out_audio)],
                    capture_output=True,
                    timeout=30,
                )
            if out_audio.is_file() and out_audio.stat().st_size > 1000:
                return True, f"Gemini TTS ({tts_model}, voice={tts_voice})"
            return False, "FFmpeg conversion of Gemini TTS audio failed"
    except Exception as exc:
        return False, f"Gemini TTS error: {exc.__class__.__name__}"


def _synthesize_edge_tts(script_text: str, out_audio: Path) -> Tuple[bool, str]:
    if not is_edge_tts_installed():
        return False, "edge-tts not installed"
    try:
        import edge_tts

        voice = _pick_edge_voice(script_text)

        async def _run() -> None:
            comm = edge_tts.Communicate(script_text, voice=voice, rate="+4%")
            await comm.save(str(out_audio))

        asyncio.run(_run())
        if out_audio.is_file() and out_audio.stat().st_size > 500:
            return True, f"Edge TTS ({voice})"
        return False, "Edge TTS returned empty audio"
    except Exception as exc:
        return False, f"Edge TTS error: {exc.__class__.__name__}"


def _synthesize_voiceover(script_text: str, voice_engine: str, out_audio: Path) -> Tuple[bool, str]:
    """Synthesize narration with smart fallback chain and clear reporting."""
    engine = (voice_engine or "edge_tts").strip().lower()

    if engine == "gemini_tts":
        ok, label = _synthesize_gemini_tts(script_text, out_audio)
        if ok:
            return True, label
        # Fallback cleanly to Edge TTS
        ok2, label2 = _synthesize_edge_tts(script_text, out_audio)
        if ok2:
            return True, f"{label2} (fallback from {label})"
        return False, f"{label}; fallback failed ({label2})"

    if engine == "edge_tts":
        return _synthesize_edge_tts(script_text, out_audio)

    if engine == "elevenlabs":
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
                        return True, "ElevenLabs"
            except Exception:
                pass
        ok2, label2 = _synthesize_edge_tts(script_text, out_audio)
        if ok2:
            return True, f"{label2} (ElevenLabs key unavailable)"
        return False, "ElevenLabs key missing and Edge TTS unavailable"

    if engine == "voicestudio":
        # Probe local VoiceStudio server at port 3900; fallback cleanly to Edge TTS
        try:
            with httpx.Client(timeout=2.0) as client:
                r = client.get("http://127.0.0.1:3900/health")
                if r.status_code == 200:
                    tts_r = client.post("http://127.0.0.1:3900/api/tts", json={"text": script_text[:1500]}, timeout=30.0)
                    if tts_r.status_code == 200 and len(tts_r.content) > 1000:
                        out_audio.write_bytes(tts_r.content)
                        return True, "VoiceStudio Local"
        except Exception:
            pass
        ok2, label2 = _synthesize_edge_tts(script_text, out_audio)
        if ok2:
            return True, f"{label2} (VoiceStudio offline)"
        return False, "VoiceStudio offline and Edge TTS unavailable"

    return _synthesize_edge_tts(script_text, out_audio)


def _get_audio_duration(audio_path: Path) -> Optional[float]:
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


def _proportional_scene_durations(scenes: List[str], total_duration: float) -> List[float]:
    """Allocate scene durations proportionally to word counts so narration stays aligned."""
    weights = [max(3, len(s.split())) for s in scenes]
    total_w = float(sum(weights))
    durations = [max(1.8, (w / total_w) * total_duration) for w in weights]
    scale = total_duration / sum(durations)
    return [d * scale for d in durations]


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


def _build_scene_video_clip(
    ffmpeg: str,
    png_path: Path,
    out_mp4: Path,
    duration: float,
    width: int,
    height: int,
    scene_idx: int,
) -> None:
    """Render an individual Editorial Cream motion-card segment with gentle alternating zoom."""
    fps = 30
    frames = max(30, int(round(duration * fps)))
    # Subtle smooth zoom-in on even scenes, zoom-out on odd scenes (zero shaky jitter)
    if scene_idx % 2 == 0:
        z_expr = f"1+0.045*(on/{frames})"
    else:
        z_expr = f"1.045-0.045*(on/{frames})"
    vf = (
        f"scale={width * 2}:{height * 2},"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps},"
        f"format=yuv420p"
    )
    proc = subprocess.run(
        [ffmpeg, "-y", "-loop", "1", "-i", str(png_path), "-t", f"{duration:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-an", str(out_mp4)],
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"Scene clip encode failed: {(proc.stderr or '')[-300:]}")


def _blank_steps() -> Dict[str, Dict[str, str]]:
    return {
        "1_dna": {"status": "pending", "detail": "Waiting for skill"},
        "2_plan": {"status": "pending", "detail": "Waiting"},
        "3_voice": {"status": "pending", "detail": "Waiting"},
        "4_visuals": {"status": "pending", "detail": "Waiting"},
        "5_audio": {"status": "pending", "detail": "Waiting"},
        "6_render": {"status": "pending", "detail": "Waiting"},
    }


def _execute_single_job(job_id: str, override_script: Optional[str] = None) -> None:
    with _JOBS_LOCK:
        job = dict(_JOBS.get(job_id) or {})
    if not job:
        return

    skill_id = job.get("skill_id") or "crimson-editorial-reel"
    topic = job["topic"]
    provider = job.get("llm_provider", "gemini")
    voice_engine = job.get("voice_engine", "edge_tts")
    aspect_ratio = job.get("aspect_ratio", "9:16")
    subtitles_mode = job.get("subtitles_mode", "bold_karaoke")
    bgm_track = job.get("bgm_track") or ""
    render_quality = job.get("render_quality", "full_1080p")
    language = job.get("language", "hinglish")
    ai_visuals_mode = job.get("ai_visuals_mode", "skill_code_plus_ai")

    ffmpeg = get_ffmpeg_path()
    if not ffmpeg:
        _update_job(job_id, status="failed", error="FFmpeg is not installed on PATH. Run .\\setup.ps1 first.", progress=0)
        return

    try:
        # ── STAGE 1: Load Skill DNA (SKILL.md) ────────────────────────────
        _update_job(job_id, status="running", progress=8, current_step="1_dna")
        _set_step(job_id, "1_dna", "running", f"Loading SKILL.md for '{skill_id}'...")

        skill_dna = load_skill_dna(skill_id)
        md_tag = "local SKILL.md" if skill_dna.has_local_skill_md else "curated blueprint"
        _update_job(
            job_id,
            skill_id=skill_dna.skill_id,
            skill_title=skill_dna.title,
            archetype=skill_dna.archetype,
            style_variant=skill_dna.style_variant,
            dna_tags=skill_dna.dna_tags,
            progress=16,
        )
        _set_step(
            job_id,
            "1_dna",
            "done",
            f"{skill_dna.title} • {skill_dna.archetype} ({md_tag})",
        )

        # ── STAGE 2: Skill-Locked Director Script & Scene JSON ────────────
        _update_job(job_id, current_step="2_plan", progress=22)
        _set_step(job_id, "2_plan", "running", f"Generating JSON Scene Plan via {provider.upper()}...")

        existing_plan = job.get("scene_plan")
        if override_script and isinstance(existing_plan, dict) and existing_plan.get("scenes"):
            clean_script, edited_beats, _ = prepare_edited_script(topic, override_script)
            updated_plan = json.loads(json.dumps(existing_plan))
            scenes_list = updated_plan["scenes"]
            for i, sc in enumerate(scenes_list):
                if i < len(edited_beats):
                    sc["narration"] = edited_beats[i]
            if len(edited_beats) > len(scenes_list):
                scenes_list[-1]["narration"] = " ".join(edited_beats[len(scenes_list) - 1 :])
            scene_plan = updated_plan
            master_prompt = job.get("master_skill_prompt") or ""
            provider_used = "edited"
            plan_note = f"Re-rendering '{skill_dna.title}' with your edited script."
            script_text = clean_script
        else:
            plan_res = generate_skill_scene_plan(
                topic=topic,
                skill_dna=skill_dna,
                language=language,
                aspect_ratio=aspect_ratio,
                provider=provider,
            )
            scene_plan = plan_res["scene_plan"]
            master_prompt = plan_res["master_skill_prompt"]
            provider_used = plan_res["provider_used"]
            plan_note = plan_res["note"]
            script_text = " ".join(sc.get("narration", "") for sc in scene_plan.get("scenes", [])).strip()

        upload_pkg = scene_plan.get("upload_package") or {}
        _update_job(
            job_id,
            script=script_text,
            scenes=[sc.get("narration", "") for sc in scene_plan.get("scenes", [])],
            scene_plan=scene_plan,
            master_skill_prompt=master_prompt,
            upload_package=upload_pkg,
            provider_used=provider_used,
            note=plan_note,
            progress=32,
        )
        _set_step(
            job_id,
            "2_plan",
            "done",
            f"{len(scene_plan.get('scenes', []))} skill-locked scenes ({provider_used})",
        )

        # ── STAGES 3–6: Audio-First Skill Renderer ────────────────────────
        def _on_stage(step_key: str, st: str, detail: str, pct: int) -> None:
            _set_step(job_id, step_key, st, detail)
            _update_job(job_id, current_step=step_key, progress=pct)

        render_meta = render_skill_video(
            job_id=job_id,
            topic=topic,
            skill_dna=skill_dna,
            scene_plan=scene_plan,
            aspect_ratio=aspect_ratio,
            render_quality=render_quality,
            language=language,
            voice_engine=voice_engine,
            subtitles_mode=subtitles_mode,
            ai_visuals_mode=ai_visuals_mode,
            bgm_track=bgm_track,
            on_stage=_on_stage,
        )

        _update_job(
            job_id,
            status="completed",
            progress=100,
            current_step="done",
            video_filename=render_meta["video_filename"],
            video_url=render_meta["video_url"],
            duration_sec=render_meta["duration_sec"],
            has_voiceover=render_meta["has_voiceover"],
            voice_used=render_meta["voice_used"],
            render_engine=render_meta["render_engine"],
            render_resolution=render_meta["render_resolution"],
            render_fps=render_meta["render_fps"],
            audio_lufs=render_meta["audio_lufs"],
            sfx_count=render_meta["sfx_count"],
            ai_props_generated=render_meta["ai_props_generated"],
            ass_burned=render_meta["ass_burned"],
            captions_file=render_meta["captions_file"],
            mpt_available=is_mpt_installed(),
        )
    except Exception as exc:
        _update_job(job_id, status="failed", error=str(exc), current_step="failed")


def _run_batch_worker(job_ids: List[str]) -> None:
    for jid in job_ids:
        _execute_single_job(jid)


def enqueue_studio_jobs(
    skill_id: str,
    topic: str,
    batch_topics: List[str],
    llm_provider: str = "gemini",
    footage_source: str = "pexels",
    voice_engine: str = "edge_tts",
    aspect_ratio: str = "9:16",
    subtitles_mode: str = "bold_karaoke",
    bgm_track: str = "",
    render_quality: str = "full_1080p",
    language: str = "hinglish",
    ai_visuals_mode: str = "skill_code_plus_ai",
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
                "skill_id": skill_id,
                "skill_title": skill_id,
                "topic": t,
                "llm_provider": llm_provider,
                "footage_source": footage_source,
                "voice_engine": voice_engine,
                "aspect_ratio": aspect_ratio,
                "subtitles_mode": subtitles_mode,
                "bgm_track": bgm_track,
                "render_quality": render_quality,
                "language": language,
                "ai_visuals_mode": ai_visuals_mode,
                "status": "queued",
                "progress": 0,
                "current_step": "queued",
                "script": "",
                "scenes": [],
                "scene_plan": None,
                "master_skill_prompt": "",
                "upload_package": None,
                "render_engine": None,
                "render_resolution": None,
                "video_url": None,
                "video_filename": None,
                "note": "",
                "error": None,
                "created_at": now,
                "updated_at": now,
                "steps": _blank_steps(),
            }
            job_ids.append(jid)
        _persist_jobs()

    worker = threading.Thread(target=_run_batch_worker, args=(job_ids,), daemon=True)
    worker.start()

    return {
        "job_id": job_ids[0],
        "job_ids": job_ids,
        "skill_id": skill_id,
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
        _JOBS[job_id]["steps"] = _blank_steps()
        _JOBS[job_id]["steps"]["2_plan"]["detail"] = "Re-applying edited script"
        _persist_jobs()

    worker = threading.Thread(target=_execute_single_job, args=(job_id, edited_script), daemon=True)
    worker.start()
    return get_job(job_id)
