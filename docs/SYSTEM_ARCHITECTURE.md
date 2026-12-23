# RePlace — System Architecture

| Field | Value |
| --- | --- |
| Version | 1.0 |
| Runtime | Single Python process (`uvicorn main:app`) bound to `127.0.0.1` |
| Storage | SQLite (`data/replace.db`, WAL) + local filesystem (`data/`, `videos/`) |
| Frontend | Static vanilla JS SPA (`apps/web`), no build step |
| External APIs | Google OAuth / OpenID, Google Gemini API, YouTube Data API v3, Meta Graph API v21.0, Telegram Bot API, any SMTP server |

---

## 1. High-level context

```
                            ┌──────────────────────────────────────────────┐
                            │        Operator's browser (same PC)          │
                            │  Landing #  Studio #  Projects #  Detail     │
                            │  Connections #  Schedule #  Tracker         │
                            │  apps/web: index.html + css + 4 JS files     │
                            └───────────────┬──────────────────────────────┘
                                            │ HTTP 127.0.0.1:8000 (same-origin only)
                                            │ cookie: replace_session (HttpOnly, Lax)
                                            │ header: X-CSRF-Token on every mutation
┌───────────────────────────────────────────▼───────────────────────────────────────────┐
│                         RePlace server  (FastAPI + uvicorn)                            │
│                                                                                         │
│  Middleware: IP rate limit (per bucket) → Security headers (CSP, nosniff, DENY, …)     │
│  Routers (api.py): auth · gemini · skills · projects · media · tracker · connections   │
│                    · alerts · schedules · queue · notifications · static mounts        │
│                                                                                         │
│  Domain modules:                                                                        │
│   auth.py ── sessions, PKCE, OAuth state          security.py ── SSRF, path, xlsx,     │
│   connections.py ── YouTube + Meta connectors                    origin, rate limiter  │
│   projects.py ── pipeline orchestration (threads) crypto.py ── AES-256-GCM + master key │
│   gemini.py ── structured JSON calls              store.py ── encrypted secrets        │
│   renderer.py ── Pillow scenes → FFmpeg MP4       tracker.py ── content_tracker.xlsx   │
│   skills.py ── dynamic skill loader               notifications.py ── app/SMTP/Telegram │
│   publisher.py ── YouTube/Instagram uploads       scheduler.py ── local queue poller   │
│   db.py ── SQLite schema, connections, queries    config.py ── env + paths             │
└───────┬───────────────────────────┬────────────────────────────┬────────────────────────┘
        │                           │                            │
   data/replace.db            videos/ (git-ignored)        External HTTPS APIs
   data/.master.key           <skill>/<slug-id>/draft_vN.mp4  accounts.google.com / oauth2.googleapis.com
   (git-ignored)              thumbnail.png                    generativelanguage.googleapis.com
                              content_tracker.xlsx             googleapis.com/youtube/v3
                                                               graph.facebook.com/v21.0
                                                               api.telegram.org · SMTP host
```

Trust boundaries:

- **Browser ↔ local server**: same origin only, strict CSP, no inline code, cookie session + CSRF.
- **Local server ↔ third parties**: only outbound HTTPS calls made by server modules; user-supplied
  URLs pass the SSRF guard before any fetch.
- **Disk**: secrets are AES-256-GCM encrypted; only the git-ignored master key decrypts them.

---

## 2. Process, startup and lifecycle

1. `scripts/start.sh` / `start.bat` create `.venv`, install `requirements.txt` when imports are
   missing, copy `.env.example → .env` if absent, then launch
   `python -m uvicorn main:app --app-dir apps/server --host 127.0.0.1 --port $PORT`.
   A background helper polls `GET /api/health` and opens the browser when ready.
2. `apps/server/main.py` inserts its directory to `sys.path`, calls `create_app()` and exposes
   `app`. `__main__` can also run uvicorn directly.
3. FastAPI `lifespan` runs:
   - `db.init_db()` — executes `CREATE TABLE IF NOT EXISTS …` + indexes (WAL, foreign keys on).
   - `crypto.ensure_master_key()` — generates/loads `data/.master.key` (32 random bytes).
   - Creates `scheduler.Scheduler(interval=10.0)`, stores on `app.state.scheduler`, and starts
     its daemon thread unless `REPLACE_DISABLE_SCHEDULER=1`.
