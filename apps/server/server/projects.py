"""Video project pipeline: Gemini storyboard → local audio (voice-over + music)
→ local render → revision loop → final packaging (SEO, 4:5 thumbnail, tracker
row, scheduled uploads).

Each step runs in a daemon worker thread and updates the project row so the
studio UI can poll real progress. Audio is built in the same run as the video
and muxed into the same MP4, so one click yields a finished video with sound.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi import HTTPException

from . import audio, config, crypto, db, gemini, notifications, renderer, scheduler, security, skills, store, tracker

log = logging.getLogger("replace.projects")

ACTIVE_STATUSES = {"queued", "generating", "rendering", "revising", "packaging"}

_ALLOWED_COLUMNS = {
    "status",
    "error",
    "version",
    "script_json",
    "seo_json",
    "package_path",
    "audio_json",
    "feedback_log",
    "updated_at",
}


class PipelineError(Exception):
    """User-readable pipeline failure."""


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return slug[:40].strip("-") or "project"


def _update_project(project_id: int, **fields) -> None:
    safe_fields = {key: value for key, value in fields.items() if key in _ALLOWED_COLUMNS}
    if not safe_fields:
        return
    safe_fields.setdefault("updated_at", db.utcnow_iso())
    assignments = ", ".join(f"{key}=?" for key in safe_fields)
    params = list(safe_fields.values()) + [project_id]
    with db.db() as conn:
        conn.execute(f"UPDATE projects SET {assignments} WHERE id=?", params)


def _friendly_error(exc: Exception) -> str:
    if isinstance(exc, (PipelineError, gemini.GeminiError, renderer.RenderError, security.ValidationError, crypto.CryptoError)):
        return str(exc)
    if isinstance(exc, PermissionError):
        return "A file is locked by another program (close Excel or your video player) and try again."
    if isinstance(exc, MemoryError):
        return "The render ran out of memory. Close some apps and try again."
    log.exception("Unexpected pipeline error")
    return "Something went wrong while building this project. Please try again."


def _fail(project_id: int, exc: Exception) -> None:
    message = _friendly_error(exc)[:400]
    try:
        _update_project(project_id, status="failed", error=message)
    except Exception:
        log.exception("Could not mark project %s as failed", project_id)


INTERRUPTED_RUN_MESSAGE = (
    "RePlace stopped before this run finished (the server was closed or restarted mid-run). "
    "Press Retry draft generation to start again."
)


def recover_interrupted_runs() -> int:
    """Fail projects whose worker died with a previous server process.

    Pipeline steps run in in-process daemon threads. If RePlace is stopped or
    crashes mid-run, no thread is left to finish or fail the project, so it
    would sit in an active status forever and Retry/Delete would stay locked.
    Called once at startup, before any new worker starts.
    """
    placeholders = ",".join("?" for _ in ACTIVE_STATUSES)
    now = db.utcnow_iso()
    with db.db() as conn:
        cur = conn.execute(
            f"UPDATE projects SET status='failed', error=?, updated_at=? WHERE status IN ({placeholders})",
            [INTERRUPTED_RUN_MESSAGE, now, *sorted(ACTIVE_STATUSES)],
        )
        return int(cur.rowcount or 0)


def _gemini_credentials(user_id: int) -> tuple[str, str | None]:
    payload = store.get_payload(user_id, "gemini") or {}
    key = str(payload.get("api_key") or "").strip() or config.gemini_env_api_key()
    if not key:
        raise PipelineError("Your Gemini API key is not connected. Add it with the key helper, then try again.")
    model = str(payload.get("model") or "").strip() or None
    return key, model


def _package_dir(project: dict) -> Path:
    slug = slugify(project.get("title") or "")
    rel = Path(str(project["skill_id"])) / f"{slug}-{int(project['id'])}"
    return security.safe_resolve_under(config.videos_dir(), rel)


def _reference_context(project: dict) -> str | None:
    url = project.get("reference_url")
    if not url:
        return None
    try:
        ref = security.fetch_reference(url)
        return f"Source URL: {ref['url']}\nPage title: {ref['title']}\nPage text:\n{ref['text']}"
    except security.ValidationError as exc:
        log.info("Reference URL skipped for project %s: %s", project.get("id"), exc)
        return None


def _rel_to_videos(path: Path) -> str:
    return path.resolve().relative_to(config.videos_dir()).as_posix()


def _audio_meta_for_video(meta: dict, attached: bool, had_track: bool) -> dict:
    """Reconcile audio metadata with what actually ended up inside the MP4."""
    result = dict(meta or {})
    if attached:
        result["has_audio"] = True
        return result
    result["has_audio"] = False
    result["music"] = False
    result["narration"] = False
    result["narration_source"] = "none"
    result["voice"] = ""
    result["scenes_narrated"] = 0
    if not result.get("reason"):
        result["reason"] = (
            "Audio was generated but could not be muxed into the video; this draft is silent."
            if had_track
            else "No audio track was available for this draft."
        )
    return result


def _render_with_audio(project: dict, skill_id: str, script: dict, api_key: str, video_path: Path) -> tuple[dict, dict]:
    """Build voice-over + music, then render the video and mux audio in one pass.

    Returns the (possibly retimed) script and the audio metadata to store.
    Audio or muxing failures never fail the draft: the silent cut is saved.
    """
    with tempfile.TemporaryDirectory(prefix="replace_audio_") as audio_tmp:
        try:
            result = audio.build_audio_track(skill_id, project, script, Path(audio_tmp), api_key=api_key)
        except Exception:  # noqa: BLE001 - audio must never block a draft
            log.exception("Audio track build failed for project %s", project.get("id"))
            result = {
                "path": None,
                "script": script,
                "meta": {
                    "has_audio": False,
                    "music": False,
                    "narration": False,
                    "narration_source": "none",
                    "voice": "",
                    "scenes_narrated": 0,
                    "scenes_total": len(script.get("scenes") or []),
                    "reason": "Audio generation was unavailable for this draft.",
                },
            }
        final_script = result.get("script") or script
        audio_path = result.get("path")
        meta = dict(result.get("meta") or {})
        attached = renderer.render_video(skill_id, project, final_script, video_path, audio_path=audio_path)
        meta = _audio_meta_for_video(meta, attached, audio_path is not None)
        return final_script, meta


# ── Draft generation (v1) ───────────────────────────────────────────────────

def start_draft_generation(project_id: int, initial_script: dict | None = None) -> None:
    threading.Thread(
        target=_run_draft,
        args=(project_id, initial_script),
        name=f"draft-{project_id}",
        daemon=True,
    ).start()


def _run_draft(project_id: int, initial_script: dict | None = None) -> None:
    try:
        project = db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))
        if not project:
            return
        _update_project(project_id, status="generating", error=None, audio_json=None)
        api_key, model = _gemini_credentials(project["user_id"])
        skill = skills.get_skill(project["skill_id"])
        if initial_script and isinstance(initial_script.get("scenes"), list) and initial_script["scenes"]:
            script = initial_script
        else:
            ref_ctx = _reference_context(project)
            script = gemini.generate_script(api_key, skill, project, ref_ctx, model=model)

        _update_project(project_id, status="rendering")
        version = int(project.get("version") or 0) + 1
        pkg_dir = _package_dir(project)
        pkg_dir.mkdir(parents=True, exist_ok=True)
        video_path = pkg_dir / f"draft_v{version}.mp4"
        script, audio_meta = _render_with_audio(project, skill["id"], script, api_key, video_path)
        video_rel = _rel_to_videos(video_path)

        now = db.utcnow_iso()
        script_json = json.dumps(script, ensure_ascii=False)
        audio_json = json.dumps(audio_meta, ensure_ascii=False)
        with db.db() as conn:
            conn.execute(
                "INSERT INTO versions (project_id, version, script_json, feedback, video_path, audio_json, created_at) VALUES (?,?,?,?,?,?,?)",
                (project_id, version, script_json, None, video_rel, audio_json, now),
            )
            conn.execute(
                "UPDATE projects SET status='draft_ready', version=?, script_json=?, audio_json=?, error=NULL, updated_at=? WHERE id=?",
                (version, script_json, audio_json, now, project_id),
            )
        sound_note = _sound_note(audio_meta)
        notifications.dispatch_alert(
            project["user_id"],
            project,
            f"Draft v{version} ready — {project['title']}",
            f"Your {skill['name']} draft is rendered with {sound_note}. Open RePlace to preview it, request changes, or approve & package.",
        )
    except Exception as exc:  # noqa: BLE001
        _fail(project_id, exc)


def _sound_note(audio_meta: dict | None) -> str:
    meta = audio_meta or {}
    if not meta.get("has_audio"):
        return "no audio track (audio was unavailable for this draft)"
    if meta.get("narration") and meta.get("music"):
        return "voice-over + music"
    if meta.get("narration"):
        return "voice-over"
    return "music"


# ── Revision loop (draft v2, v3, …) ─────────────────────────────────────────

def start_revision(project_id: int, feedback: str) -> None:
    threading.Thread(target=_run_revision, args=(project_id, feedback), name=f"revise-{project_id}", daemon=True).start()


def _run_revision(project_id: int, feedback: str) -> None:
    try:
        project = db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))
        if not project:
            return
        _update_project(project_id, status="revising", error=None, audio_json=None)
        api_key, model = _gemini_credentials(project["user_id"])
        skill = skills.get_skill(project["skill_id"])
        try:
            previous = json.loads(project.get("script_json") or "{}")
        except ValueError:
            previous = {}
        if not previous.get("scenes"):
            raise PipelineError("No draft storyboard exists to revise. Generate a draft first.")

        script = gemini.revise_script(api_key, skill, project, previous, feedback, model=model)
        _update_project(project_id, status="rendering")

        version = int(project.get("version") or 0) + 1
        pkg_dir = _package_dir(project)
        pkg_dir.mkdir(parents=True, exist_ok=True)
        video_path = pkg_dir / f"draft_v{version}.mp4"
        script, audio_meta = _render_with_audio(project, skill["id"], script, api_key, video_path)
        video_rel = _rel_to_videos(video_path)

        now = db.utcnow_iso()
        script_json = json.dumps(script, ensure_ascii=False)
        audio_json = json.dumps(audio_meta, ensure_ascii=False)
        try:
            feedback_log = json.loads(project.get("feedback_log") or "[]")
        except ValueError:
            feedback_log = []
        if not isinstance(feedback_log, list):
            feedback_log = []
        feedback_log.append({"version": version, "feedback": feedback.strip()[:1500], "created_at": now})
        with db.db() as conn:
            conn.execute(
                "INSERT INTO versions (project_id, version, script_json, feedback, video_path, audio_json, created_at) VALUES (?,?,?,?,?,?,?)",
                (project_id, version, script_json, feedback.strip()[:1500], video_rel, audio_json, now),
            )
            conn.execute(
                "UPDATE projects SET status='draft_ready', version=?, script_json=?, audio_json=?, feedback_log=?, seo_json=NULL, error=NULL, updated_at=? WHERE id=?",
                (version, script_json, audio_json, json.dumps(feedback_log, ensure_ascii=False), now, project_id),
            )
        notifications.dispatch_alert(
            project["user_id"],
            project,
            f"Draft v{version} ready — {project['title']}",
            f"Gemini applied your notes and rendered Draft v{version} with {_sound_note(audio_meta)}. Preview it and approve when it feels right.",
        )
    except Exception as exc:  # noqa: BLE001
        _fail(project_id, exc)


# ── Final approve & package ──────────────────────────────────────────────────

def start_packaging(project_id: int) -> None:
    threading.Thread(target=_run_packaging, args=(project_id,), name=f"package-{project_id}", daemon=True).start()


def _enqueue_scheduled_jobs(project: dict, skill_id: str) -> int:
    rows = db.query_all(
        "SELECT * FROM schedules WHERE user_id=? AND skill_id=? AND enabled=1 ORDER BY id",
        (project["user_id"], skill_id),
    )
    queued = 0
    for schedule in rows:
        connection = db.query_one("SELECT * FROM connections WHERE id=? AND user_id=?", (schedule["connection_id"], project["user_id"]))
        if not connection or connection.get("status") != "connected":
            continue
        platform = schedule.get("platform")
        provider_ok = (platform == "youtube" and connection.get("provider") == "youtube") or (
            platform == "instagram" and connection.get("provider") == "meta"
        )
        if not provider_ok:
            continue
        try:
            times = json.loads(schedule.get("times_json") or "[]")
        except ValueError:
            times = []
        if platform == "instagram" and not config.public_media_base_url():
            notifications.add_notification(
                project["user_id"],
                "Instagram auto-publish is paused: set PUBLIC_MEDIA_BASE_URL in .env or use the Copy-Paste & Save export.",
                "warning",
                project["id"],
            )
            continue
        scheduled_at = scheduler.next_occurrence(times)
        now = db.utcnow_iso()
        db.execute(
            "INSERT INTO publish_queue (user_id, project_id, platform, connection_id, scheduled_at, status, attempts, created_at, updated_at) "
            "VALUES (?,?,?,?,?,'queued',0,?,?)",
            (project["user_id"], project["id"], platform, connection["id"], scheduled_at, now, now),
        )
        queued += 1
    return queued


def _run_packaging(project_id: int) -> None:
    try:
        project = db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))
        if not project:
            return
        _update_project(project_id, status="packaging", error=None)
        api_key, model = _gemini_credentials(project["user_id"])
        skill = skills.get_skill(project["skill_id"])
        try:
            script = json.loads(project.get("script_json") or "{}")
        except ValueError:
            script = {}
        if not script.get("scenes"):
            raise PipelineError("No approved storyboard found. Generate a draft first.")

        version = int(project.get("version") or 0)
        pkg_dir = _package_dir(project)
        video_path = pkg_dir / f"draft_v{version}.mp4"
        if not video_path.is_file():
            raise PipelineError("The approved draft video file is missing. Generate the draft again.")

        seo = gemini.generate_seo(api_key, skill, project, script, model=model)
        thumb_path = pkg_dir / "thumbnail.png"
        thumb = renderer.render_thumbnail(skill["id"], project, seo)
        thumb.save(thumb_path, "PNG")

        video_rel = _rel_to_videos(video_path)
        thumb_rel = _rel_to_videos(thumb_path)
        try:
            tracker.log_content_row(
                skill=skill,
                project=project,
                seo=seo,
                version=version,
                video_rel=video_rel,
                thumb_rel=thumb_rel,
            )
        except PermissionError as exc:
            raise PipelineError("content_tracker.xlsx is open in another program. Close it and approve again.") from exc

        pkg_rel = _rel_to_videos(pkg_dir)
        queued = _enqueue_scheduled_jobs(project, skill["id"])
        now = db.utcnow_iso()
        with db.db() as conn:
            conn.execute(
                "UPDATE projects SET status='packaged', seo_json=?, package_path=?, error=NULL, updated_at=? WHERE id=?",
                (json.dumps(seo, ensure_ascii=False), pkg_rel, now, project_id),
            )
        extra = f" {queued} scheduled upload(s) queued." if queued else ""
        try:
            audio_meta = json.loads(project.get("audio_json") or "{}")
        except ValueError:
            audio_meta = {}
        video_note = "the video + audio .mp4" if audio_meta.get("has_audio") else "the .mp4"
        notifications.dispatch_alert(
            project["user_id"],
            project,
            f"Final package ready — {project['title']}",
            f"v{version} is packaged: SEO copy, a 4:5 thumbnail, {video_note} and a content_tracker.xlsx row are ready.{extra}",
        )
    except Exception as exc:  # noqa: BLE001
        _fail(project_id, exc)


def attach_audio_to_version(project_id: int, version: int | None = None) -> dict:
    """Generate and mux voiceover + optional music into an existing rendered MP4."""
    project = db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))
    if not project:
        raise PipelineError("Project not found.")
    target_version = int(version or project.get("version") or 0)
    if target_version <= 0:
        raise PipelineError("No rendered draft exists yet.")
    vrow = db.query_one(
        "SELECT * FROM versions WHERE project_id=? AND version=?",
        (project_id, target_version),
    )
    if not vrow:
        raise PipelineError("Draft version not found.")
    video_path = security.safe_resolve_under(config.videos_dir(), vrow["video_path"])
    if not video_path.is_file():
        raise PipelineError("The draft video file is missing.")
    try:
        script = json.loads(vrow.get("script_json") or project.get("script_json") or "{}")
    except ValueError:
        script = {}
    if not script.get("scenes"):
        raise PipelineError("No storyboard script is saved for this draft.")
    api_key = ""
    try:
        api_key, _ = _gemini_credentials(project["user_id"])
    except PipelineError:
        api_key = ""
    with tempfile.TemporaryDirectory(prefix="replace_attach_") as audio_tmp:
        result = audio.build_audio_track(project["skill_id"], project, script, Path(audio_tmp), api_key=api_key or None)
        audio_path = result.get("path")
        meta = dict(result.get("meta") or {})
        if not audio_path or not Path(audio_path).is_file():
            raise PipelineError(meta.get("reason") or "Could not generate audio for this draft.")
        out_tmp = video_path.with_name(f".mux_{target_version}.mp4")
        try:
            renderer.mux_audio(video_path, Path(audio_path), out_tmp, pad_short_audio=True)
            out_tmp.replace(video_path)
        except Exception as exc:
            out_tmp.unlink(missing_ok=True)
            raise PipelineError(f"Could not merge audio into the video: {exc}") from exc
        meta = _audio_meta_for_video(meta, renderer.probe_has_audio(video_path), True)
    audio_json = json.dumps(meta, ensure_ascii=False)
    now = db.utcnow_iso()
    with db.db() as conn:
        conn.execute("UPDATE versions SET audio_json=? WHERE id=?", (audio_json, vrow["id"]))
        if target_version == int(project.get("version") or 0):
            conn.execute("UPDATE projects SET audio_json=?, updated_at=? WHERE id=?", (audio_json, now, project_id))
    return meta


# ── Deletion helpers ─────────────────────────────────────────────────────────

def delete_project(project: dict) -> bool:
    if project.get("status") in ACTIVE_STATUSES:
        raise HTTPException(status_code=409, detail="This project is still processing. Wait for it to finish.")
    package = project.get("package_path")
    if package:
        try:
            target = security.safe_resolve_under(config.videos_dir(), package)
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
        except security.ValidationError:
            log.warning("Refusing to delete unexpected package path for project %s", project.get("id"))
    with db.db() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id=? AND user_id=?", (project["id"], project["user_id"]))
    return cur.rowcount == 1
