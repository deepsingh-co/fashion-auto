"""Instant Studio generator, Gemini handoff prompt builder, and Output Folder Sync.

Powers the streamlined post-login creation flow:
  1. Generate skill-formatted script + voiceover WAV + SEO Title/Hashtags
     + complete Gemini video generation prompt in one request.
  2. Reuse the generated pack to launch a full local RePlace MP4+audio render
     ("Create with Gemini") OR copy the prompt and open gemini.google.com/app
     ("Create a Video (Free)").
  3. Import any newly detected .mp4 from a connected local output folder,
     probe whether it has audio, and merge the generated voiceover track if
     the imported clip is silent.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import tempfile
from pathlib import Path

import httpx

from . import audio, config, db, gemini, projects, renderer, security, skills, store

log = logging.getLogger("replace.studio")

MAX_IMPORT_BYTES = 250 * 1024 * 1024  # 250 MB safety cap for local .mp4 import
ALLOWED_LENGTHS = {30, 60, 90, 180}


class StudioError(Exception):
    """User-readable studio generation / import error."""


def _user_gen_dir(user_id: int, gen_id: int) -> Path:
    base = config.studio_drafts_dir()
    target = security.safe_resolve_under(base, Path(f"u{int(user_id)}") / f"g{int(gen_id)}")
    target.mkdir(parents=True, exist_ok=True)
    return target


def _rel_to_videos(path: Path) -> str:
    return path.resolve().relative_to(config.videos_dir()).as_posix()


def _language_for_accent(accent: str, fallback: str = "English") -> str:
    for opt in audio.ACCENT_OPTIONS:
        if opt["id"].lower() == (accent or "").lower() or opt["label"].lower() == (accent or "").lower():
            return opt["language"]
    return "Hinglish" if str(fallback).lower() == "hinglish" else "English"


def _allowed_watch_roots() -> list[Path]:
    """Folders allowed for the optional server-side local folder watcher."""
    home = Path.home().resolve()
    roots = [
        config.videos_dir().resolve(),
        (home / "Videos").resolve(),
        (home / "Downloads").resolve(),
        (home / "Desktop").resolve(),
        (home / "Documents").resolve(),
    ]
    return [r for r in roots if r.exists()]


def validate_local_watch_folder(raw_path: str) -> Path:
    """Validate that a user-supplied local folder path is safe to watch."""
    text = str(raw_path or "").strip().strip('"').strip("'")
    if not text:
        raise StudioError("Enter a local folder path first.")
    candidate = Path(text).expanduser().resolve()
    if not candidate.is_dir():
        raise StudioError("That folder does not exist on this PC.")
    roots = _allowed_watch_roots()
    if not any(candidate == r or candidate.is_relative_to(r) for r in roots):
        raise StudioError(
            "For safety, choose a folder inside your Videos, Downloads, Desktop, Documents, or RePlace videos/ directory."
        )
    return candidate


def list_mp4_files(folder: Path) -> list[dict]:
    items: list[dict] = []
    try:
        for entry in folder.iterdir():
            if not entry.is_file() or entry.suffix.lower() != ".mp4":
                continue
            try:
                st = entry.stat()
            except OSError:
                continue
            items.append(
                {
                    "name": entry.name,
                    "size": int(st.st_size),
                    "mtime": float(st.st_mtime),
                }
            )
    except OSError as exc:
        raise StudioError("Could not read the connected output folder.") from exc
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return items[:60]


# ── Optional Groq fallback (when configured in .env) ─────────────────────────

def _groq_generate_json(system_prompt: str, user_text: str) -> dict:
    api_key = config.groq_api_key()
    if not api_key:
        raise StudioError("Groq API key is not configured.")
    payload = {
        "model": config.groq_model(),
        "temperature": 0.75,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
    }
    try:
        with httpx.Client(timeout=90.0) as client:
            resp = client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise StudioError("Could not reach the Groq API.") from exc
    if resp.status_code != 200:
        raise StudioError(f"Groq request failed (HTTP {resp.status_code}).")
    try:
        content = resp.json()["choices"][0]["message"]["content"]
        return gemini._parse_json_text(content)
    except Exception as exc:
        raise StudioError("Groq returned an unreadable response.") from exc


def _generate_script_and_seo(
    user_id: int,
    skill: dict,
    *,
    title: str,
    language: str,
    target_duration: int,
    voice_tone: str,
    voice_accent: str,
    reference_context: str | None = None,
) -> tuple[dict, dict, str, str]:
    """Return ``(script, seo, provider_label, gemini_api_key_or_empty)``."""
    gem_payload = store.get_payload(user_id, "gemini") or {}
    gem_key = str(gem_payload.get("api_key") or "").strip() or config.gemini_env_api_key()
    gem_model = str(gem_payload.get("model") or "").strip() or None

    meta = {
        "title": title,
        "language": language,
        "target_duration": target_duration,
        "voice_tone": voice_tone,
        "voice_accent": voice_accent,
    }

    if gem_key:
        script = gemini.generate_script(gem_key, skill, meta, reference_context=reference_context, model=gem_model)
        seo = gemini.generate_seo(gem_key, skill, meta, script, model=gem_model)
        return script, seo, "gemini", gem_key

    if config.groq_api_key():
        sys_script = gemini.build_script_system_prompt(
            skill,
            language,
            target_duration=target_duration,
            voice_tone=voice_tone,
            voice_accent=voice_accent,
        )
        usr_script = (
            f"Topic: {title}\nLanguage: {language}\nTarget duration: {target_duration} seconds\n"
            f"Skill: {skill['name']}\n"
            "Return JSON with keys: title, hook, cta, scenes (array of objects with "
            "badge, headline, narration, caption, visual_cue, duration_seconds)."
        )
        raw_script = _groq_generate_json(sys_script, usr_script)
        script = gemini.normalize_script(skill, raw_script, title, target_duration=target_duration)
        sys_seo = (
            "You are a short-form video SEO strategist. Return ONLY JSON with keys: "
            "seo_title, caption, description, tags (array of 8-12 strings without '#'), thumbnail_headline."
        )
        usr_seo = f"Topic: {title}\nLanguage: {language}\nScript:\n{json.dumps(script, ensure_ascii=False)}"
        raw_seo = _groq_generate_json(sys_seo, usr_seo)
        seo = gemini.normalize_seo(raw_seo, title)
        return script, seo, "groq", ""

    raise StudioError("Connect your Gemini API key first (or set GROQ_API_KEY in .env) to generate scripts.")


# ── Core generation & serialization ──────────────────────────────────────────

def serialize_generation(row: dict) -> dict:
    try:
        script = json.loads(row.get("script_json") or "{}")
    except ValueError:
        script = {}
    try:
        seo = json.loads(row.get("seo_json") or "{}")
    except ValueError:
        seo = {}
    try:
        audio_meta = json.loads(row.get("audio_json") or "{}")
    except ValueError:
        audio_meta = {}
    skill_info = None
    try:
        skill_info = skills.get_skill(row["skill_id"])
    except Exception:
        skill_info = None

    gen_id = int(row["id"])
    audio_file_ok = bool(row.get("audio_path"))
    if audio_file_ok:
        try:
            audio_file_ok = security.safe_resolve_under(config.videos_dir(), row["audio_path"]).is_file()
        except security.ValidationError:
            audio_file_ok = False

    imported_ok = bool(row.get("imported_video_path"))
    if imported_ok:
        try:
            imported_ok = security.safe_resolve_under(config.videos_dir(), row["imported_video_path"]).is_file()
        except security.ValidationError:
            imported_ok = False

    merged_ok = bool(row.get("merged_video_path"))
    if merged_ok:
        try:
            merged_ok = security.safe_resolve_under(config.videos_dir(), row["merged_video_path"]).is_file()
        except security.ValidationError:
            merged_ok = False

    active_video_url = None
    active_video_has_audio = None
    if merged_ok:
        active_video_url = f"/api/studio/generations/{gen_id}/video?kind=merged"
        active_video_has_audio = True
    elif imported_ok:
        active_video_url = f"/api/studio/generations/{gen_id}/video?kind=imported"
        active_video_has_audio = bool(row.get("imported_has_audio"))

    tags = seo.get("tags") if isinstance(seo.get("tags"), list) else []
    hashtags = [f"#{str(t).lstrip('#')}" for t in tags if str(t).strip()]

    return {
        "id": gen_id,
        "skill_id": row["skill_id"],
        "skill_name": skill_info["name"] if skill_info else row["skill_id"],
        "title": row["title"],
        "language": row["language"],
        "voice_name": row.get("voice_name") or "Kore",
        "voice_accent": row.get("voice_accent") or "en-US",
        "voice_tone": row.get("voice_tone") or "Conversational",
        "voice_engine": row.get("voice_engine") or "auto",
        "speed_shift": audio.clamp_speed(row.get("speed_shift"), 1.0),
        "include_music": bool(row.get("include_music", 1)),
        "target_duration": int(row.get("target_duration") or 30),
        "script": script,
        "seo": seo,
        "hashtags": hashtags,
        "hashtags_text": " ".join(hashtags),
        "gemini_prompt": row.get("gemini_prompt") or "",
        "audio": audio_meta,
        "audio_url": f"/api/studio/generations/{gen_id}/audio" if audio_file_ok else None,
        "imported_video_name": row.get("imported_video_name") or None,
        "imported_has_audio": bool(row["imported_has_audio"]) if row.get("imported_has_audio") is not None else None,
        "has_merged_video": merged_ok,
        "video_url": active_video_url,
        "video_has_audio": active_video_has_audio,
        "project_id": row.get("project_id"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_generation(
    user_id: int,
    *,
    skill_id: str,
    title: str,
    copy_name: str = "",
    voice_name: str = "Kore",
    voice_accent: str = "en-US",
    voice_tone: str = "Conversational",
    voice_engine: str = "auto",
    speed_shift: float = 1.0,
    target_duration: int = 30,
    include_music: bool = True,
    reference_url: str | None = None,
) -> dict:
    skill = skills.get_skill(skill_id)
    clean_title = re.sub(r"\s+", " ", str(title or "")).strip()
    if len(clean_title) < 3:
        raise StudioError("Enter a video title or topic of at least 3 characters.")
    if target_duration not in ALLOWED_LENGTHS:
        target_duration = max(15, min(int(target_duration or 30), 240))
    language = _language_for_accent(voice_accent)
    clean_voice = (voice_name or "Kore").strip()[:80] or "Kore"
    clean_tone = voice_tone if voice_tone in audio.TONE_OPTIONS else "Conversational"
    clean_engine = (voice_engine or "auto").strip().lower()[:40] or "auto"
    clean_speed = audio.clamp_speed(speed_shift, 1.0)

    ref_ctx = None
    if reference_url:
        ref_url = security.validate_public_https_url(reference_url)
        try:
            ref = security.fetch_reference(ref_url)
            ref_ctx = f"Source URL: {ref['url']}\nPage title: {ref['title']}\nPage text:\n{ref['text']}"
        except security.ValidationError:
            ref_ctx = None

    script, seo, provider, gem_key = _generate_script_and_seo(
        user_id,
        skill,
        title=clean_title,
        language=language,
        target_duration=target_duration,
        voice_tone=clean_tone,
        voice_accent=voice_accent,
        reference_context=ref_ctx,
    )

    clean_copy_name = re.sub(r"\s+", " ", str(copy_name or "")).strip()[:60]
    if clean_copy_name:
        script["copy_name"] = clean_copy_name

    gemini_prompt = gemini.build_gemini_video_prompt(
        skill,
        title=clean_title,
        language=language,
        script=script,
        seo=seo,
        voice_name=clean_voice,
        voice_accent=voice_accent,
        voice_tone=clean_tone,
        target_duration=target_duration,
        include_music=include_music,
        copy_name=clean_copy_name,
    )

    now = db.utcnow_iso()
    gen_id = db.execute(
        "INSERT INTO studio_generations "
        "(user_id, skill_id, title, language, voice_name, voice_accent, voice_tone, voice_engine, speed_shift, include_music, "
        "target_duration, script_json, seo_json, gemini_prompt, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            user_id,
            skill["id"],
            clean_title,
            language,
            clean_voice,
            voice_accent,
            clean_tone,
            clean_engine,
            clean_speed,
            1 if include_music else 0,
            int(target_duration),
            json.dumps(script, ensure_ascii=False),
            json.dumps(seo, ensure_ascii=False),
            gemini_prompt,
            now,
            now,
        ),
    )

    gen_dir = _user_gen_dir(user_id, gen_id)
    audio_rel = None
    audio_meta: dict = {"has_audio": False, "provider": provider, "speed_shift": clean_speed}
    with tempfile.TemporaryDirectory(prefix="replace_studio_audio_") as tmp:
        project_ctx = {
            "language": language,
            "voice_name": clean_voice,
            "voice_accent": voice_accent,
            "voice_tone": clean_tone,
            "voice_engine": clean_engine,
            "speed_shift": clean_speed,
            "include_music": 1 if include_music else 0,
        }
        result = audio.build_audio_track(skill["id"], project_ctx, script, Path(tmp), api_key=gem_key or None)
        audio_meta = dict(result.get("meta") or {})
        audio_meta["script_provider"] = provider
        if result.get("script"):
            script = result["script"]
        wav_src = result.get("path")
        if wav_src and Path(wav_src).is_file():
            dest_wav = gen_dir / "voiceover.wav"
            shutil.copyfile(wav_src, dest_wav)
            audio_rel = _rel_to_videos(dest_wav)

    db.execute(
        "UPDATE studio_generations SET script_json=?, audio_path=?, audio_json=?, updated_at=? WHERE id=?",
        (
            json.dumps(script, ensure_ascii=False),
            audio_rel,
            json.dumps(audio_meta, ensure_ascii=False),
            db.utcnow_iso(),
            gen_id,
        ),
    )
    row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    return serialize_generation(row)


def save_imported_video_bytes(user_id: int, gen_id: int, filename: str, raw_bytes: bytes) -> dict:
    row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    if not row:
        raise StudioError("Generation not found.")
    if not raw_bytes or len(raw_bytes) < 1024:
        raise StudioError("The imported video file appears empty.")
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise StudioError("The imported video file exceeds the 250 MB limit.")
    safe_name = Path(str(filename or "video.mp4")).name
    if not safe_name.lower().endswith(".mp4"):
        safe_name = safe_name + ".mp4"
    gen_dir = _user_gen_dir(user_id, gen_id)
    dest = gen_dir / "imported.mp4"
    dest.write_bytes(raw_bytes)
    has_audio = renderer.probe_has_audio(dest)
    merged_prev = gen_dir / "merged_with_audio.mp4"
    merged_prev.unlink(missing_ok=True)
    rel = _rel_to_videos(dest)
    db.execute(
        "UPDATE studio_generations SET imported_video_path=?, imported_video_name=?, imported_has_audio=?, "
        "merged_video_path=NULL, updated_at=? WHERE id=? AND user_id=?",
        (rel, safe_name[:180], 1 if has_audio else 0, db.utcnow_iso(), gen_id, user_id),
    )
    updated = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    return serialize_generation(updated)


def import_video_from_folder(user_id: int, gen_id: int, folder_path: str, filename: str) -> dict:
    folder = validate_local_watch_folder(folder_path)
    safe_name = Path(str(filename or "")).name
    if not safe_name.lower().endswith(".mp4"):
        raise StudioError("Only .mp4 files can be imported.")
    source = security.safe_resolve_under(folder, safe_name)
    if not source.is_file():
        raise StudioError("The detected .mp4 file is no longer in that folder.")
    if source.stat().st_size > MAX_IMPORT_BYTES:
        raise StudioError("The detected video file exceeds the 250 MB limit.")
    return save_imported_video_bytes(user_id, gen_id, safe_name, source.read_bytes())


def merge_voiceover_with_imported(user_id: int, gen_id: int) -> dict:
    row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    if not row:
        raise StudioError("Generation not found.")
    if not row.get("imported_video_path"):
        raise StudioError("Import or save a video into the connected folder first.")
    if not row.get("audio_path"):
        raise StudioError("No voiceover audio file was generated for this item.")
    video_in = security.safe_resolve_under(config.videos_dir(), row["imported_video_path"])
    audio_in = security.safe_resolve_under(config.videos_dir(), row["audio_path"])
    if not video_in.is_file():
        raise StudioError("The imported video file is missing.")
    if not audio_in.is_file():
        raise StudioError("The voiceover audio file is missing.")
    gen_dir = _user_gen_dir(user_id, gen_id)
    merged_out = gen_dir / "merged_with_audio.mp4"
    renderer.mux_audio(video_in, audio_in, merged_out, pad_short_audio=True)
    if not renderer.probe_has_audio(merged_out):
        raise StudioError("Audio merge completed, but the output video has no audio track.")
    rel = _rel_to_videos(merged_out)
    db.execute(
        "UPDATE studio_generations SET merged_video_path=?, updated_at=? WHERE id=? AND user_id=?",
        (rel, db.utcnow_iso(), gen_id, user_id),
    )
    updated = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    return serialize_generation(updated)


def respeed_generation(user_id: int, gen_id: int, speed_shift: float) -> dict:
    """Re-render a generation's voiceover at a new speed shift (0.75x–1.5x)."""
    row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    if not row:
        raise StudioError("Generation not found.")
    try:
        script = json.loads(row.get("script_json") or "{}")
    except ValueError:
        script = {}
    if not script.get("scenes"):
        raise StudioError("No script is saved for this generation.")
    clean_speed = audio.clamp_speed(speed_shift, 1.0)
    gem_payload = store.get_payload(user_id, "gemini") or {}
    gem_key = str(gem_payload.get("api_key") or "").strip() or config.gemini_env_api_key()
    gen_dir = _user_gen_dir(user_id, gen_id)
    audio_rel = row.get("audio_path")
    with tempfile.TemporaryDirectory(prefix="replace_respeed_") as tmp:
        project_ctx = {
            "language": row["language"],
            "voice_name": row.get("voice_name") or "Kore",
            "voice_accent": row.get("voice_accent") or "en-US",
            "voice_tone": row.get("voice_tone") or "Conversational",
            "voice_engine": row.get("voice_engine") or "auto",
            "speed_shift": clean_speed,
            "include_music": int(row.get("include_music", 1)),
        }
        result = audio.build_audio_track(row["skill_id"], project_ctx, script, Path(tmp), api_key=gem_key or None)
        meta = dict(result.get("meta") or {})
        wav_src = result.get("path")
        if not wav_src or not Path(wav_src).is_file():
            raise StudioError(meta.get("reason") or "Could not re-render audio at that speed.")
        dest_wav = gen_dir / "voiceover.wav"
        shutil.copyfile(wav_src, dest_wav)
        audio_rel = _rel_to_videos(dest_wav)
    db.execute(
        "UPDATE studio_generations SET speed_shift=?, audio_path=?, audio_json=?, updated_at=? WHERE id=? AND user_id=?",
        (clean_speed, audio_rel, json.dumps(meta, ensure_ascii=False), db.utcnow_iso(), gen_id, user_id),
    )
    updated = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    return serialize_generation(updated)