4. On shutdown the scheduler stop event is set; the daemon thread exits at the next tick.
5. Pipeline work (draft, revision, packaging) runs in per-request daemon threads so HTTP
   requests return immediately; clients poll project state.

### Configuration loading

`config.py` calls `python-dotenv` (`load_dotenv(ROOT_DIR/".env", override=False)`) at import.
All other values are read from `os.environ` on each call, so tests and scripts can override
paths and credentials before importing `server.*`.

---

## 3. Backend module catalogue

| Module | Responsibility | Key exports / behaviour |
| --- | --- | --- |
| `config.py` | Paths, env accessors, redirect URIs, constants | `data_dir()`, `videos_dir()`, `web_dir()`, `skills_dir()`, `redirect_uri(kind)`, `all_redirect_uris()`, `SESSION_TTL_HOURS=72`, `OAUTH_STATE_TTL_MINUTES=10`, `META_GRAPH_VERSION="v21.0"` |
| `db.py` | SQLite schema and safe access | `SCHEMA` (10 tables + indexes), `init_db()`, `db()` context manager (WAL, `Row`, FK), `query_one/query_all/execute`, `utcnow()/utcnow_iso()` |
| `crypto.py` | AES-256-GCM at rest | `ensure_master_key()`, `encrypt_text/decrypt_text`, `encrypt_json/decrypt_json` (`v1.` base64url nonce+ct+tag), `CryptoError`, `key_file_permissions_ok()` |
| `security.py` | Validation and guards | `create_pkce_pair()`, `sha256_hex()`, `constant_time_equals()`, `validate_public_https_url()` (HTTPS, port 443, no userinfo, DNS resolve + all public IPs, IP literal check), `fetch_reference()` (manual redirects, size/time caps, HTML text extraction), `safe_resolve_under()`, `sanitize_excel_value()`, `RateLimiter`/`limiter`/`check_rate_limit()`, `origin_is_allowed()`, `ValidationError`, `RateLimitError` |
| `skills.py` | Dynamic skill loader | `load_skills()` (validates id/folders/ranges; ordered with bundled ids first), `get_skill()`, `public_skill()` (hides `gemini_system_prompt`) |
| `gemini.py` | Gemini API client | `verify_api_key()`, `generate_script()`, `revise_script()`, `generate_seo()`, `SCRIPT_SCHEMA`, `SEO_SCHEMA`, `GeminiError`; uses `x-goog-api-key` header and JSON response MIME/schema |
| `renderer.py` | Graphics + encoding | Per-skill scene renderers, thumbnail renderers (4:5 1080×1350), `render_scene_frame()`, `render_thumbnail()`, `render_skill_preview()`, `render_video()` (Pillow stills → FFmpeg zoompan/Ken-Burns clips → concat), `find_ffmpeg()` (PATH else `imageio_ffmpeg`), `RenderError`, custom font loading from `apps/server/assets/fonts` |
| `store.py` | Per-user secret store | `save_secret(user_id, kind, payload, meta)` upserts encrypted payload + non-secret meta; `get_secret/get_payload/get_meta`, `delete_secret` |
| `tracker.py` | Excel content tracker | `log_content_row(...)` creates/updates `videos/content_tracker.xlsx` ("Content Tracker" sheet, 12 styled columns, frozen header) and sanitises every cell |
| `notifications.py` | Alerts | `add_notification/list_notifications/mark_all_read`, `smtp_configured/send_email`, `telegram_configured/send_telegram`, `dispatch_alert()` (always in-app; optional delivery failure becomes warning notification) |
| `auth.py` | Login sessions & OAuth helpers | `LOGIN_SCOPES`, `create_oauth_state/consume_oauth_state` (hashed, single-use, provider-bound, 10-min TTL), `create_session`, `set_session_cookie/clear_session_cookie`, `resolve_session/require_user/require_writer`, `build_google_auth_url`, `google_exchange_code/google_userinfo`, `upsert_google_user`, `delete_session` |
| `connections.py` | Social connectors | `YOUTUBE_SCOPES`, `META_SCOPES`, `start_youtube_connect/complete_youtube_connect` (refresh token + live channel lookup), `start_meta_connect/complete_meta_connect` (long-lived token, Page → IG Business/Creator verification, `needs_business` outcomes), encrypted `upsert_connection`, `list_connections` (safe fields only), `delete_connection` |
| `projects.py` | Project pipeline | `start_draft_generation/_run_draft`, `start_revision/_run_revision`, `start_packaging/_run_packaging`, `_enqueue_scheduled_jobs`, `delete_project`, `slugify`; status transitions and notification dispatch |
| `publisher.py` | Publishing adapters | `publish_project()` dispatches YouTube resumable upload (`youtube/v3/videos`) or Instagram Graph `media → poll → media_publish`; `PublishError(retryable)`; validates ownership/status/paths and public media base |
| `scheduler.py` | Local scheduler | `parse_times`, `next_occurrence` (local → UTC), `recover_stuck_jobs` (`uploading → queued`), `process_due_jobs` (claim due `queued` jobs atomically, `_run_job` updates attempts/backoff/notifications), `Scheduler` daemon thread (10 s interval) |
| `api.py` | HTTP surface | `create_app()`: middleware (rate-limit + security headers + no-store), exception handlers, Pydantic input models, 40+ routes, static mounts `/assets /css /js`, `/` index, `/favicon.ico` |
| `main.py` | Entry point | `app = create_app()`, logging config |

