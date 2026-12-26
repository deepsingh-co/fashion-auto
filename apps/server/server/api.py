"""FastAPI application for RePlace — routes, middleware and dependencies."""
from __future__ import annotations

import json
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from urllib.parse import quote, unquote, urlencode

from . import (
    audio,
    auth,
    config,
    connections,
    crypto,
    db,
    gemini,
    notifications,
    projects,
    publisher,
    scheduler,
    security,
    skills,
    store,
    studio,
    tracker,
)

log = logging.getLogger("replace.api")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
    "media-src 'self' blob:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
    "base-uri 'self'; form-action 'self'; object-src 'none'"
)
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


# ── Request models ───────────────────────────────────────────────────────────

class GeminiKeyIn(BaseModel):
    api_key: str = Field(min_length=1, max_length=300)


class ProjectIn(BaseModel):
    skill_id: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=1, max_length=140)
    reference_url: str | None = Field(default=None, max_length=2048)
    language: str = "English"
    alert_method: str = "in_app"
    target_duration: int | None = Field(default=None, ge=15, le=240)
    voice_name: str | None = Field(default="Kore", max_length=80)
    voice_accent: str | None = Field(default="en-US", max_length=40)
    voice_tone: str | None = Field(default="Conversational", max_length=40)
    voice_engine: str | None = Field(default="auto", max_length=40)
    speed_shift: float = Field(default=1.0, ge=0.75, le=1.5)
    include_music: bool = True


class SkillIn(BaseModel):
    id: str = Field(default="", max_length=60)
    name: str = Field(min_length=2, max_length=80)
    tagline: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=600)
    aspect_ratio: str = Field(default="9:16", max_length=12)
    duration_min: int = Field(default=20, ge=5, le=300)
    duration_max: int = Field(default=60, ge=5, le=300)
    scenes_min: int = Field(default=4, ge=1, le=16)
    scenes_max: int = Field(default=8, ge=1, le=16)
    accent_color: str = Field(default="#DC2626", max_length=16)
    pacing_rules: str = Field(default="", max_length=600)
    preview_headline: str = Field(default="", max_length=60)
    sample_cues: list[str] | str = Field(default_factory=list)
    prompt_template: str = Field(min_length=12, max_length=20000)
    save_format: str = Field(default="folder", max_length=12)


class SkillUploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=135000)


class SkillGitHubIn(BaseModel):
    repo_url: str = Field(min_length=10, max_length=300)
    slug: str | None = Field(default=None, max_length=60)


class StudioPromptIn(BaseModel):
    skill_id: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=3, max_length=140)
    language: str = Field(default="English", max_length=24)
    target_duration: int = Field(default=30, ge=15, le=240)
    copy_name: str = Field(default="", max_length=60)
    target_tool: str = Field(default="gemini", max_length=24)
    notes: str = Field(default="", max_length=400)
    use_ai: bool = False


class StudioGenerateIn(BaseModel):
    skill_id: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=3, max_length=140)
    copy_name: str = Field(default="", max_length=60)
    voice_name: str = Field(default="Kore", max_length=80)
    voice_accent: str = Field(default="en-US", max_length=40)
    voice_tone: str = Field(default="Conversational", max_length=40)
    voice_engine: str = Field(default="auto", max_length=40)
    speed_shift: float = Field(default=1.0, ge=0.75, le=1.5)
    target_duration: int = Field(default=30, ge=15, le=240)
    include_music: bool = True
    reference_url: str | None = Field(default=None, max_length=2048)


class StudioRespeedIn(BaseModel):
    speed_shift: float = Field(default=1.0, ge=0.75, le=1.5)


class StudioRenderIn(BaseModel):
    alert_method: str = "in_app"


class FolderScanIn(BaseModel):
    folder_path: str = Field(min_length=1, max_length=600)


class FolderImportIn(BaseModel):
    folder_path: str = Field(min_length=1, max_length=600)
    filename: str = Field(min_length=1, max_length=200)


class AttachAudioIn(BaseModel):
    version: int | None = Field(default=None, ge=1)


class FeedbackIn(BaseModel):
    feedback: str = Field(min_length=1, max_length=1500)


class SmtpIn(BaseModel):
    host: str = Field(min_length=1, max_length=200)
    port: int = Field(ge=1, le=65535)
    username: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=400)
    from_addr: str = Field(default="", max_length=320)
    to_addr: str = Field(min_length=3, max_length=320)
    security: str = "ssl"


class TelegramIn(BaseModel):
    bot_token: str = Field(default="", max_length=300)
    chat_id: str = Field(min_length=1, max_length=64)


class TestAlertIn(BaseModel):
    channel: str = Field(min_length=1, max_length=20)


class ScheduleIn(BaseModel):
    skill_id: str = Field(min_length=1, max_length=60)
    platform: str = Field(min_length=1, max_length=20)
    connection_id: int = Field(ge=1)
    times: list[str] = Field(min_length=1, max_length=6)


# ── Small helpers ────────────────────────────────────────────────────────────

def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _add_security_headers(response: Response) -> None:
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = PERMISSIONS_POLICY
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"


def writer(request: Request) -> auth.AuthContext:
    """Dependency for every mutating route: session + Origin + CSRF."""
    ctx = auth.require_user(request)
    return auth.require_writer(request, ctx)


def _home_redirect(params: dict) -> RedirectResponse:
    query = urlencode({k: v for k, v in params.items() if v is not None})
    return RedirectResponse("/" + ("?" + query if query else ""), status_code=302)


def _skill_map() -> dict:
    return {s["id"]: s for s in skills.load_skills()}


def _alerts_payload(user_id: int) -> dict:
    smtp_meta = store.get_meta(user_id, "smtp")
    smtp_payload = store.get_payload(user_id, "smtp") or {}
    tg_meta = store.get_meta(user_id, "telegram")
    tg_payload = store.get_payload(user_id, "telegram") or {}
    return {
        "smtp": {
            "configured": bool(smtp_meta.get("host") and smtp_meta.get("to_addr")),
            "host": smtp_meta.get("host", ""),
            "port": int(smtp_meta.get("port") or 465),
            "username": smtp_meta.get("username", ""),
            "from_addr": smtp_meta.get("from_addr", ""),
            "to_addr": smtp_meta.get("to_addr", ""),
            "security": smtp_meta.get("security", "ssl"),
            "has_password": bool(smtp_payload.get("password")),
        },
        "telegram": {
            "configured": bool(tg_payload.get("bot_token") and tg_meta.get("chat_id")),
            "chat_id": tg_meta.get("chat_id", ""),
            "has_token": bool(tg_payload.get("bot_token")),
        },
    }