def render_generation_to_project(user_id: int, gen_id: int, alert_method: str = "in_app") -> dict:
    """Create a full RePlace project from a Studio generation and start rendering."""
    row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, user_id))
    if not row:
        raise StudioError("Generation not found.")
    if not ((store.get_payload(user_id, "gemini") or {}).get("api_key") or config.gemini_env_api_key()):
        raise StudioError("Connect your Gemini API key first to render inside RePlace.")
    if alert_method not in {"in_app", "email", "telegram"}:
        alert_method = "in_app"
    try:
        script = json.loads(row.get("script_json") or "{}")
    except ValueError:
        script = {}
    now = db.utcnow_iso()
    project_id = db.execute(
        "INSERT INTO projects "
        "(user_id, skill_id, title, reference_url, language, alert_method, status, version, "
        "feedback_log, target_duration, voice_name, voice_accent, voice_tone, voice_engine, speed_shift, include_music, created_at, updated_at) "
        "VALUES (?,?,?,NULL,?,?,'queued',0,'[]',?,?,?,?,?,?,?,?,?)",
        (
            user_id,
            row["skill_id"],
            row["title"],
            row["language"],
            alert_method,
            int(row.get("target_duration") or 30),
            row.get("voice_name") or "Kore",
            row.get("voice_accent") or "en-US",
            row.get("voice_tone") or "Conversational",
            row.get("voice_engine") or "auto",
            audio.clamp_speed(row.get("speed_shift"), 1.0),
            int(row.get("include_music", 1)),
            now,
            now,
        ),
    )
    db.execute(
        "UPDATE studio_generations SET project_id=?, updated_at=? WHERE id=? AND user_id=?",
        (project_id, now, gen_id, user_id),
    )
    projects.start_draft_generation(project_id, initial_script=script if script.get("scenes") else None)
    return db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))