---

## 4. Data model (SQLite)

All access is parameterised (`?` placeholders); table/column names in dynamic SQL come only
from fixed allow-lists (e.g. `_ALLOWED_COLUMNS` in `projects.py`).

```
users (id PK, google_sub UNIQUE, email, name, picture, created_at)
  │ 1─N
  ├── sessions (token_hash PK, user_id FK→users CASCADE, csrf_token, created_at, expires_at)
  ├── secrets (id PK, user_id FK→users, kind, payload_enc, meta_json, updated_at, UNIQUE(user_id, kind))
  │      kinds: "gemini" {api_key} | "smtp" {password} | "telegram" {bot_token}
  ├── connections (id PK, user_id FK, provider, external_id, display_name, account_type, status,
  │      token_enc, meta_json, created_at, updated_at, UNIQUE(user_id, provider))
  │      providers: "youtube" | "meta"; status: connected | needs_business
  ├── projects (id PK, user_id FK, skill_id, title, reference_url, language, alert_method,
  │      status, version, script_json, feedback_log, seo_json, package_path, error,
  │      created_at, updated_at)
  │      │ 1─N
  │      ├── versions (id PK, project_id FK CASCADE, version, script_json, feedback,
  │      │      video_path, created_at, UNIQUE(project_id, version))
  │      ├── publish_queue (id PK, user_id, project_id FK, platform, connection_id FK,
  │      │      scheduled_at, status, attempts, remote_id, last_error, created_at, updated_at)
  │      └── notifications (id PK, user_id, project_id NULL, kind, message, read, created_at)
  └── schedules (id PK, user_id FK, skill_id, platform, connection_id FK CASCADE,
         times_json, enabled, created_at)
  (no FK enforcement on user_id in queue/notifications beyond app checks; project/connection FKs cascade)

oauth_states (state_hash PK, user_id NULL, provider, code_verifier_enc, redirect_uri,
              created_at, expires_at)      — global table, user-less for login; single-use
```

Notes:

- `token_enc` and `secrets.payload_enc` are `"v1." + base64url(nonce[12] || ciphertext || tag[16])`
  allowing key rotation/versioning.
- `meta_json` holds only non-secret data (e.g., SMTP host/ports/addresses, Telegram chat ID,
  Gemini `verified_at`, YouTube `channel_url`, Meta `ig_user_id`, `page_id`, `token_expires_at`).
- Paths stored in DB (`video_path`, `package_path`) are relative to `videos/` and re-validated
  by `safe_resolve_under()` on every read/download/delete.
- Sessions, OAuth states, projects, versions, queue jobs and notifications are all per-user
  scoped; accessing another user's project returns 404.

---

## 5. Core flows

### 5.1 Google login (PKCE S256)