def _video_path_for(project: dict, version: int | None = None) -> tuple[Path | None, int | None]:
    target_version = int(version) if version is not None else int(project.get("version") or 0)
    if target_version <= 0:
        return None, None
    row = db.query_one(
        "SELECT video_path FROM versions WHERE project_id=? AND version=?",
        (project["id"], target_version),
    )
    rel = row["video_path"] if row else None
    if not rel and project.get("package_path") and target_version == int(project.get("version") or 0):
        rel = f"{project['package_path']}/draft_v{target_version}.mp4"
    if not rel:
        return None, target_version
    try:
        path = security.safe_resolve_under(config.videos_dir(), rel)
    except security.ValidationError:
        return None, target_version
    return (path if path.is_file() else None), target_version


def _thumbnail_path_for(project: dict) -> Path | None:
    if not project.get("seo_json") or not project.get("package_path"):
        return None
    try:
        path = security.safe_resolve_under(config.videos_dir(), Path(project["package_path"]) / "thumbnail.png")
    except security.ValidationError:
        return None
    return path if path.is_file() else None


def _serialize_project(project: dict, *, full: bool = False) -> dict:
    skill_info = _skill_map().get(project["skill_id"])
    script = None
    if project.get("script_json"):
        try:
            script = json.loads(project["script_json"])
        except ValueError:
            script = None
    audio_meta = None
    if project.get("audio_json"):
        try:
            parsed_audio = json.loads(project["audio_json"])
            audio_meta = parsed_audio if isinstance(parsed_audio, dict) else None
        except ValueError:
            audio_meta = None
    base = {
        "id": project["id"],
        "skill_id": project["skill_id"],
        "skill_name": skill_info["name"] if skill_info else project["skill_id"],
        "title": project["title"],
        "language": project["language"],
        "alert_method": project["alert_method"],
        "target_duration": project.get("target_duration"),
        "voice_name": project.get("voice_name") or "Kore",
        "voice_accent": project.get("voice_accent") or "en-US",
        "voice_tone": project.get("voice_tone") or "Conversational",
        "voice_engine": project.get("voice_engine") or "auto",
        "speed_shift": audio.clamp_speed(project.get("speed_shift"), 1.0),
        "include_music": bool(project.get("include_music", 1)),
        "status": project["status"],
        "version": int(project.get("version") or 0),
        "error": project.get("error"),
        "created_at": project["created_at"],
        "updated_at": project["updated_at"],
    }
    if not full:
        base["has_package"] = project["status"] == "packaged"
        base["has_audio"] = bool(audio_meta and audio_meta.get("has_audio"))
        return base

    seo = None
    if project.get("seo_json"):
        try:
            seo = json.loads(project["seo_json"])
        except ValueError:
            seo = None
    version_rows = db.query_all(
        "SELECT version, feedback, created_at, audio_json FROM versions WHERE project_id=? ORDER BY version",
        (project["id"],),
    )
    versions = []
    for row in version_rows:
        path, _ = _video_path_for(project, row["version"])
        row_audio = None
        if row.get("audio_json"):
            try:
                parsed_row_audio = json.loads(row["audio_json"])
                row_audio = parsed_row_audio if isinstance(parsed_row_audio, dict) else None
            except ValueError:
                row_audio = None
        versions.append(
            {
                "version": row["version"],
                "feedback": row["feedback"],
                "created_at": row["created_at"],
                "video_url": f"/api/projects/{project['id']}/media/video?version={row['version']}" if path else None,
                "audio": row_audio,
            }
        )
    video_path, _ = _video_path_for(project)
    thumb_path = _thumbnail_path_for(project)
    queue = db.query_all(
        "SELECT q.id, q.platform, q.status, q.scheduled_at, q.attempts, q.remote_id, q.last_error, "
        "c.display_name AS connection_name FROM publish_queue q "
        "LEFT JOIN connections c ON c.id = q.connection_id WHERE q.project_id=? ORDER BY q.id",
        (project["id"],),
    )
    try:
        feedback_log = json.loads(project.get("feedback_log") or "[]")
    except ValueError:
        feedback_log = []
    base.update(
        {
            "reference_url": project.get("reference_url") or "",
            "script": script,
            "seo": seo,
            "audio": audio_meta,
            "feedback_log": feedback_log if isinstance(feedback_log, list) else [],
            "versions": versions,
            "media": {
                "video_url": f"/api/projects/{project['id']}/media/video?version={project['version']}" if video_path else None,
                "thumbnail_url": f"/api/projects/{project['id']}/media/thumbnail?t={int(project['updated_at'].replace('-', '').replace(':', '').replace('T', '').replace('+', '')[:14] or 0)}"
                if thumb_path
                else None,
                "tracker_url": "/api/tracker.xlsx" if tracker.tracker_path().is_file() else None,
            },
            "queue": queue,
        }
    )
    return base


