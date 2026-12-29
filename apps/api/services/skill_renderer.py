"""RePlace v2.5 — Skill-Driven Video Render Engine.

Audio-first per-scene narration + word-level timestamps + optional BYOK AI visual props +
frame-accurate Headless Chromium HTML/Canvas/Three.js capture -> FFmpeg H.264 1080p MP4
with procedural SFX, royalty-free BGM ducking (-18 dB), -14 LUFS loudness mastering,
and skill-specific .ass karaoke captions.
"""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFont

from apps.api.config import (
    BGM_DIR,
    DATA_DIR,
    ROOT_DIR,
    VIDEOS_DIR,
    get_env_value,
    safe_resolve,
    slugify_topic,
)
from apps.api.services.skill_dna import SkillDNA

TEMPLATES_DIR = ROOT_DIR / "apps" / "render_templates"
FONTS_DIR = TEMPLATES_DIR / "fonts"
SFX_DIR = TEMPLATES_DIR / "sfx"
CAPTURE_SCRIPT = TEMPLATES_DIR / "chromium_capture.py"
CAPTIONS_ARCHIVE_DIR = DATA_DIR / "captions"
CAPTIONS_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

ARCHETYPE_TEMPLATE_MAP = {
    "meanwhile_mayank": "meanwhile_mayank.html",
    "paise_decode": "paise_decode.html",
    "crime_dossier": "crime_dossier.html",
    "dev_neobrutalist": "dev_neobrutalist.html",
    "animated_2d_story": "animated_2d_story.html",
    "voxel_3d": "voxel_3d.html",
}

BEAT_PAUSE_SEC = 0.18


def _get_ffmpeg() -> Optional[str]:
    return shutil.which("ffmpeg")


def _get_ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def _ensure_sfx_files() -> Dict[str, Path]:
    try:
        from apps.render_templates.sfx_gen import ensure_sfx_assets

        return ensure_sfx_assets(SFX_DIR)
    except Exception:
        out: Dict[str, Path] = {}
        for name in ("whoosh", "pop", "stamp_slam", "split_flap", "typewriter", "suspense_hit"):
            p = SFX_DIR / f"{name}.wav"
            if p.is_file():
                out[name] = p
        return out


def _dimensions_for_quality(aspect_ratio: str, render_quality: str) -> Tuple[int, int, int, int, str]:
    """Return (width, height, fps, crf, preset)."""
    is_draft = render_quality == "draft_720p"
    if aspect_ratio == "16:9":
        w, h = (1280, 720) if is_draft else (1920, 1080)
    elif aspect_ratio == "1:1":
        w, h = (720, 720) if is_draft else (1080, 1080)
    else:
        w, h = (720, 1280) if is_draft else (1080, 1920)
    return (w, h, 24 if is_draft else 30, 23 if is_draft else 18, "veryfast" if is_draft else "medium")


def _probe_audio_duration(path: Path) -> Optional[float]:
    ffprobe = _get_ffprobe()
    if not ffprobe or not path.is_file():
        return None
    try:
        res = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        val = float((res.stdout or "").strip())
        return val if val > 0.15 else None
    except Exception:
        return None