```
Browser            api.py                     auth.py / db                 Google
  │ GET /api/auth/google/start ─► rate limit ─► create PKCE verifier+challenge
  │                                            create_oauth_state(user=NULL, provider=google_login)
  │                                            store sha256(state) + enc(verifier) + 10 min TTL
  │ ◄─ 302 accounts.google.com (scope=openid email profile, code_challenge_method=S256)
  │ ── consent ──────────────────────────────────────────────────────────────────►
  │ GET /api/auth/google/callback?code&state ─► consume_oauth_state(state,"google_login")
  │                                             (delete row first = single use; check TTL)
  │                                            google_exchange_code(code, verifier, redirect_uri)
  │                                            google_userinfo(access_token) ─────────►
  │                                            upsert user (by google_sub)
  │                                            create_session -> token (cookie), csrf
  │ ◄─ 302 /  Set-Cookie: replace_session=token; HttpOnly; SameSite=Lax; Path=/
  │ GET /api/me ─────────────────────────────► resolve_session(sha256 cookie) → user + csrf
```

`ensure master key` happens at startup; `oauth_states` stores the verifier encrypted with it.

### 5.2 Draft pipeline

```
POST /api/projects (CSRF+Origin) ── validate skill/title/language/alerts/reference_url ──► INSERT project(status=queued)
        │                                                                                 └─► thread start_draft_generation
        └─► 201 serialized project (frontend navigates to #/projects/{id})
Thread:
  status=generating → get user's Gemini key (decrypt) → skill = get_skill
  optional reference: security.fetch_reference(url) → context text
  gemini.generate_script(key, skill, project, ref_ctx) → JSON validated/coerced
  status=rendering → version = version+1 → pkg_dir = videos/<skill>/<slug>-<id>/
  renderer.render_video(skill, project, script, draft_vN.mp4)
  INSERT versions(row) + UPDATE project(status=draft_ready, version, script_json)
  notifications.dispatch_alert(user, project, subject, body)  [in-app + chosen channel]
  on any exception → _fail(project) → status=failed + friendly error
```

The browser polls `GET /api/projects/{id}` every 2.5 s while status is active and re-renders
when the serialized payload changes. Media endpoints stream files with range support from
Starlette's `FileResponse`.

### 5.3 Revision loop

`POST /api/projects/{id}/revise` validates feedback, claims `draft_ready|packaged → revising`
atomically, spawns a thread: Gemini receives previous storyboard + feedback → new script →
render `draft_vN.mp4` → insert version with feedback → update project (`draft_ready`, clears
package marker & SEO) → alert. Previous versions remain playable through `?version=N`.

### 5.4 Approve & package

```
POST /api/projects/{id}/approve  (atomic claim draft_ready → packaging)
Thread:
  Gemini.generate_seo(...) → {seo_title, caption, description, tags, thumbnail_headline}
  renderer.render_thumbnail(skill, project, seo) → 1080×1350 Pillow image → thumbnail.png
  tracker.log_content_row(...) → sanitise cells → append to videos/content_tracker.xlsx
  _enqueue_scheduled_jobs(project, skill_id) → for each enabled schedule of this skill:
        verify connection belongs to user & provider/status eligible
        Instagram without PUBLIC_MEDIA_BASE_URL → warning notification + skip
        scheduled_at = scheduler.next_occurrence(times) (local HH:MM → UTC)
        INSERT publish_queue(status=queued)
  UPDATE project(status=packaged, seo_json, package_path)
  dispatch_alert(...)
```

### 5.5 OAuth connectors

- **YouTube**: `GET /api/connect/youtube/start` (logged-in) → PKCE pair + state(provider=`youtube`, user_id)
  → Google consent with `youtube.upload youtube.readonly`, `access_type=offline`, `prompt=consent`.
  Callback consumes state, exchanges code with verifier, requires refresh token (reuses existing
  refresh token if Google omitted a new one), calls `youtube/v3/channels?mine=true` with the access
  token, stores `{refresh_token}` encrypted and non-secret channel meta (`channel_url`). Publishing
  refreshes an access token on demand using the stored refresh token + client credentials.