_TARGET_TOOL_NOTES = {
    "gemini": (
        "Target Tool: Google Gemini / Veo\n"
        "- Paste this entire prompt directly into gemini.google.com/app (Video generation).\n"
        "- Keep timing cues tight and emphasize clear subject framing, smooth camera motion, and on-screen text placement."
    ),
    "sora": (
        "Target Tool: OpenAI Sora\n"
        "- Emphasize cinematic lighting, continuous camera choreography, realistic textures, and diegetic sound design."
    ),
    "kling": (
        "Target Tool: Kling AI\n"
        "- Describe concrete subject motion, depth of field, camera push/pan speed, and crisp foreground-to-background separation."
    ),
    "universal": (
        "Target Tool: Any AI Video Generator (Gemini / Veo / Sora / Kling / Runway)\n"
        "- Follow the scene timing, visual grammar, typography, and pacing strictly from start to finish."
    ),
}


def build_detailed_prompt(
    user_id: int,
    *,
    skill_id: str,
    title: str,
    language: str = "English",
    target_duration: int = 30,
    copy_name: str = "",
    target_tool: str = "gemini",
    notes: str = "",
    use_ai: bool = False,
) -> dict:
    """Build a detailed, copy-ready video generation prompt from the selected skill.

    When ``use_ai`` is False (default), returns an instant skill-grounded blueprint
    prompt using the skill's actual ``SKILL.md`` / ``config.json`` rules without
    requiring an API key or slow TTS/video rendering. When ``use_ai`` is True, calls
    the user's Gemini key (or server Groq key) to write a full scene-by-scene script
    and SEO copy first — still skipping TTS/FFmpeg so it returns fast.
    """
    skill = skills.get_skill(skill_id)
    if not skill:
        raise StudioError("Selected skill was not found in skills/.")
    clean_title = re.sub(r"\s+", " ", str(title or "")).strip()
    if len(clean_title) < 3:
        raise StudioError("Enter a video topic or title of at least 3 characters.")
    clean_copy = re.sub(r"\s+", " ", str(copy_name or "")).strip()[:60]
    clean_notes = re.sub(r"\s+", " ", str(notes or "")).strip()[:400]
    clean_lang = "Hinglish" if str(language or "").strip().lower() == "hinglish" else "English"
    clean_tool = str(target_tool or "gemini").strip().lower()
    if clean_tool not in _TARGET_TOOL_NOTES:
        clean_tool = "universal"
    duration = int(target_duration or 30)
    if duration not in ALLOWED_LENGTHS:
        duration = max(15, min(duration, 240))

    aspect = str(skill.get("aspect_ratio") or "9:16")
    res = skill.get("resolution") or [1080, 1920]
    res_label = f"{res[0]}x{res[1]}" if isinstance(res, (list, tuple)) and len(res) >= 2 else "1080x1920"
    style_summary = re.sub(r"\s+", " ", str(skill.get("tagline") or skill.get("description") or "")).strip()
    pacing = str(skill.get("pacing_rules") or "").strip()
    cues = [str(c).strip() for c in (skill.get("sample_cues") or []) if str(c).strip()]
    skill_rules = str(skill.get("gemini_system_prompt") or "").strip()[:3200]

    # Optionally generate a full scene-by-scene script with Gemini/Groq (no audio/render)
    if use_ai:
        gem_payload = store.get_payload(user_id, "gemini") or {}
        gem_key = str(gem_payload.get("api_key") or "").strip() or config.gemini_env_api_key()
        groq_key = config.groq_api_key()
        if not gem_key and not groq_key:
            raise StudioError("Connect a Gemini API key first (click 'Gemini Key' in the top bar) to write an AI script — or use 'Generate Detailed Prompt' for an instant prompt.")
        script, seo, provider = _generate_script_and_seo(
            gem_key,
            skill,
            clean_title,
            clean_lang,
            duration,
            reference_context=clean_notes or None,
        )
        if clean_copy:
            script["copy_name"] = clean_copy
        prompt_text = gemini.build_gemini_video_prompt(
            skill,
            title=clean_title,
            language=clean_lang,
            script=script,
            seo=seo,
            target_duration=duration,
            include_music=True,
            copy_name=clean_copy,
        )
        prompt_text = _TARGET_TOOL_NOTES[clean_tool] + "\n\n" + prompt_text
        if clean_notes:
            prompt_text += f"\n\nExtra Creative Direction:\n{clean_notes}"
        tags = seo.get("tags") or []
        return {
            "mode": "ai",
            "provider": provider,
            "skill_id": skill["id"],
            "skill_name": skill["name"],
            "title": clean_title,
            "language": clean_lang,
            "target_duration": duration,
            "target_tool": clean_tool,
            "copy_name": clean_copy,
            "prompt": prompt_text,
            "script": script,
            "seo": seo,
            "hashtags": [f"#{t}" for t in tags],
            "hashtags_text": " ".join(f"#{t}" for t in tags),
        }

    # Instant skill-grounded blueprint prompt (zero API key required)
    scene_count = 4 if duration <= 30 else 6 if duration <= 60 else 8 if duration <= 90 else 10
    seg_len = round(duration / scene_count, 1)
    beats = [
        ("HOOK", "Stop the scroll immediately with a bold visual contrast, big on-screen statement, and one curiosity question."),
        ("SETUP", "Establish the core subject and why the viewer should care right now using clean skill-matched framing."),
        ("POINT 1", "Deliver the first key fact or story beat with dynamic visual movement and crisp 3-5 word captions."),
        ("POINT 2", "Build momentum with a visual comparison, zoom/reveal, or concrete example."),
        ("TWIST / PROOF", "Show the surprising insight, number, or turning point with strong audio emphasis."),
        ("PAYOFF", "Tie the core lesson together cleanly with high-impact typography and motion."),
        ("DETAIL", "Add a second concrete takeaway or mini-example matching the skill's visual rhythm."),
        ("ESCALATION", "Raise the stakes or summarize the before-vs-after transformation."),
        ("RECAP", "Flash a fast visual recap of the main points with synchronized beats."),
        ("CTA", "Close with a punchy takeaway line, clean brand sign-off, and subtle subscribe/follow cue."),
    ]
    scene_lines: list[str] = []
    cursor = 0.0
    for i in range(scene_count):
        end = duration if i == scene_count - 1 else round(cursor + seg_len, 1)
        label, desc = beats[i] if i < len(beats) - 1 else beats[-1]
        if i == scene_count - 1:
            label, desc = beats[-1]
        cue_hint = cues[i % len(cues)] if cues else "Clean motion graphic matching skill style"
        scene_lines.append(
            f"Scene {i + 1} ({cursor:.1f}s–{end:.1f}s) [{label}]\n"
            f"  Goal: {desc}\n"
            f"  Visual / camera cue: {cue_hint}\n"
            f"  On-screen text: Short punchy headline (3–6 words max), high contrast, easy to read on mobile.\n"
            f"  Voiceover pacing: Natural, crisp delivery in {clean_lang} (~{max(10, int(seg_len * 2.4))} words)."
        )
        cursor = end

    parts = [
        "=== DETAILED VIDEO GENERATION PROMPT ===",
        _TARGET_TOOL_NOTES[clean_tool],
        "",
        f"Topic / Title: {clean_title}",
        f"Skill Format: {skill['name']} (`skills/{skill['id']}`)",
        f"Format & Dimensions: {duration} seconds · {aspect} ({res_label})",
        f"Language: {clean_lang}",
    ]
    if clean_copy:
        parts.append(f"Channel / Watermark Name: {clean_copy}")
    if style_summary:
        parts.append(f"Style Summary: {style_summary}")
    if pacing:
        parts.append(f"Pacing Rules: {pacing}")
    if clean_notes:
        parts.append(f"Custom Direction / Notes: {clean_notes}")
    parts.append("")
    parts.append("STRICT SKILL RULES & VISUAL GRAMMAR (follow every detail):")
    parts.append(skill_rules if skill_rules else style_summary or "Keep visuals bold, clean, high-contrast, and editorial.")
    parts.append("")
    if cues:
        parts.append("Signature Visual Cues:")
        for c in cues:
            parts.append(f"- {c}")
        parts.append("")
    parts.append(f"SCENE-BY-SCENE BLUEPRINT ({scene_count} scenes, {duration}s total):")
    parts.extend(scene_lines)
    parts.extend([
        "",
        "AUDIO & FINISHING:",
        f"- Generate clear, expressive {clean_lang} voiceover synced strictly to each scene timestamp.",
        "- Layer subtle, style-matched background music and clean transition SFX ducked under the voice.",
        "- Burn in clean, readable captions matching the skill's typography and color palette.",
        "- Avoid generic stock transitions, cluttered text walls, or watermarks other than the channel name above.",
    ])

    return {
        "mode": "blueprint",
        "provider": "skill-template",
        "skill_id": skill["id"],
        "skill_name": skill["name"],
        "title": clean_title,
        "language": clean_lang,
        "target_duration": duration,
        "target_tool": clean_tool,
        "copy_name": clean_copy,
        "prompt": "\n".join(parts),
        "script": None,
        "seo": None,
        "hashtags": [],
        "hashtags_text": "",
    }