def _measure_lufs(ffmpeg: str, media_path: Path) -> Optional[float]:
    try:
        res = subprocess.run(
            [ffmpeg, "-i", str(media_path), "-af", "ebur128=framelog=verbose", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        txt = res.stderr or ""
        m = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", txt)
        if m:
            return float(m[-1])
    except Exception:
        pass
    return None


def _pick_edge_voice(text: str, language: str = "hinglish") -> str:
    if re.search(r"[\u0900-\u097F]", text or ""):
        return "hi-IN-MadhurNeural"
    if language == "hinglish":
        return "en-IN-PrabhatNeural"
    hinglish_markers = {"hai", "nahi", "kya", "kaise", "aur", "liye", "aap", "mera", "bahut", "wala", "yaar"}
    words = set(re.findall(r"[a-z]+", (text or "").lower()))
    if len(words.intersection(hinglish_markers)) >= 2:
        return "en-IN-PrabhatNeural"
    return "en-US-AndrewNeural"


def _proportional_word_timings(text: str, duration_sec: float) -> List[Dict[str, Any]]:
    tokens = [w for w in (text or "").split() if w]
    if not tokens:
        return []
    weights = [max(2, len(re.sub(r"[^A-Za-z0-9]", "", w))) for w in tokens]
    total_w = float(sum(weights))
    usable = max(0.4, duration_sec)
    cursor = 0.0
    out: List[Dict[str, Any]] = []
    for w, wt in zip(tokens, weights):
        d = max(0.08, (wt / total_w) * usable)
        out.append({"word": w, "start": round(cursor, 3), "end": round(cursor + d, 3)})
        cursor += d
    # Normalize last word end
    if out:
        scale = usable / out[-1]["end"]
        for item in out:
            item["start"] = round(item["start"] * scale, 3)
            item["end"] = round(item["end"] * scale, 3)
    return out


def _synthesize_scene_edge_tts(text: str, out_mp3: Path, language: str) -> Tuple[bool, List[Dict[str, Any]], str]:
    if importlib.util.find_spec("edge_tts") is None:
        return False, [], "edge-tts not installed"
    try:
        import edge_tts

        voice = _pick_edge_voice(text, language)
        word_events: List[Dict[str, Any]] = []

        async def _run() -> None:
            comm = edge_tts.Communicate(text, voice=voice, rate="+4%", boundary="WordBoundary")
            chunks: List[bytes] = []
            async for ev in comm.stream():
                etype = ev.get("type")
                if etype == "audio":
                    chunks.append(ev.get("data", b""))
                elif etype == "WordBoundary":
                    start_s = float(ev.get("offset", 0)) / 10_000_000.0
                    dur_s = max(0.06, float(ev.get("duration", 1000000)) / 10_000_000.0)
                    word = str(ev.get("text") or "").strip()
                    if word:
                        word_events.append({"word": word, "start": round(start_s, 3), "end": round(start_s + dur_s, 3)})
            if chunks:
                out_mp3.write_bytes(b"".join(chunks))

        asyncio.run(_run())
        if out_mp3.is_file() and out_mp3.stat().st_size > 400:
            return True, word_events, f"Edge TTS ({voice})"
        return False, [], "Edge TTS empty output"
    except Exception as exc:
        return False, [], f"Edge TTS unavailable ({exc.__class__.__name__})"


def _synthesize_scene_gemini_tts(text: str, out_mp3: Path, ffmpeg: str) -> Tuple[bool, str]:
    key = get_env_value("GEMINI_API_KEY")
    if not key:
        return False, "GEMINI_API_KEY missing"
    tts_model = get_env_value("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview")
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
                    "text": text[:1000],
                    "annotations": [{"type": "speech_metadata", "style": "crisp engaging short-form narrator"}],
                }],
            }],
            "response_format": {"type": "audio", "mime_type": "audio/wav", "sample_rate": 24000},
            "generation_config": {"speech_config": [{"voice": tts_voice}]},
        }
        with httpx.Client(timeout=35.0) as client:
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
                return False, "Gemini TTS returned no audio"
            wav_tmp = out_mp3.with_suffix(".wav")
            wav_tmp.write_bytes(base64.b64decode(audio_b64))
            subprocess.run(
                [ffmpeg, "-y", "-i", str(wav_tmp), "-c:a", "libmp3lame", "-b:a", "128k", str(out_mp3)],
                capture_output=True,
                timeout=30,
            )
            if out_mp3.is_file() and out_mp3.stat().st_size > 600:
                return True, f"Gemini TTS ({tts_voice})"
            return False, "Gemini TTS convert failed"
    except Exception as exc:
        return False, f"Gemini TTS error ({exc.__class__.__name__})"