- **Meta**: `GET /api/connect/meta/start` → PKCE pair + state(provider=`meta`, user_id) → Facebook
  OAuth dialog `graph.facebook.com/v21.0/dialog/oauth` with comma-separated scopes. Callback consumes
  state, exchanges code (with `code_verifier`), upgrades to long-lived token, lists `/me/accounts`
  with `instagram_business_account`, fetches IG `username` and `account_type`. Only
  `BUSINESS|CREATOR|MEDIA_CREATOR` become `connected` with encrypted `{page_token, user_token}`;
  otherwise `needs_business` (no tokens stored) and UI guidance.
- Login and connector states are separate: OAuth state is bound to `provider`, and connector
  start routes require an existing login session.

### 5.6 Local scheduler & publisher

```
Scheduler.start() → recover_stuck_jobs() (uploading→queued) → loop every 10 s:
  process_due_jobs(now UTC):
    SELECT * FROM publish_queue WHERE status='queued' ORDER BY scheduled_at, id
    for each due job (scheduled_at <= now):
      UPDATE ... SET status='uploading' WHERE id=? AND status='queued'   (atomic claim)
      _run_job: load project + connection → publisher.publish_project(platform, connection, project, seo)
        YouTube: refresh token → resumable upload init (snippet/status, privacy from env)
                 → PUT video bytes → {remote_id, url}
        Instagram: POST /<ig_user_id>/media (REELS, video_url = PUBLIC_MEDIA_BASE_URL/<rel>, caption)
                 → poll status_code until FINISHED (up to ~3 min) → /media_publish
                 → GET permalink → {remote_id, url}
      success → status=published, remote_id, notification(success)
      PublishError retryable && attempts < 3 → status=queued, scheduled_at=now+10min, last_error
      permanent / attempts exhausted → status=failed, last_error, notification(warning)
Failed jobs can be re-queued from the UI (`POST /api/queue/{job_id}/retry`: status→queued, attempts=0, scheduled_at=now).
```

### 5.7 Alerts

`notifications.dispatch_alert(user_id, project, subject, message)`:

1. Always `INSERT notifications` (in-app, unread).
2. If project's `alert_method == "email"` → `smtplib` SSL/StartTLS/plain send via saved SMTP settings.
3. If `"telegram"` → `POST https://api.telegram.org/bot<token>/sendMessage` with chat id.
4. Any delivery failure records an in-app warning ("Alert not delivered: …") and never fails the project.

---

## 6. HTTP API surface

All `/api/*` responses get security headers; `/api/*` except skill previews and `.xlsx` downloads
get `Cache-Control: no-store`. All routes except health, config status, previews, static assets
and OAuth callbacks/starts require a valid session; mutating routes require `writer()`
(session + Origin + `X-CSRF-Token`).