# ── App factory ──────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_db()
        crypto.ensure_master_key()
        try:
            recovered = projects.recover_interrupted_runs()
            if recovered:
                log.info("Marked %s interrupted pipeline run(s) as failed so they can be retried.", recovered)
        except Exception:
            log.exception("Could not recover interrupted pipeline runs")
        sched = scheduler.Scheduler(interval=10.0)
        app.state.scheduler = sched
        if os.environ.get("REPLACE_DISABLE_SCHEDULER") != "1":
            sched.start()
        yield
        sched.stop()

    app = FastAPI(
        title="RePlace",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    # ── Middleware: security headers + IP rate limiting ─────────────────────
    @app.middleware("http")
    async def security_middleware(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/"):
            ip = _client_ip(request)
            try:
                if path.startswith(("/api/auth/", "/api/connect/")):
                    security.check_rate_limit(ip, "oauth", 60, 60)
                elif path.startswith("/api/gemini"):
                    security.check_rate_limit(ip, "gemini", 30, 60)
                else:
                    security.check_rate_limit(ip, "api", 360, 60)
            except security.RateLimitError as exc:
                response = JSONResponse(
                    {"detail": str(exc)}, status_code=429, headers={"Retry-After": str(exc.retry_after)}
                )
                _add_security_headers(response)
                return response
        response = await call_next(request)
        _add_security_headers(response)
        if path.startswith("/api/") and not path.startswith("/api/skill-previews/") and not path.endswith(".xlsx"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # ── Exception handlers ──────────────────────────────────────────────────
    @app.exception_handler(security.ValidationError)
    async def validation_error_handler(request: Request, exc: security.ValidationError):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(security.RateLimitError)
    async def rate_limit_handler(request: Request, exc: security.RateLimitError):
        return JSONResponse(
            {"detail": str(exc)}, status_code=429, headers={"Retry-After": str(exc.retry_after)}
        )

    @app.exception_handler(studio.StudioError)
    async def studio_error_handler(request: Request, exc: studio.StudioError):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(crypto.CryptoError)
    async def crypto_error_handler(request: Request, exc: crypto.CryptoError):
        log.error("Crypto error on %s", request.url.path)
        return JSONResponse(
            {"detail": "Stored credentials could not be decrypted. Reconnect the affected integration."},
            status_code=400,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request: Request, exc: RequestValidationError):
        try:
            first = exc.errors()[0]
            loc = ".".join(str(part) for part in first.get("loc", []) if part not in ("body", "query", "path"))
            detail = f"Invalid input{(' (' + loc + ')') if loc else ''}: {first.get('msg', 'invalid value')}"
        except Exception:
            detail = "Invalid input."
        return JSONResponse({"detail": detail}, status_code=422)

    # ── Public endpoints ────────────────────────────────────────────────────
    @app.get("/api/health")
    def health():
        return {"status": "ok", "app": config.APP_NAME}

    @app.get("/api/config/status")
    def config_status():
        return {
            "app": config.APP_NAME,
            "google_login_configured": config.google_login_configured(),
            "meta_configured": config.meta_configured(),
            "app_base_url": config.app_base_url(),
            "redirect_uris": config.all_redirect_uris(),
            "public_media_base_url_configured": bool(config.public_media_base_url()),
        }

    @app.get("/api/skill-previews/{filename}")
    def skill_preview(filename: str):
        if not filename.endswith(".png"):
            raise HTTPException(status_code=404, detail="Preview not found.")
        skill_id = filename[:-4]
        try:
            skill = skills.get_skill(skill_id)
        except security.ValidationError:
            raise HTTPException(status_code=404, detail="Preview not found.")
        preview = skill.get("preview_path")
        if not preview or not Path(preview).is_file():
            raise HTTPException(status_code=404, detail="Preview not found.")
        media = "image/jpeg" if str(preview).lower().endswith((".jpg", ".jpeg")) else "image/png"
        return FileResponse(preview, media_type=media, headers={"Cache-Control": "public, max-age=3600"})

    # ── Google login ────────────────────────────────────────────────────────
    @app.get("/api/auth/google/start")
    def google_login_start(request: Request):
        security.check_rate_limit(_client_ip(request), "google_login", 20, 60)
        if not config.google_login_configured():
            return _home_redirect(
                {"auth_error": "Google sign-in is not configured yet. Fill GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env, then restart RePlace."}
            )
        return RedirectResponse(connections.start_google_login(), status_code=302)

    @app.get("/api/auth/google/callback")
    def google_login_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
        if error:
            return _home_redirect({"auth_error": "Google sign-in was cancelled."})
        if not code or not state:
            return _home_redirect({"auth_error": "Google sign-in response was incomplete. Please try again."})
        try:
            state_info = auth.consume_oauth_state(state, "google_login")
            tokens = auth.google_exchange_code(code, state_info["code_verifier"], state_info["redirect_uri"])
            info = auth.google_userinfo(str(tokens.get("access_token") or ""))
            with db.db() as conn:
                user_id = auth.upsert_google_user(conn, info)
                raw_token, _csrf = auth.create_session(conn, user_id)
            response = RedirectResponse("/", status_code=302)
            auth.set_session_cookie(response, raw_token)
            return response
        except (auth.OAuthStateError, auth.GoogleAuthError) as exc:
            return _home_redirect({"auth_error": str(exc)})
        except Exception:
            log.exception("Google login callback failed")
            return _home_redirect({"auth_error": "Google sign-in failed unexpectedly. Please try again."})

    @app.get("/api/me")
    def me(ctx: auth.AuthContext = Depends(auth.require_user)):
        user_id = ctx.user["id"]
        return {
            "user": {"id": user_id, "email": ctx.user["email"], "name": ctx.user["name"]},
            "csrf_token": ctx.csrf_token,
            "gemini": {"configured": bool((store.get_payload(user_id, "gemini") or {}).get("api_key"))},
            "groq_configured": bool(config.groq_api_key()),
            "alerts": _alerts_payload(user_id),
            "app_base_url": config.app_base_url(),
        }

    @app.post("/api/auth/logout")
    def logout(ctx: auth.AuthContext = Depends(writer)):
        auth.delete_session(ctx.session_token_hash)
        response = JSONResponse({"ok": True})
        auth.clear_session_cookie(response)
        return response

    # ── Gemini key helper ───────────────────────────────────────────────────
    @app.post("/api/gemini/key")
    def save_gemini_key(payload: GeminiKeyIn, request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "gemini_verify", 15, 60)
        key = payload.api_key.strip()
        try:
            model = gemini.verify_api_key(key)
        except gemini.GeminiError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        store.save_secret(
            ctx.user["id"],
            "gemini",
            {"api_key": key, "model": model},
            {"verified_at": db.utcnow_iso(), "model": model},
        )
        # Never echo the raw key back to the browser.
        return {"configured": True}

    @app.delete("/api/gemini/key")
    def remove_gemini_key(ctx: auth.AuthContext = Depends(writer)):
        store.delete_secret(ctx.user["id"], "gemini")
        return {"configured": False}

    # ── Skills ──────────────────────────────────────────────────────────────
    @app.get("/api/skills")
    def list_skills(ctx: auth.AuthContext = Depends(auth.require_user)):
        return {"skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.post("/api/skills", status_code=201)
    def create_skill(payload: SkillIn, ctx: auth.AuthContext = Depends(writer)):
        created = skills.save_custom_skill(payload.model_dump(), allow_existing=False)
        return {"skill": skills.public_skill(created), "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.post("/api/skills/upload", status_code=201)
    def upload_skill(payload: SkillUploadIn, ctx: auth.AuthContext = Depends(writer)):
        created = skills.import_custom_skill_file(payload.filename, payload.content)
        return {"skill": skills.public_skill(created), "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.get("/api/skills/{skill_id}/custom")
    def get_custom_skill(skill_id: str, ctx: auth.AuthContext = Depends(auth.require_user)):
        return {"skill": skills.get_custom_skill_editable(skill_id)}

    @app.post("/api/skills/import-github", status_code=201)
    def import_skill_github(payload: SkillGitHubIn, request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "skill_import", 10, 60)
        created = skills.import_skill_from_github(payload.repo_url, payload.slug)
        return {"skill": skills.public_skill(created), "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.post("/api/skills/import-zip", status_code=201)
    async def import_skill_zip(request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "skill_import", 10, 60)
        cl = request.headers.get("content-length")
        if cl:
            try:
                if int(cl) > 125 * 1024 * 1024:
                    raise HTTPException(status_code=413, detail="ZIP archive exceeds the 120 MB limit.")
            except ValueError:
                pass
        raw = await request.body()
        filename = unquote(request.headers.get("x-filename") or "custom-skill.zip")
        slug = unquote(request.headers.get("x-slug") or "") or None
        created = skills.import_skill_from_zip(filename, raw, slug)
        return {"skill": skills.public_skill(created), "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.get("/api/skills/{skill_id}/export")
    def export_skill(skill_id: str, fmt: str = "md", ctx: auth.AuthContext = Depends(auth.require_user)):
        clean_fmt = "json" if fmt == "json" else "md"
        filename, media_type, content = skills.export_custom_skill(skill_id, clean_fmt)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.put("/api/skills/{skill_id}")
    def update_skill(skill_id: str, payload: SkillIn, ctx: auth.AuthContext = Depends(writer)):
        data = payload.model_dump()
        data["id"] = skill_id
        updated = skills.save_custom_skill(data, allow_existing=True)
        return {"skill": skills.public_skill(updated), "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    @app.delete("/api/skills/{skill_id}")
    def remove_skill(skill_id: str, ctx: auth.AuthContext = Depends(writer)):
        skills.delete_custom_skill(skill_id)
        return {"ok": True, "skills": [skills.public_skill(s) for s in skills.load_skills()]}

    # ── Streamlined Studio (script + voiceover + SEO + Gemini handoff) ──────
    @app.get("/api/studio/options")
    def studio_options(ctx: auth.AuthContext = Depends(auth.require_user)):
        opts = audio.voice_options()
        opts["gemini_configured"] = bool(
            (store.get_payload(ctx.user["id"], "gemini") or {}).get("api_key") or config.gemini_env_api_key()
        )
        opts["groq_configured"] = bool(config.groq_api_key())
        opts["output_watch_dir"] = config.output_watch_dir()
        return opts

    @app.get("/api/studio/generations")
    def list_generations(ctx: auth.AuthContext = Depends(auth.require_user)):
        rows = db.query_all(
            "SELECT * FROM studio_generations WHERE user_id=? ORDER BY id DESC LIMIT 20",
            (ctx.user["id"],),
        )
        return {"generations": [studio.serialize_generation(r) for r in rows]}

    @app.get("/api/studio/generations/{gen_id}")
    def get_generation(gen_id: int, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, ctx.user["id"]))
        if not row:
            raise HTTPException(status_code=404, detail="Generation not found.")
        return studio.serialize_generation(row)

    @app.post("/api/studio/prompt")
    def studio_prompt(payload: StudioPromptIn, request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "studio_prompt", 40, 60)
        return studio.build_detailed_prompt(
            ctx.user["id"],
            skill_id=payload.skill_id,
            title=payload.title,
            language=payload.language,
            target_duration=payload.target_duration,
            copy_name=payload.copy_name,
            target_tool=payload.target_tool,
            notes=payload.notes,
            use_ai=payload.use_ai,
        )

    @app.post("/api/studio/generate", status_code=201)
    def studio_generate(payload: StudioGenerateIn, request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "studio_generate", 20, 60)
        return studio.create_generation(
            ctx.user["id"],
            skill_id=payload.skill_id,
            title=payload.title,
            copy_name=payload.copy_name,
            voice_name=payload.voice_name,
            voice_accent=payload.voice_accent,
            voice_tone=payload.voice_tone,
            voice_engine=payload.voice_engine,
            speed_shift=payload.speed_shift,
            target_duration=payload.target_duration,
            include_music=payload.include_music,
            reference_url=payload.reference_url,
        )

    @app.post("/api/studio/generations/{gen_id}/respeed")
    def respeed_generation(gen_id: int, payload: StudioRespeedIn, ctx: auth.AuthContext = Depends(writer)):
        return studio.respeed_generation(ctx.user["id"], gen_id, payload.speed_shift)

    @app.get("/api/studio/generations/{gen_id}/audio")
    def generation_audio(gen_id: int, download: int = 0, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, ctx.user["id"]))
        if not row or not row.get("audio_path"):
            raise HTTPException(status_code=404, detail="Audio file not available.")
        try:
            path = security.safe_resolve_under(config.videos_dir(), row["audio_path"])
        except security.ValidationError:
            raise HTTPException(status_code=404, detail="Audio file not available.")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Audio file not available.")
        filename = f"{projects.slugify(row['title'])}_voiceover.wav" if download else None
        return FileResponse(path, media_type="audio/wav", filename=filename)

    @app.get("/api/studio/generations/{gen_id}/video")
    def generation_video(gen_id: int, kind: str = "auto", download: int = 0, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = db.query_one("SELECT * FROM studio_generations WHERE id=? AND user_id=?", (gen_id, ctx.user["id"]))
        if not row:
            raise HTTPException(status_code=404, detail="Generation not found.")
        rel = None
        suffix = "video"
        if kind == "merged" or (kind == "auto" and row.get("merged_video_path")):
            rel = row.get("merged_video_path")
            suffix = "with_audio"
        elif kind == "imported" or (kind == "auto" and row.get("imported_video_path")):
            rel = row.get("imported_video_path")
            suffix = "imported"
        if not rel:
            raise HTTPException(status_code=404, detail="No video saved for this item yet.")
        try:
            path = security.safe_resolve_under(config.videos_dir(), rel)
        except security.ValidationError:
            raise HTTPException(status_code=404, detail="Video not found.")
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Video not found.")
        filename = f"{projects.slugify(row['title'])}_{suffix}.mp4" if download else None
        return FileResponse(path, media_type="video/mp4", filename=filename)

    @app.post("/api/studio/generations/{gen_id}/render", status_code=201)
    def render_generation(gen_id: int, payload: StudioRenderIn, ctx: auth.AuthContext = Depends(writer)):
        project = studio.render_generation_to_project(ctx.user["id"], gen_id, alert_method=payload.alert_method)
        return _serialize_project(project, full=True)

    @app.post("/api/studio/generations/{gen_id}/import-video")
    async def import_generation_video(gen_id: int, request: Request, ctx: auth.AuthContext = Depends(writer)):
        cl = request.headers.get("content-length")
        if cl:
            try:
                if int(cl) > studio.MAX_IMPORT_BYTES:
                    raise HTTPException(status_code=413, detail="Video file exceeds the 250 MB limit.")
            except ValueError:
                pass
        raw = await request.body()
        raw_name = unquote(request.headers.get("x-filename") or "gemini_video.mp4")
        return studio.save_imported_video_bytes(ctx.user["id"], gen_id, raw_name, raw)

    @app.post("/api/studio/generations/{gen_id}/import-from-folder")
    def import_generation_from_folder(gen_id: int, payload: FolderImportIn, ctx: auth.AuthContext = Depends(writer)):
        return studio.import_video_from_folder(ctx.user["id"], gen_id, payload.folder_path, payload.filename)

    @app.post("/api/studio/generations/{gen_id}/merge-audio")
    def merge_generation_audio(gen_id: int, ctx: auth.AuthContext = Depends(writer)):
        return studio.merge_voiceover_with_imported(ctx.user["id"], gen_id)

    @app.post("/api/output-folder/scan")
    def scan_output_folder(payload: FolderScanIn, ctx: auth.AuthContext = Depends(writer)):
        folder = studio.validate_local_watch_folder(payload.folder_path)
        return {"folder_path": str(folder), "files": studio.list_mp4_files(folder)}

    # ── Projects ────────────────────────────────────────────────────────────
    @app.post("/api/projects", status_code=201)
    def create_project(payload: ProjectIn, request: Request, ctx: auth.AuthContext = Depends(writer)):
        security.check_rate_limit(_client_ip(request), "project_create", 20, 60)
        user_id = ctx.user["id"]
        skill = skills.get_skill(payload.skill_id)
        title = re.sub(r"\s+", " ", payload.title).strip()
        if len(title) < 3:
            raise HTTPException(status_code=400, detail="Give your topic a title of at least 3 characters.")
        language = payload.language if payload.language in {"English", "Hinglish"} else None
        if not language:
            raise HTTPException(status_code=400, detail="Choose English or Hinglish.")
        if payload.alert_method not in {"in_app", "email", "telegram"}:
            raise HTTPException(status_code=400, detail="Choose a valid alert method.")
        if payload.alert_method == "email" and not notifications.smtp_configured(user_id):
            raise HTTPException(status_code=400, detail="Configure Email SMTP alerts in Connections first.")
        if payload.alert_method == "telegram" and not notifications.telegram_configured(user_id):
            raise HTTPException(status_code=400, detail="Configure Telegram alerts in Connections first.")
        if not (store.get_payload(user_id, "gemini") or {}).get("api_key"):
            raise HTTPException(status_code=400, detail="Connect your Gemini API key first.")

        reference_url = (payload.reference_url or "").strip() or None
        if reference_url:
            reference_url = security.validate_public_https_url(reference_url)

        now = db.utcnow_iso()
        with db.db() as conn:
            cur = conn.execute(
                "INSERT INTO projects (user_id, skill_id, title, reference_url, language, alert_method, status, version, "
                "feedback_log, target_duration, voice_name, voice_accent, voice_tone, voice_engine, speed_shift, include_music, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,'queued',0,'[]',?,?,?,?,?,?,?,?,?)",
                (
                    user_id,
                    skill["id"],
                    title,
                    reference_url,
                    language,
                    payload.alert_method,
                    payload.target_duration,
                    (payload.voice_name or "Kore")[:80],
                    (payload.voice_accent or ("hinglish" if language == "Hinglish" else "en-US"))[:40],
                    (payload.voice_tone or "Conversational")[:40],
                    (payload.voice_engine or "auto")[:40],
                    audio.clamp_speed(payload.speed_shift, 1.0),
                    1 if payload.include_music else 0,
                    now,
                    now,
                ),
            )
            project_id = int(cur.lastrowid)
        projects.start_draft_generation(project_id)
        row = db.query_one("SELECT * FROM projects WHERE id=?", (project_id,))
        return _serialize_project(row, full=True)

    @app.get("/api/projects")
    def list_projects(ctx: auth.AuthContext = Depends(auth.require_user)):
        rows = db.query_all(
            "SELECT * FROM projects WHERE user_id=? ORDER BY updated_at DESC, id DESC", (ctx.user["id"],)
        )
        return {"projects": [_serialize_project(row) for row in rows]}

    def _owned_project(project_id: int, user_id: int) -> dict:
        row = db.query_one("SELECT * FROM projects WHERE id=? AND user_id=?", (project_id, user_id))
        if not row:
            raise HTTPException(status_code=404, detail="Project not found.")
        return row

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: int, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = _owned_project(project_id, ctx.user["id"])
        return _serialize_project(row, full=True)

    @app.post("/api/projects/{project_id}/revise")
    def revise_project(project_id: int, payload: FeedbackIn, ctx: auth.AuthContext = Depends(writer)):
        row = _owned_project(project_id, ctx.user["id"])
        if not (store.get_payload(ctx.user["id"], "gemini") or {}).get("api_key"):
            raise HTTPException(status_code=400, detail="Connect your Gemini API key first.")
        feedback = payload.feedback.strip()
        if len(feedback) < 3:
            raise HTTPException(status_code=400, detail="Write a short note about what to change.")
        claimed = db.execute(
            "UPDATE projects SET status='revising', error=NULL, updated_at=? WHERE id=? AND user_id=? AND status IN ('draft_ready','packaged')",
            (db.utcnow_iso(), project_id, ctx.user["id"]),
        )
        if claimed != 1:
            raise HTTPException(status_code=409, detail="This project cannot be revised right now.")
        projects.start_revision(project_id, feedback)
        return _serialize_project(db.query_one("SELECT * FROM projects WHERE id=?", (project_id,)), full=True)

    @app.post("/api/projects/{project_id}/approve")
    def approve_project(project_id: int, ctx: auth.AuthContext = Depends(writer)):
        _owned_project(project_id, ctx.user["id"])
        if not (store.get_payload(ctx.user["id"], "gemini") or {}).get("api_key"):
            raise HTTPException(status_code=400, detail="Connect your Gemini API key first.")
        claimed = db.execute(
            "UPDATE projects SET status='packaging', error=NULL, updated_at=? WHERE id=? AND user_id=? AND status='draft_ready'",
            (db.utcnow_iso(), project_id, ctx.user["id"]),
        )
        if claimed != 1:
            raise HTTPException(status_code=409, detail="Only a ready draft can be approved & packaged.")
        projects.start_packaging(project_id)
        return _serialize_project(db.query_one("SELECT * FROM projects WHERE id=?", (project_id,)), full=True)

    @app.post("/api/projects/{project_id}/retry")
    def retry_project(project_id: int, ctx: auth.AuthContext = Depends(writer)):
        _owned_project(project_id, ctx.user["id"])
        claimed = db.execute(
            "UPDATE projects SET status='queued', error=NULL, updated_at=? WHERE id=? AND user_id=? AND status='failed'",
            (db.utcnow_iso(), project_id, ctx.user["id"]),
        )
        if claimed != 1:
            raise HTTPException(status_code=409, detail="Only a failed project can be retried.")
        projects.start_draft_generation(project_id)
        return _serialize_project(db.query_one("SELECT * FROM projects WHERE id=?", (project_id,)), full=True)

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: int, ctx: auth.AuthContext = Depends(writer)):
        row = _owned_project(project_id, ctx.user["id"])
        projects.delete_project(row)
        return {"ok": True}

    @app.post("/api/projects/{project_id}/attach-audio")
    def attach_project_audio(project_id: int, payload: AttachAudioIn, ctx: auth.AuthContext = Depends(writer)):
        row = _owned_project(project_id, ctx.user["id"])
        try:
            projects.attach_audio_to_version(project_id, payload.version)
        except projects.PipelineError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return _serialize_project(db.query_one("SELECT * FROM projects WHERE id=?", (row["id"],)), full=True)

    @app.get("/api/projects/{project_id}/media/video")
    def project_video(project_id: int, version: int | None = None, download: int = 0, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = _owned_project(project_id, ctx.user["id"])
        path, resolved_version = _video_path_for(row, version)
        if not path:
            raise HTTPException(status_code=404, detail="Video not rendered yet.")
        filename = f"{projects.slugify(row['title'])}_v{resolved_version}.mp4" if download else None
        return FileResponse(path, media_type="video/mp4", filename=filename)

    @app.get("/api/projects/{project_id}/media/thumbnail")
    def project_thumbnail(project_id: int, download: int = 0, ctx: auth.AuthContext = Depends(auth.require_user)):
        row = _owned_project(project_id, ctx.user["id"])
        path = _thumbnail_path_for(row)
        if not path:
            raise HTTPException(status_code=404, detail="Thumbnail is available after final approval.")
        filename = f"{projects.slugify(row['title'])}_thumbnail.png" if download else None
        return FileResponse(path, media_type="image/png", filename=filename)

    # ── Tracker ─────────────────────────────────────────────────────────────
    @app.get("/api/tracker/summary")
    def tracker_summary(ctx: auth.AuthContext = Depends(auth.require_user)):
        packaged = db.query_all(
            "SELECT id, title, skill_id, version, updated_at FROM projects WHERE user_id=? AND status='packaged' ORDER BY updated_at DESC LIMIT 20",
            (ctx.user["id"],),
        )
        skill_lookup = _skill_map()
        return {
            "exists": tracker.tracker_path().is_file(),
            "download_url": "/api/tracker.xlsx",
            "packaged": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "skill_name": skill_lookup.get(row["skill_id"], {}).get("name", row["skill_id"]),
                    "version": row["version"],
                    "updated_at": row["updated_at"],
                }
                for row in packaged
            ],
        }

    @app.get("/api/tracker.xlsx")
    def download_tracker(ctx: auth.AuthContext = Depends(auth.require_user)):
        path = tracker.tracker_path()
        if not path.is_file():
            raise HTTPException(status_code=404, detail="No content tracker exists yet — approve & package a project first.")
        return FileResponse(
            path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="content_tracker.xlsx",
        )

    # ── Connections ─────────────────────────────────────────────────────────
    @app.get("/api/connections")
    def get_connections(ctx: auth.AuthContext = Depends(auth.require_user)):
        return {
            "connections": connections.list_connections(ctx.user["id"]),
            "google_configured": config.google_login_configured(),
            "meta_configured": config.meta_configured(),
            "public_media_base_url_configured": bool(config.public_media_base_url()),
        }

    @app.get("/api/connect/youtube/start")
    def youtube_connect_start(request: Request, ctx: auth.AuthContext = Depends(auth.require_user)):
        security.check_rate_limit(_client_ip(request), "connect_start", 20, 60)
        if not config.google_login_configured():
            raise HTTPException(status_code=400, detail="Google OAuth is not configured in .env yet.")
        return RedirectResponse(connections.start_youtube_connect(ctx.user["id"]), status_code=302)

    @app.get("/api/connect/youtube/callback")
    def youtube_connect_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
        security.check_rate_limit(_client_ip(request), "oauth_callback", 60, 60)
        if error:
            return _home_redirect({"view": "connections", "connect_error": "YouTube connection was cancelled."})
        if not code or not state:
            return _home_redirect({"view": "connections", "connect_error": "YouTube connection response was incomplete."})
        try:
            state_info = auth.consume_oauth_state(state, "youtube")
            if not state_info.get("user_id"):
                raise auth.OAuthStateError("OAuth state is missing its user.")
            connections.complete_youtube_connect(
                int(state_info["user_id"]), code, state_info["code_verifier"], state_info["redirect_uri"]
            )
            return _home_redirect({"view": "connections", "connected": "youtube"})
        except (auth.OAuthStateError, auth.GoogleAuthError, connections.ConnectorError) as exc:
            return _home_redirect({"view": "connections", "connect_error": str(exc)})
        except Exception:
            log.exception("YouTube connect callback failed")
            return _home_redirect({"view": "connections", "connect_error": "YouTube connection failed unexpectedly."})

    @app.get("/api/connect/meta/start")
    def meta_connect_start(request: Request, ctx: auth.AuthContext = Depends(auth.require_user)):
        security.check_rate_limit(_client_ip(request), "connect_start", 20, 60)
        if not config.meta_configured():
            raise HTTPException(status_code=400, detail="Meta app credentials (META_APP_ID / META_APP_SECRET) are not configured in .env yet.")
        return RedirectResponse(connections.start_meta_connect(ctx.user["id"]), status_code=302)

    @app.get("/api/connect/meta/callback")
    def meta_connect_callback(
        request: Request,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
        error_description: str | None = None,
    ):
        security.check_rate_limit(_client_ip(request), "oauth_callback", 60, 60)
        if error:
            return _home_redirect({"view": "connections", "connect_error": "Instagram connection was cancelled."})
        if not code or not state:
            return _home_redirect({"view": "connections", "connect_error": "Instagram connection response was incomplete."})
        try:
            state_info = auth.consume_oauth_state(state, "meta")
            if not state_info.get("user_id"):
                raise auth.OAuthStateError("OAuth state is missing its user.")
            result = connections.complete_meta_connect(
                int(state_info["user_id"]), code, state_info["code_verifier"], state_info["redirect_uri"]
            )
            if result.get("status") == "connected":
                return _home_redirect({"view": "connections", "connected": "meta"})
            return _home_redirect({"view": "connections", "needs_business": "meta"})
        except (auth.OAuthStateError, connections.ConnectorError) as exc:
            return _home_redirect({"view": "connections", "connect_error": str(exc)})
        except Exception:
            log.exception("Meta connect callback failed")
            return _home_redirect({"view": "connections", "connect_error": "Instagram connection failed unexpectedly."})

    @app.delete("/api/connections/{connection_id}")
    def remove_connection(connection_id: int, ctx: auth.AuthContext = Depends(writer)):
        if not connections.delete_connection(ctx.user["id"], connection_id):
            raise HTTPException(status_code=404, detail="Connection not found.")
        return {"ok": True}

    # ── Alert settings ──────────────────────────────────────────────────────
    @app.get("/api/settings/alerts")
    def get_alert_settings(ctx: auth.AuthContext = Depends(auth.require_user)):
        return _alerts_payload(ctx.user["id"])

    @app.put("/api/settings/alerts/smtp")
    def save_smtp(payload: SmtpIn, ctx: auth.AuthContext = Depends(writer)):
        user_id = ctx.user["id"]
        host = payload.host.strip()
        if not host or any(ch.isspace() for ch in host):
            raise HTTPException(status_code=400, detail="Enter a valid SMTP host.")
        if payload.security not in {"ssl", "starttls", "none"}:
            raise HTTPException(status_code=400, detail="SMTP security must be ssl, starttls or none.")
        to_addr = payload.to_addr.strip()
        from_addr = payload.from_addr.strip() or payload.username.strip() or to_addr
        if not _EMAIL_RE.match(to_addr) or not _EMAIL_RE.match(from_addr):
            raise HTTPException(status_code=400, detail="Enter valid 'from' and 'to' email addresses.")
        existing = store.get_payload(user_id, "smtp") or {}
        password = payload.password if payload.password else str(existing.get("password") or "")
        store.save_secret(
            user_id,
            "smtp",
            {"password": password},
            {
                "host": host[:200],
                "port": int(payload.port),
                "username": payload.username.strip()[:200],
                "from_addr": from_addr[:320],
                "to_addr": to_addr[:320],
                "security": payload.security,
            },
        )
        return _alerts_payload(user_id)

    @app.put("/api/settings/alerts/telegram")
    def save_telegram(payload: TelegramIn, ctx: auth.AuthContext = Depends(writer)):
        user_id = ctx.user["id"]
        chat_id = payload.chat_id.strip()
        if not re.match(r"^(-?\d{3,20}|@[A-Za-z0-9_]{4,32})$", chat_id):
            raise HTTPException(status_code=400, detail="Chat ID should look like 123456789 or @channelname.")
        existing = store.get_payload(user_id, "telegram") or {}
        token = payload.bot_token.strip() or str(existing.get("bot_token") or "")
        if not token:
            raise HTTPException(status_code=400, detail="Enter your Telegram bot token.")
        if any(ch.isspace() for ch in token):
            raise HTTPException(status_code=400, detail="The Telegram bot token contains invalid whitespace.")
        store.save_secret(user_id, "telegram", {"bot_token": token[:300]}, {"chat_id": chat_id[:64]})
        return _alerts_payload(user_id)

    @app.post("/api/settings/alerts/test")
    def test_alert(payload: TestAlertIn, ctx: auth.AuthContext = Depends(writer)):
        user_id = ctx.user["id"]
        subject = "RePlace test alert"
        body = "This is a test notification from your local RePlace studio. Alerts are working."
        try:
            if payload.channel == "email":
                if not notifications.smtp_configured(user_id):
                    raise HTTPException(status_code=400, detail="Save your SMTP settings first.")
                notifications.send_email(user_id, subject, body)
            elif payload.channel == "telegram":
                if not notifications.telegram_configured(user_id):
                    raise HTTPException(status_code=400, detail="Save your Telegram settings first.")
                notifications.send_telegram(user_id, subject, body)
            else:
                raise HTTPException(status_code=400, detail="Unknown alert channel.")
        except notifications.AlertError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"ok": True, "message": "Test alert sent."}

    # ── Schedules & queue ───────────────────────────────────────────────────
    @app.get("/api/schedules")
    def list_schedules(ctx: auth.AuthContext = Depends(auth.require_user)):
        rows = db.query_all(
            "SELECT s.id, s.skill_id, s.platform, s.connection_id, s.times_json, s.enabled, s.created_at, "
            "c.display_name AS connection_name, c.provider AS connection_provider "
            "FROM schedules s JOIN connections c ON c.id = s.connection_id "
            "WHERE s.user_id=? ORDER BY s.id DESC",
            (ctx.user["id"],),
        )
        skill_lookup = _skill_map()
        output = []
        for row in rows:
            try:
                times = json.loads(row["times_json"] or "[]")
            except ValueError:
                times = []
            output.append(
                {
                    "id": row["id"],
                    "skill_id": row["skill_id"],
                    "skill_name": skill_lookup.get(row["skill_id"], {}).get("name", row["skill_id"]),
                    "platform": row["platform"],
                    "connection_id": row["connection_id"],
                    "connection_name": row["connection_name"],
                    "connection_provider": row["connection_provider"],
                    "times": times,
                    "enabled": bool(row["enabled"]),
                    "created_at": row["created_at"],
                }
            )
        return {"schedules": output}

    @app.post("/api/schedules", status_code=201)
    def create_schedule(payload: ScheduleIn, ctx: auth.AuthContext = Depends(writer)):
        user_id = ctx.user["id"]
        skill = skills.get_skill(payload.skill_id)
        platform = payload.platform
        if platform not in {"youtube", "instagram"}:
            raise HTTPException(status_code=400, detail="Platform must be YouTube or Instagram.")
        times: list[str] = []
        for value in payload.times:
            clean = str(value).strip()
            if not _TIME_RE.match(clean):
                raise HTTPException(status_code=400, detail="Times must use 24-hour HH:MM format, e.g. 11:00.")
            if clean not in times:
                times.append(clean)
        times.sort()
        if not times:
            raise HTTPException(status_code=400, detail="Add at least one publish time.")

        connection = connections.get_connection_row(user_id, payload.connection_id)
        if not connection:
            raise HTTPException(status_code=404, detail="Connection not found.")
        if platform == "youtube":
            if connection["provider"] != "youtube" or connection["status"] != "connected":
                raise HTTPException(status_code=400, detail="Connect a YouTube channel first.")
        else:
            if connection["provider"] != "meta" or connection["status"] != "connected":
                raise HTTPException(
                    status_code=400,
                    detail="Connect an eligible Instagram Business/Creator account first (or use Copy-Paste & Save).",
                )
        duplicate = db.query_one(
            "SELECT id FROM schedules WHERE user_id=? AND skill_id=? AND platform=? AND connection_id=?",
            (user_id, skill["id"], platform, connection["id"]),
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="This skill is already mapped to that account.")
        schedule_id = db.execute(
            "INSERT INTO schedules (user_id, skill_id, platform, connection_id, times_json, enabled, created_at) VALUES (?,?,?,?,?,1,?)",
            (user_id, skill["id"], platform, connection["id"], json.dumps(times), db.utcnow_iso()),
        )
        return {"id": schedule_id, "skill_id": skill["id"], "platform": platform, "connection_id": connection["id"], "times": times}

    @app.delete("/api/schedules/{schedule_id}")
    def remove_schedule(schedule_id: int, ctx: auth.AuthContext = Depends(writer)):
        removed = db.execute("DELETE FROM schedules WHERE id=? AND user_id=?", (schedule_id, ctx.user["id"]))
        if removed != 1:
            raise HTTPException(status_code=404, detail="Mapping not found.")
        return {"ok": True}

    @app.get("/api/queue")
    def list_queue(ctx: auth.AuthContext = Depends(auth.require_user)):
        rows = db.query_all(
            "SELECT q.id, q.project_id, q.platform, q.scheduled_at, q.status, q.attempts, q.remote_id, q.last_error, "
            "q.created_at, q.updated_at, p.title AS project_title, c.display_name AS connection_name "
            "FROM publish_queue q JOIN projects p ON p.id = q.project_id "
            "LEFT JOIN connections c ON c.id = q.connection_id "
            "WHERE q.user_id=? ORDER BY q.id DESC LIMIT 100",
            (ctx.user["id"],),
        )
        return {"queue": rows}

    @app.post("/api/queue/{job_id}/retry")
    def retry_job(job_id: int, ctx: auth.AuthContext = Depends(writer)):
        now = db.utcnow_iso()
        updated = db.execute(
            "UPDATE publish_queue SET status='queued', scheduled_at=?, attempts=0, last_error=NULL, updated_at=? "
            "WHERE id=? AND user_id=? AND status='failed'",
            (now, now, job_id, ctx.user["id"]),
        )
        if updated != 1:
            raise HTTPException(status_code=409, detail="Only failed uploads can be retried.")
        return {"ok": True}

    # ── Notifications ───────────────────────────────────────────────────────
    @app.get("/api/notifications")
    def get_notifications(ctx: auth.AuthContext = Depends(auth.require_user)):
        items = notifications.list_notifications(ctx.user["id"])
        return {"notifications": items, "unread": sum(1 for item in items if not item["read"])}

    @app.post("/api/notifications/read")
    def read_notifications(ctx: auth.AuthContext = Depends(writer)):
        notifications.mark_all_read(ctx.user["id"])
        return {"ok": True}

    # ── Static studio UI ────────────────────────────────────────────────────
    web_root = config.web_dir()
    app.mount("/assets", StaticFiles(directory=str(web_root / "assets")), name="assets")
    app.mount("/css", StaticFiles(directory=str(web_root / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(web_root / "js")), name="js")

    @app.get("/")
    def index():
        return FileResponse(str(web_root / "index.html"), media_type="text/html", headers={"Cache-Control": "no-cache"})

    @app.get("/favicon.ico")
    def favicon():
        icon = web_root / "assets" / "img" / "favicon.svg"
        if not icon.is_file():
            raise HTTPException(status_code=404, detail="Not found.")
        return FileResponse(str(icon), media_type="image/svg+xml")

    return app