def _synthesize_scene_audio(
    text: str,
    voice_engine: str,
    language: str,
    out_mp3: Path,
    ffmpeg: str,
) -> Tuple[bool, float, List[Dict[str, Any]], str]:
    """Generate one scene's narration clip and return (has_audio, audio_dur, word_timings, label)."""
    engine = (voice_engine or "edge_tts").strip().lower()
    ok = False
    label = ""
    word_events: List[Dict[str, Any]] = []

    if engine == "gemini_tts":
        ok, label = _synthesize_scene_gemini_tts(text, out_mp3, ffmpeg)
        if not ok:
            ok, word_events, fb_lbl = _synthesize_scene_edge_tts(text, out_mp3, language)
            label = f"{fb_lbl} (fallback from {label})" if ok else f"{label}; {fb_lbl}"
    elif engine == "elevenlabs":
        key = get_env_value("ELEVENLABS_API_KEY")
        if key:
            try:
                url = "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM"
                with httpx.Client(timeout=25.0) as client:
                    r = client.post(
                        url,
                        headers={"xi-api-key": key, "Content-Type": "application/json"},
                        json={"text": text[:1000], "model_id": "eleven_monolingual_v1"},
                    )
                    if r.status_code == 200 and len(r.content) > 600:
                        out_mp3.write_bytes(r.content)
                        ok, label = True, "ElevenLabs"
            except Exception:
                pass
        if not ok:
            ok, word_events, label = _synthesize_scene_edge_tts(text, out_mp3, language)
    elif engine == "voicestudio":
        try:
            with httpx.Client(timeout=2.0) as client:
                if client.get("http://127.0.0.1:3900/health").status_code == 200:
                    tts_r = client.post("http://127.0.0.1:3900/api/tts", json={"text": text[:1000]}, timeout=25.0)
                    if tts_r.status_code == 200 and len(tts_r.content) > 600:
                        out_mp3.write_bytes(tts_r.content)
                        ok, label = True, "VoiceStudio Local"
        except Exception:
            pass
        if not ok:
            ok, word_events, label = _synthesize_scene_edge_tts(text, out_mp3, language)
    else:
        ok, word_events, label = _synthesize_scene_edge_tts(text, out_mp3, language)

    if ok:
        dur = _probe_audio_duration(out_mp3) or max(2.2, len(text.split()) / 2.6)
        if not word_events:
            word_events = _proportional_word_timings(text, dur)
        return True, dur, word_events, label

    # Offline graceful fallback — keep crisp pacing proportional to spoken word count
    est_dur = max(3.0, min(6.5, len(text.split()) / 2.65))
    return False, est_dur, _proportional_word_timings(text, est_dur), label or "silent_timing"


def _try_generate_ai_prop_image(prompt: str) -> Optional[str]:
    """Optional BYOK Gemini image generation -> compact data URI (fails gracefully to None)."""
    key = get_env_value("GEMINI_API_KEY")
    if not key or not prompt:
        return None
    # Try Imagen 3 predict endpoint first (fast single call, clean JSON response)
    endpoints = [
        (
            "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict",
            {"instances": [{"prompt": prompt}], "parameters": {"sampleCount": 1, "aspectRatio": "1:1"}},
            "predictions",
        ),
        (
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image-preview:generateContent",
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseModalities": ["IMAGE"]},
            },
            "candidates",
        ),
    ]
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=20.0) as client:
            for url, payload, shape in endpoints:
                r = client.post(url, headers=headers, json=payload)
                if r.status_code != 200:
                    continue
                data = r.json()
                if shape == "predictions":
                    preds = data.get("predictions") or []
                    if preds and preds[0].get("bytesBase64Encoded"):
                        mime = preds[0].get("mimeType") or "image/png"
                        return f"data:{mime};base64,{preds[0]['bytesBase64Encoded']}"
                else:
                    cands = data.get("candidates") or []
                    parts = (((cands[0] or {}).get("content") or {}).get("parts")) or [] if cands else []
                    for pt in parts:
                        inline = pt.get("inlineData") or pt.get("inline_data")
                        if isinstance(inline, dict) and inline.get("data"):
                            mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                            return f"data:{mime};base64,{inline['data']}"
    except Exception:
        return None
    return None


def _try_fetch_stock_bg(keywords: List[str], aspect_ratio: str, dest_mp4: Path) -> bool:
    """Optional hybrid background clip when Pexels/Pixabay keys are configured."""
    query = " ".join(keywords[:2]) or "minimal studio"
    orientation = "portrait" if aspect_ratio == "9:16" else ("landscape" if aspect_ratio == "16:9" else "square")
    pkey = get_env_value("PEXELS_API_KEY")
    if pkey:
        try:
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                r = client.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": pkey},
                    params={"query": query, "orientation": orientation, "per_page": 2},
                )
                if r.status_code == 200:
                    vids = r.json().get("videos") or []
                    if vids:
                        files = [f for f in (vids[0].get("video_files") or []) if f.get("file_type") == "video/mp4" and f.get("link")]
                        if files:
                            files.sort(key=lambda f: abs(int(f.get("width") or 1080) - 1080))
                            dl = client.get(files[0]["link"], timeout=25.0)
                            if dl.status_code == 200 and len(dl.content) > 10000:
                                dest_mp4.write_bytes(dl.content)
                                return True
        except Exception:
            pass
    return False