| Method & path | Auth | Purpose |
| --- | --- | --- |
| `GET /api/health` | public | Liveness `{status:"ok", app:"RePlace"}` |
| `GET /api/config/status` | public | Login/Meta configured flags, base URL, redirect URIs |
| `GET /api/skill-previews/{filename}` | public | Bundled skill `preview.png` (or generated) by id |
| `GET /api/auth/google/start` | public | Begin Google login (PKCE S256) |
| `GET /api/auth/google/callback` | public | Finish login; sets session cookie; redirects with status params |
| `GET /api/me` | session | User, CSRF token, Gemini `configured`, alert config summary, base URL |
| `POST /api/auth/logout` | writer | Delete session, clear cookie |
| `POST /api/gemini/key` | writer | Verify and encrypt-save Gemini key |
| `DELETE /api/gemini/key` | writer | Remove user's Gemini key |
| `GET /api/skills` | session | Public skill metadata list |
| `POST /api/projects` | writer | Create project + start draft pipeline |
| `GET /api/projects` | session | List own projects (summary) |
| `GET /api/projects/{id}` | session (owner) | Full project (script, SEO, versions, media, queue, feedback) |
| `POST /api/projects/{id}/revise` | writer (owner) | Feedback → new draft version |
| `POST /api/projects/{id}/approve` | writer (owner) | Final approve & package |
| `POST /api/projects/{id}/retry` | writer (owner) | Retry a failed project as fresh draft |
| `DELETE /api/projects/{id}` | writer (owner) | Delete project + package folder |
| `GET /api/projects/{id}/media/video?version=&download=` | session (owner) | Stream draft MP4 (optional attachment) |
| `GET /api/projects/{id}/media/thumbnail?download=` | session (owner) | Stream packaged thumbnail PNG |
| `GET /api/tracker/summary` | session | Tracker existence, packaged list, columns |
| `GET /api/tracker.xlsx` | session | Download content tracker workbook |
| `GET /api/connections` | session | Own connections (safe fields), configured flags |
| `GET /api/connect/youtube/start` / `callback` | session / public | YouTube OAuth (PKCE S256) |
| `GET /api/connect/meta/start` / `callback` | session / public | Meta OAuth (PKCE S256) |
| `DELETE /api/connections/{id}` | writer (owner) | Disconnect account/tokens |
| `GET /api/settings/alerts` | session | SMTP/Telegram non-secret state |
| `PUT /api/settings/alerts/smtp` | writer | Save SMTP config (password encrypted; blank keeps existing) |
| `PUT /api/settings/alerts/telegram` | writer | Save bot token (encrypted) + chat ID |
| `POST /api/settings/alerts/test` | writer | Send test email or Telegram |
| `GET /api/schedules` | session | Own mappings with skill/connection names |
| `POST /api/schedules` | writer | Create mapping (skill, platform, connection, times) |
| `DELETE /api/schedules/{id}` | writer (owner) | Remove mapping |
| `GET /api/queue` | session | Own recent publish queue rows |
| `POST /api/queue/{id}/retry` | writer (owner) | Re-queue a failed job |
| `GET /api/notifications` | session | Recent in-app notifications + unread count |
| `POST /api/notifications/read` | writer | Mark all read |
| `GET /`, `/favicon.ico`, `/assets/*`, `/css/*`, `/js/*` | public | SPA shell and local static assets |

FastAPI's `/docs`, `/redoc` and `/openapi.json` are disabled (`None`).

---

## 7. Frontend architecture

- **No framework/build step.** `index.html` loads local CSS/fonts and four scripts with `defer`, in
  order: `js/api.js` (namespace `RP.api`), `js/ui.js` (`RP.ui` helpers/icons/formatting/copy),
  `js/auth.js` (`RP.auth` landing, session bootstrap, Gemini modal, chrome updater), `js/app.js`
  (`RP.app` router, views, polling, forms, delegated events; calls `RP.auth.init()`).
- **Strict CSP compatibility.** No inline scripts, styles, `style=` attributes, `on*=` handlers or
  `javascript:` URLs exist in HTML or generated templates. Event handling is delegated on stable
  containers (`#main`, modal). Dynamic authorisation redirects use `location.assign`.
- **Routing.** Hash routes: `#/studio`, `#/projects`, `#/projects/:id`, `#/connections`,
  `#/schedule`, `#/tracker`. Auth state comes from `GET /api/me`; landing is shown when signed out.
  Query parameters from OAuth callbacks (`view`, `connected`, `needs_business`, `connect_error`,
  `auth_error`) are applied and stripped with `history.replaceState`.
- **Rendering safety.** All user/API-derived strings pass `esc()` (HTML escape) before templating.
  Avatars are initials monograms (no remote images). Icon set is an inline server-authoritative JS map.
- **State & polling.** One in-memory `state` object; polls: notifications 30 s, project detail 2.5 s
  while active or waiting for changes (keyed on payload to avoid needless DOM swaps), queue 10 s on
  Schedule, projects list 3 s while any active. Polls stop on view change.
- **Copy & download.** Copy uses `navigator.clipboard` with a hidden-textarea `execCommand` fallback;
  copy text is read from an in-memory registry keyed by `data-copy` attributes, never from inline JS.
- **Gemini helper.** Modal states: step 1 (open AI Studio), step 2 (auto-detect on `focus` /
  `visibilitychange` after a short delay + manual paste), verifying, success. Key pattern
  `^(?:AIza[0-9A-Za-z_\-]{15,120}|AQ\.[0-9A-Za-z_\-]{16,200})$` (standard + newer AI Studio
  authorization keys); user can sign out or remove the key. Server-side verification sends a
  minimal `generateContent` probe, so keys whose project cannot run inference are rejected with
  the exact Google reason (billing, verification, disabled API, leaked key). When the preferred
  model returns 404 (retired, e.g. `gemini-2.5-flash` for newer projects) or a zero-quota 429,
  `gemini.resolve_model` lists the key's models, filters out non-text models (TTS, image,
  transcribe, Lyria, Omni, robotics, Gemma, agents, embeddings), probes current text replacements
  (led by `gemini-3.5-flash-lite`) and returns the first that answers 200. The working model id
  is saved in the encrypted secret payload next to the key and reused by script, revision and
  SEO calls; `_generate_json` also resolves-and-retries once if a stored model later starts
  returning 404/zero-quota. Modal is blocking while `gemini.configured` is false.
- **Interrupted runs.** Pipeline workers are in-process daemon threads. At startup the lifespan
  calls `projects.recover_interrupted_runs()`: any project still in `queued`, `generating`,
  `rendering`, `revising` or `packaging` is marked `failed` with an explanatory message, which
  unlocks Retry and Delete instead of leaving the project stuck forever.
- **Design system.** `theme.css` defines cream/crimson/gold/ink CSS variables, typography from local
  fonts, responsive sidebar → bottom-nav layout, cards, pills, tactile alerts, modal, landing hero and
  art cards using bundled skill previews. No purple-range hues are defined anywhere.

---

## 8. Rendering architecture

1. **Scene frames** — each skill has a scene renderer producing a 1080×1920 RGB Pillow image:
   deterministic layout, custom fonts, wrapped/fitted text blocks (max lines + auto font size),
   badges, progress segments, decorative elements. Scene fields come from Gemini JSON; user/script
   text is drawn as pixels, never executed.
2. **Video** — `render_video()` loops scenes, saves one still per scene, renders a per-scene Ken-Burns
   zoom clip with FFmpeg (`zoompan`, `fps=30`, `format=yuv420p`, fade in/out, `libx264 -preset veryfast -crf 23`,
   no audio), then concatenates clips into `draft_vN.mp4` (`-movflags +faststart`). Scene duration is
   clamped to 1.2–30 s; minimum 24 frames per scene. Output path is validated under `videos/`.
3. **Thumbnail** — `render_thumbnail()` draws a 1080×1350 (4:5) cover per skill with
   `thumbnail_headline` fitted inside Instagram's grid safe zone; bundled skills have distinct looks.
4. **Skill previews** — `render_skill_preview()` calls `render_thumbnail()` with the skill's
   `preview_headline` and serves `/api/skill-previews/<id>.png` from `skills/<id>/preview.png` (or
   generates on demand for new skills).
5. **Fonts** — bundled TTFs in `apps/server/assets/fonts` (DM Serif Display, Barlow, Anton, IBM Plex
   Mono, Special Elite, Poppins); the browser UI uses a subset copied to `apps/web/assets/fonts`.

---

## 9. Error handling & observability

- Domain exceptions map to user-safe messages: `ValidationError` → 400, `RateLimitError` → 429 with
  `Retry-After`, `CryptoError` → 400 generic ("reconnect the affected integration"), request
  validation → 422 with a cleaned field message; `HTTPException` carries friendly `detail`.
- Pipeline failures are caught in worker threads, logged, and stored on `projects.error`; unexpected
  exceptions show generic messages so no secrets/paths leak to the browser.
- Logging: Python `logging` to stdout (`INFO`), module loggers `replace.api`, `replace.projects`,
  `replace.scheduler`, etc. No access tokens/passwords/keys are logged.
- Health endpoint, queue status/attempts/last_error, project status/error and in-app notifications
  give the operator visibility without external monitoring.

## 10. Extensibility

- **New skill style**: add a folder with `config.json` + `preview.png` + `SKILL.md`; it appears
  immediately in Studio, validation and public API. To custom-render visuals, add a scene/thumbnail
  function in `renderer.py` and register it in the renderer maps (unknown ids fall back to Crimson).
- **New publisher**: add a platform branch in `publisher.publish_project`, extend schedule platform
  validation and `_enqueue_scheduled_jobs` mapping; queue/retry/notifications are platform-agnostic.
- **New alert channel**: add secret kind + send function in `notifications.py`, expose settings
  route and UI card; `dispatch_alert` remains the single fan-out point.