def _ass_timestamp(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return (text or "").replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass_subtitles(
    scenes: List[Dict[str, Any]],
    skill_dna: SkillDNA,
    width: int,
    height: int,
    subtitles_mode: str,
    out_ass: Path,
) -> Path:
    """Generate a skill-styled .ass karaoke subtitle file synced to word-level timestamps."""
    cs = skill_dna.caption_style or {}
    font_name = str(cs.get("font_name") or "Anton")
    primary = str(cs.get("highlight_ass") or "&H000B9EF5")   # active swept color
    secondary = str(cs.get("primary_ass") or "&H00FFFFFF")   # unspoken word color
    outline = str(cs.get("outline_ass") or "&H00121214")
    back = str(cs.get("back_ass") or "&HC018181B")
    alignment = int(cs.get("alignment") or 2)
    base_size = int(cs.get("font_size") or 50)
    scale_factor = min(width, height) / 1080.0
    font_size = max(24, int(round(base_size * scale_factor)))
    margin_v = max(36, int(round(int(cs.get("margin_v") or 140) * (height / (1920.0 if height >= width else 1080.0)))))
    border_style = 3 if subtitles_mode != "off" else 1

    header = (
        "[Script Info]\n"
        f"Title: {skill_dna.title} - RePlace v2.5\n"
        "ScriptType: v4.00+\n"
        "WrapStyle: 0\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: SkillCap,{font_name},{font_size},{primary},{secondary},{outline},{back},"
        f"1,0,0,0,100,100,1,0,{border_style},8,0,{alignment},60,60,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    lines: List[str] = [header]
    max_words_per_chunk = 5 if height >= width else 7
    for sc in scenes:
        sc_start = float(sc.get("start_time") or 0.0)
        words = sc.get("word_timings") or _proportional_word_timings(sc.get("narration", ""), float(sc.get("audio_duration") or 3.0))
        if not words:
            continue
        for i in range(0, len(words), max_words_per_chunk):
            chunk = words[i : i + max_words_per_chunk]
            t_start = sc_start + float(chunk[0]["start"])
            t_end = sc_start + float(chunk[-1]["end"]) + 0.08
            karaoke_parts: List[str] = []
            for wt in chunk:
                dur_cs = max(6, int(round((float(wt["end"]) - float(wt["start"])) * 100)))
                safe_w = _escape_ass_text(wt["word"])
                if subtitles_mode == "clean_capsule":
                    karaoke_parts.append(safe_w)
                else:
                    karaoke_parts.append(f"{{\\kf{dur_cs}}}{safe_w}")
            text_line = " ".join(karaoke_parts)
            lines.append(f"Dialogue: 0,{_ass_timestamp(t_start)},{_ass_timestamp(t_end)},SkillCap,,0,0,0,,{text_line}\n")

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text("".join(lines), encoding="utf-8")
    return out_ass


def _find_playwright_python() -> Optional[str]:
    """Return a Python executable capable of importing `playwright`, preferring the active interpreter."""
    if importlib.util.find_spec("playwright") is not None:
        return sys.executable
    candidates = [
        r"C:\Python313\python.exe",
        r"C:\Python312\python.exe",
        r"C:\Python311\python.exe",
        shutil.which("python") or "",
        shutil.which("python3") or "",
    ]
    seen = set()
    for exe in candidates:
        if not exe or exe in seen or not Path(exe).is_file():
            continue
        seen.add(exe)
        try:
            r = subprocess.run(
                [exe, "-c", "import playwright; print('OK')"],
                capture_output=True,
                text=True,
                timeout=8,
            )
            if r.returncode == 0 and "OK" in (r.stdout or ""):
                return exe
        except Exception:
            continue
    return None


def _run_chromium_render(
    pw_python: str,
    template_name: str,
    scene_json_path: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int,
    crf: int,
    preset: str,
    ffmpeg_bin: str,
    on_progress: Optional[Callable[[float, str], None]] = None,
) -> Dict[str, Any]:
    cmd = [
        pw_python,
        str(CAPTURE_SCRIPT),
        "--template", template_name,
        "--scene-json", str(scene_json_path),
        "--out", str(out_mp4),
        "--width", str(width),
        "--height", str(height),
        "--fps", str(fps),
        "--ffmpeg", ffmpeg_bin,
        "--crf", str(crf),
        "--preset", preset,
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    result_obj: Dict[str, Any] = {}
    stderr_lines: List[str] = []

    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.strip()
        if line.startswith("[PROGRESS]"):
            parts = line.split()
            if len(parts) >= 2 and "/" in parts[1]:
                cur_s, tot_s = parts[1].split("/", 1)
                try:
                    cur, tot = int(cur_s), max(1, int(tot_s))
                    if on_progress:
                        on_progress(cur / tot, f"Capturing Chromium frame {cur}/{tot} ({width}×{height} @ {fps}fps)")
                except ValueError:
                    pass
        elif line.startswith("[RESULT]"):
            try:
                result_obj = json.loads(line[len("[RESULT]") :].strip())
            except Exception:
                pass

    if proc.stderr:
        stderr_lines.append(proc.stderr.read())
    code = proc.wait(timeout=600)
    if code != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 1024:
        raise RuntimeError(f"Chromium capture failed (code {code}): {''.join(stderr_lines)[-450:]}")
    return result_obj


def _load_local_font(filename: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    p = FONTS_DIR / filename
    if p.is_file():
        try:
            return ImageFont.truetype(str(p), size=size)
        except Exception:
            pass
    for sys_p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/impact.ttf"):
        if Path(sys_p).is_file():
            try:
                return ImageFont.truetype(sys_p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _render_pillow_fallback(
    ffmpeg: str,
    scenes: List[Dict[str, Any]],
    skill_dna: SkillDNA,
    width: int,
    height: int,
    fps: int,
    out_mp4: Path,
    tmp: Path,
) -> None:
    """High-DPI styled Pillow + FFmpeg zoompan fallback when Chromium is unavailable."""
    pal = skill_dna.palette
    bg_hex = pal.get("bg_dark") or "#18181B"
    card_hex = pal.get("card") or "#FFFFFF"
    accent_hex = pal.get("accent") or "#DC2626"
    ink_hex = pal.get("ink") or "#18181B"
    seg_paths: List[Path] = []
    f_head = _load_local_font("Anton-Regular.ttf", max(46, min(width, height) // 11))
    f_sub = _load_local_font("GeistMono.ttf", max(20, min(width, height) // 36))
    f_body = _load_local_font("Inter.ttf", max(26, min(width, height) // 28))

    for i, sc in enumerate(scenes):
        dur = max(1.0, float(sc.get("duration") or 3.0))
        img = Image.new("RGB", (width, height), bg_hex)
        d = ImageDraw.Draw(img)
        pad = max(44, min(width, height) // 18)
        d.rectangle([pad, pad + 60, width - pad, height - pad - 220], fill=card_hex, outline=accent_hex, width=8)
        d.text((pad + 36, pad + 100), str(sc.get("chapter_label") or skill_dna.title).upper(), fill=accent_hex, font=f_sub)
        d.text((pad + 36, pad + 170), str(sc.get("headline_top") or "")[:28], fill=ink_hex, font=f_head)
        if sc.get("counter_value"):
            d.text((pad + 36, pad + 320), str(sc["counter_value"]), fill=accent_hex, font=f_head)
        d.text((pad + 36, pad + 470), str(sc.get("headline_bottom") or sc.get("narration", "")[:50]), fill=ink_hex, font=f_body)
        png = tmp / f"fb_{i:02d}.png"
        img.save(png, "PNG")

        seg = tmp / f"fb_seg_{i:02d}.mp4"
        frames = max(24, int(round(dur * fps)))
        z_expr = f"1+0.05*(on/{frames})" if i % 2 == 0 else f"1.05-0.05*(on/{frames})"
        vf = f"scale={width * 2}:{height * 2},zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps},format=yuv420p"
        subprocess.run(
            [ffmpeg, "-y", "-loop", "1", "-i", str(png), "-t", f"{dur:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-an", str(seg)],
            capture_output=True,
            check=True,
            timeout=90,
        )
        seg_paths.append(seg)

    concat = tmp / "fb_concat.txt"
    concat.write_text("\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in seg_paths), encoding="utf-8")
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(out_mp4)], capture_output=True, check=True, timeout=90)


def _escape_ffmpeg_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:")


def render_skill_video(
    job_id: str,
    topic: str,
    skill_dna: SkillDNA,
    scene_plan: Dict[str, Any],
    aspect_ratio: str = "9:16",
    render_quality: str = "full_1080p",
    language: str = "hinglish",
    voice_engine: str = "edge_tts",
    subtitles_mode: str = "bold_karaoke",
    ai_visuals_mode: str = "skill_code_plus_ai",
    bgm_track: str = "",
    on_stage: Optional[Callable[[str, str, str, int], None]] = None,
) -> Dict[str, Any]:
    """Execute Stages 3-6 of the Skill-First Render Pipeline and return final MP4 metadata."""

    def emit(step_key: str, status: str, detail: str, pct: int) -> None:
        if on_stage:
            on_stage(step_key, status, detail, pct)

    ffmpeg = _get_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg is not installed on PATH.")

    width, height, fps, crf, preset = _dimensions_for_quality(aspect_ratio, render_quality)
    scenes_in = [dict(s) for s in (scene_plan.get("scenes") or [])]
    if not scenes_in:
        raise RuntimeError("Scene plan contains no scenes.")

    out_slug = f"{skill_dna.skill_id}-{slugify_topic(topic, 34)}-{job_id[:6]}"
    out_filename = f"{out_slug}.mp4"
    out_mp4 = VIDEOS_DIR / out_filename

    with tempfile.TemporaryDirectory(prefix="replace_skill_") as tmp_dir:
        tmp = Path(tmp_dir)

        # ── STAGE 3: Audio-First Voiceover & Word-Level Timestamps ────────
        emit("3_voice", "running", f"Generating per-scene narration ({voice_engine})...", 36)
        vo_segments: List[Path] = []
        voice_labels: List[str] = []
        any_vo = False
        t_cursor = 0.0
        timed_scenes: List[Dict[str, Any]] = []

        for idx, sc in enumerate(scenes_in):
            narr = str(sc.get("narration") or "").strip()
            sc_mp3 = tmp / f"vo_{idx:02d}.mp3"
            has_vo, aud_dur, words, v_lbl = _synthesize_scene_audio(narr, voice_engine, language, sc_mp3, ffmpeg)
            sc_dur = round(aud_dur + BEAT_PAUSE_SEC, 3)

            # Build normalized fixed-duration WAV segment for exact drift-free concat
            seg_wav = tmp / f"vo_pad_{idx:02d}.wav"
            if has_vo:
                any_vo = True
                voice_labels.append(v_lbl)
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(sc_mp3),
                        "-af", f"apad=pad_dur={BEAT_PAUSE_SEC + 0.5:.3f},atrim=0:{sc_dur:.3f},aresample=44100",
                        "-ac", "2", str(seg_wav),
                    ],
                    capture_output=True,
                    timeout=30,
                )
            else:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                        "-t", f"{sc_dur:.3f}", str(seg_wav),
                    ],
                    capture_output=True,
                    timeout=20,
                )
            vo_segments.append(seg_wav)

            sc["start_time"] = round(t_cursor, 3)
            sc["end_time"] = round(t_cursor + sc_dur, 3)
            sc["duration"] = sc_dur
            sc["audio_duration"] = round(aud_dur, 3)
            sc["word_timings"] = words
            timed_scenes.append(sc)
            t_cursor += sc_dur

        total_duration = round(t_cursor, 3)
        vo_concat_txt = tmp / "vo_concat.txt"
        vo_concat_txt.write_text("\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in vo_segments), encoding="utf-8")
        full_vo_wav = tmp / "full_vo.wav"
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(vo_concat_txt), "-c:a", "pcm_s16le", str(full_vo_wav)],
            capture_output=True,
            check=True,
            timeout=60,
        )

        vo_summary = (
            f"{voice_labels[0]} • {len(timed_scenes)} beats • {total_duration:.1f}s"
            if any_vo and voice_labels
            else f"Timed beat mode ({total_duration:.1f}s • offline TTS unavailable)"
        )
        emit("3_voice", "done", vo_summary, 50)

        # ── STAGE 4: Skill-Native Scene Assets & Motion Frames ────────────
        emit("4_visuals", "running", f"Preparing {skill_dna.archetype} stage & motion assets...", 54)
        ai_props_generated = 0
        if ai_visuals_mode == "skill_code_plus_ai" and get_env_value("GEMINI_API_KEY"):
            # Try optional BYOK AI hero prop on first 2 scenes cleanly without blocking on dead endpoints
            for sc in timed_scenes[:2]:
                vp = str(sc.get("visual_prompt") or "").strip()
                if vp:
                    data_uri = _try_generate_ai_prop_image(vp)
                    if data_uri:
                        sc["prop_image_url"] = data_uri
                        ai_props_generated += 1

        # Decide whether to burn .ass subtitles via FFmpeg (libass) and hide duplicate HTML captions
        use_ass_burn = subtitles_mode != "off"
        ass_path = tmp / "captions.ass"
        if use_ass_burn:
            build_ass_subtitles(timed_scenes, skill_dna, width, height, subtitles_mode, ass_path)
            # Archive .ass alongside job data for inspection
            try:
                shutil.copy2(ass_path, CAPTIONS_ARCHIVE_DIR / f"{job_id}.ass")
            except Exception:
                pass

        # Assemble scene payload for HTML template
        template_name = ARCHETYPE_TEMPLATE_MAP.get(skill_dna.archetype, "dev_neobrutalist.html")
        scene_payload = {
            "skill_id": skill_dna.skill_id,
            "title": scene_plan.get("title") or topic,
            "archetype": skill_dna.archetype,
            "style_variant": skill_dna.style_variant,
            "width": width,
            "height": height,
            "fps": fps,
            "total_duration": total_duration,
            "render_html_captions": not use_ass_burn,  # zero double-caption overlap!
            "scenes": timed_scenes,
        }
        scene_json_path = tmp / "scene_payload.json"
        scene_json_path.write_text(json.dumps(scene_payload, ensure_ascii=False), encoding="utf-8")

        video_only_mp4 = tmp / "video_raw.mp4"
        pw_python = _find_playwright_python()
        render_engine = "chromium_playwright"
        capture_note = ""

        if pw_python and CAPTURE_SCRIPT.is_file():
            try:
                cap_res = _run_chromium_render(
                    pw_python=pw_python,
                    template_name=template_name,
                    scene_json_path=scene_json_path,
                    out_mp4=video_only_mp4,
                    width=width,
                    height=height,
                    fps=fps,
                    crf=crf,
                    preset=preset,
                    ffmpeg_bin=ffmpeg,
                    on_progress=lambda frac, msg: emit("4_visuals", "running", msg, 55 + int(frac * 20)),
                )
                capture_note = f"Chromium {cap_res.get('frames', '?')}f in {cap_res.get('elapsed_sec', '?')}s"
            except Exception as exc:
                render_engine = "pillow_fallback"
                capture_note = f"Fallback Pillow (Chromium error: {str(exc)[:80]})"
                _render_pillow_fallback(ffmpeg, timed_scenes, skill_dna, width, height, fps, video_only_mp4, tmp)
        else:
            render_engine = "pillow_fallback"
            capture_note = "Fallback Pillow (Playwright Chromium not found)"
            _render_pillow_fallback(ffmpeg, timed_scenes, skill_dna, width, height, fps, video_only_mp4, tmp)

        # Optional hybrid stock background overlay blend when explicitly requested & Pexels key exists
        if ai_visuals_mode == "stock_hybrid":
            stock_bg = tmp / "stock_bg.mp4"
            kws = [w for w in re.findall(r"[a-zA-Z]{4,}", topic.lower())][:2]
            if _try_fetch_stock_bg(kws, aspect_ratio, stock_bg):
                blended = tmp / "video_blended.mp4"
                subprocess.run(
                    [
                        ffmpeg, "-y", "-stream_loop", "-1", "-i", str(stock_bg), "-i", str(video_only_mp4),
                        "-filter_complex",
                        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},colorchannelmixer=aa=0.22[bg];[1:v][bg]overlay=0:0:shortest=1,format=yuv420p[vout]",
                        "-map", "[vout]", "-t", f"{total_duration:.2f}",
                        "-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-an", str(blended),
                    ],
                    capture_output=True,
                    timeout=180,
                )
                if blended.is_file():
                    video_only_mp4 = blended

        ai_txt = f" + {ai_props_generated} AI props" if ai_props_generated else " (procedural stage art)"
        emit("4_visuals", "done", f"{capture_note}{ai_txt}", 76)

        # ── STAGE 5: Layered SFX, Royalty-Free BGM & -14 LUFS Mix ─────────
        emit("5_audio", "running", "Mixing procedural SFX, BGM ducking & -14 LUFS master...", 80)
        sfx_map = _ensure_sfx_files()
        audio_inputs: List[str] = ["-i", str(full_vo_wav)]
        filter_parts: List[str] = ["[0:a]volume=1.0[vo]"]
        mix_labels: List[str] = ["[vo]"]
        next_idx = 1

        # Add scene transition SFX cues via adelay
        sfx_placed = 0
        for sc in timed_scenes:
            cue = str(sc.get("sfx_cue") or skill_dna.default_sfx).lower()
            wav = sfx_map.get(cue) or sfx_map.get("whoosh")
            if not wav or not wav.is_file():
                continue
            delay_ms = max(0, int(round(float(sc.get("start_time") or 0.0) * 1000)))
            audio_inputs += ["-i", str(wav)]
            lbl = f"sfx{next_idx}"
            filter_parts.append(f"[{next_idx}:a]aresample=44100,volume=0.38,adelay={delay_ms}|{delay_ms},apad[{lbl}]")
            mix_labels.append(f"[{lbl}]")
            next_idx += 1
            sfx_placed += 1

        # Optional royalty-free BGM ducked to -18 dB (amplitude ~0.125)
        bgm_path: Optional[Path] = None
        if bgm_track and bgm_track.lower() not in ("none", "off", ""):
            try:
                cand = safe_resolve(BGM_DIR, bgm_track)
                if cand.is_file():
                    bgm_path = cand
            except Exception:
                bgm_path = None
        if bgm_path:
            audio_inputs += ["-stream_loop", "-1", "-i", str(bgm_path)]
            filter_parts.append(f"[{next_idx}:a]aresample=44100,volume=0.125[bgm]")
            mix_labels.append("[bgm]")
            next_idx += 1

        n_mix = len(mix_labels)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:normalize=0:dropout_transition=0,"
            f"loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        master_wav = tmp / "master_audio.wav"
        mix_cmd = [
            ffmpeg, "-y", *audio_inputs,
            "-filter_complex", ";".join(filter_parts),
            "-map", "[aout]",
            "-t", f"{total_duration:.3f}",
            "-ar", "44100", "-ac", "2",
            str(master_wav),
        ]
        mix_proc = subprocess.run(mix_cmd, capture_output=True, text=True, timeout=120)
        if mix_proc.returncode != 0 or not master_wav.is_file():
            # Fallback to raw VO without SFX complex graph
            shutil.copy2(full_vo_wav, master_wav)

        bgm_label = bgm_path.name if bgm_path else "no BGM"
        emit("5_audio", "done", f"{sfx_placed} SFX cues • {bgm_label} • loudnorm -14 LUFS", 86)

        # ── STAGE 6: Final 1080p H.264 MP4 Assembly + .ass Burn ───────────
        emit("6_render", "running", f"Encoding final {width}×{height} MP4 with burned captions...", 90)
        fonts_esc = _escape_ffmpeg_filter_path(FONTS_DIR)
        mux_cmd = [ffmpeg, "-y", "-i", str(video_only_mp4), "-i", str(master_wav)]
        if use_ass_burn and ass_path.is_file():
            # Run with cwd=tmp so relative 'captions.ass' avoids Windows drive-letter escaping bugs
            mux_cmd += [
                "-vf", f"ass=captions.ass:fontsdir='{fonts_esc}'",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", preset,
            ]
            mux_cwd = str(tmp)
        else:
            mux_cmd += ["-c:v", "copy"]
            mux_cwd = None

        mux_cmd += [
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_duration:.3f}",
            "-movflags", "+faststart",
            str(out_mp4),
        ]
        mux_proc = subprocess.run(mux_cmd, cwd=mux_cwd, capture_output=True, text=True, timeout=180)
        if mux_proc.returncode != 0 or not out_mp4.is_file():
            # Retry without libass if fonts/ass filter failed
            retry_cmd = [
                ffmpeg, "-y", "-i", str(video_only_mp4), "-i", str(master_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-t", f"{total_duration:.3f}", "-movflags", "+faststart", str(out_mp4),
            ]
            retry_proc = subprocess.run(retry_cmd, capture_output=True, text=True, timeout=120)
            if retry_proc.returncode != 0 or not out_mp4.is_file():
                raise RuntimeError(f"Final MP4 mux failed: {(mux_proc.stderr or '')[-400:]}")
            use_ass_burn = False

        measured_lufs = _measure_lufs(ffmpeg, out_mp4)
        size_kb = out_mp4.stat().st_size // 1024
        lufs_str = f"{measured_lufs:.1f} LUFS" if measured_lufs is not None else "normalized"
        emit("6_render", "done", f"Saved videos/{out_filename} ({size_kb} KB • {width}×{height} • {lufs_str})", 100)

    return {
        "video_filename": out_filename,
        "video_url": f"/media/videos/{out_filename}",
        "duration_sec": round(total_duration, 1),
        "has_voiceover": any_vo,
        "voice_used": voice_labels[0] if voice_labels else "timed_silent",
        "render_engine": render_engine,
        "render_resolution": f"{width}x{height}",
        "render_fps": fps,
        "render_quality": render_quality,
        "audio_lufs": measured_lufs,
        "sfx_count": sfx_placed,
        "ai_props_generated": ai_props_generated,
        "ass_burned": use_ass_burn,
        "captions_file": f"data/captions/{job_id}.ass" if use_ass_burn else None,
        "timed_scenes": timed_scenes,
    }
