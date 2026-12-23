# RePlace — Technical Requirements

| Field | Value |
| --- | --- |
| Version | 1.0 |
| Applies to | `apps/server`, `apps/web`, `skills/`, `scripts/` |
| Python | 3.10+ (developed/verified on Python 3.13) |
| Node.js | Not required at runtime (optional for `node --check` syntax checks) |
| FFmpeg | System `ffmpeg` on PATH or bundled `imageio-ffmpeg` binary |

---

## 1. Technology stack and dependencies

`requirements.txt`:

| Package | Min version | Used for |
| --- | --- | --- |
| `fastapi` | 0.115.0 | HTTP routing, dependencies, middleware, static files |
| `uvicorn` | 0.30.0 | ASGI server (single process, 127.0.0.1) |
| `httpx` | 0.27.0 | Outbound calls: Google OAuth/YouTube, Gemini, Meta Graph, Telegram |
| `cryptography` | 42.0.0 | AES-256-GCM authenticated encryption |
| `Pillow` | 10.0.0 | Scene frames, thumbnails, skill previews |
| `openpyxl` | 3.1.0 | Styled `content_tracker.xlsx` writer/reader |
| `python-dotenv` | 1.0.1 | `.env` loading |
| `imageio-ffmpeg` | 0.5.1 | Bundled FFmpeg fallback when not on PATH |

Standard library only otherwise (sqlite3, smtplib, secrets, hashlib, hmac, ipaddress, html.parser,
email.message, threading, subprocess, tempfile, urllib). No ORM, no JS bundler, no external fonts
or CDN requests at runtime.

Frontend constraints: vanilla ES2017+ JS with `window.RP` namespaces, no inline scripts/styles,
no `eval`/`new Function`, no third-party network requests, local fonts and SVG favicon.

---

## 2. Repository structure requirements

```
apps/server/main.py                       ASGI entry (`main:app`)
apps/server/server/{config,db,crypto,security,skills,gemini,renderer,store,tracker,
                    notifications,auth,connections,publisher,scheduler,projects,api}.py
apps/server/assets/fonts/*.ttf            Renderer fonts
apps/web/index.html                       Landing + app shell (CSP-compatible markup)
apps/web/css/theme.css                    Design system (Editorial Cream & Crimson)
apps/web/js/api.js                        Fetch wrapper + CSRF header + all endpoint methods
apps/web/js/ui.js                         Escaping, icons, formatters, copy, toasts
apps/web/js/auth.js                       Landing, sessions, Gemini modal, chrome
apps/web/js/app.js                        Router, views, polling, form handlers
apps/web/assets/{fonts,img/favicon.svg}
skills/<skill-id>/{config.json,SKILL.md,preview.png}
scripts/start.sh, scripts/start.bat       One-command local start
scripts/verify_security.py                Isolated 30-check security verifier
docs/{PRD,SYSTEM_ARCHITECTURE,TECHNICAL_REQUIREMENTS,SECURITY_AUDIT}.md
README.md, .env.example, .gitignore, requirements.txt
```

Runtime (git-ignored, created automatically): `data/` (`replace.db`, `.master.key`), `videos/`.

---

## 3. Environment configuration

Loaded from repo-root `.env` via `load_dotenv(..., override=False)`; pre-set process environment
variables win (used by tests). Missing `.env` is fine (all credentials empty, app explains setup).

| Variable | Default | Validation / notes |
| --- | --- | --- |
| `APP_BASE_URL` | `http://127.0.0.1:8000` | Trailing slash stripped. Origin is used for redirect URIs, OAuth return origin and CSRF origin allow-list |
| `GOOGLE_CLIENT_ID` | `""` | Google OAuth Web client; needed for login + YouTube |
| `GOOGLE_CLIENT_SECRET` | `""` | Server-side only |
| `META_APP_ID` | `""` | Meta app id; optional |
| `META_APP_SECRET` | `""` | Server-side only |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Preferred text model id. Live verification probes `…/models/<model>:generateContent`; on a model-level miss (404 retired model / zero-quota 429) the server walks current text models from `models.list`, returns the first working model id, and stores it with the encrypted key. Generation retries once with a resolved model if a stored model later stops working |
| `GEMINI_API_BASE` | `https://generativelanguage.googleapis.com/v1beta` | Optional proxy override; trailing slash stripped |
| `YOUTUBE_PRIVACY` | `private` | Lower-cased; one of `private`, `unlisted`, `public`; fallback `private` |
| `PUBLIC_MEDIA_BASE_URL` | `""` | Optional public HTTPS base serving `videos/` for Instagram auto-publishing; trailing slash stripped |
| `COOKIE_SECURE` | `0` | `1` adds `Secure` to the session cookie (only behind HTTPS) |
| `REPLACE_PORT` | `8000` | Used by start scripts; must match `APP_BASE_URL` port |
| `REPLACE_DATA_DIR` | `<repo>/data` | Tests/verifier point this at a temp directory |
| `REPLACE_VIDEOS_DIR` | `<repo>/videos` | Resolved absolute; all media paths are relative to it |
| `REPLACE_DISABLE_SCHEDULER` | unset | `1` disables the scheduler thread at lifespan startup |

Start scripts must:
1. Work when invoked from any current directory (resolve repo root from script path).
2. Create `.venv` if missing; install `requirements.txt` only when import check fails.
3. Copy `.env.example` to `.env` only if `.env` is missing.
4. Poll `http://127.0.0.1:<PORT>/api/health` (up to ~45 s) and open the default browser.
5. Run uvicorn bound to **127.0.0.1** only.
6. `start.sh` uses LF line endings and `set -euo pipefail`; `start.bat` uses CRLF.

---

## 4. Database requirements

SQLite at `data/replace.db`, WAL journal mode, foreign keys ON, `busy_timeout`. Every query uses
`?` parameters; dynamic identifiers come only from allow-lists. Tables (see
`SYSTEM_ARCHITECTURE.md` §4 for full columns):

| Table | Purpose | Key constraints |
| --- | --- | --- |
| `users` | Google account profile (`google_sub` unique) | `UNIQUE(google_sub)` |
| `sessions` | Hashed server-side sessions + per-session CSRF token | PK `token_hash` (SHA-256 hex of raw token), 72 h TTL |
| `oauth_states` | Pending OAuth flows | PK `state_hash`, single-use (deleted on consume), 10 min TTL, provider-bound, encrypted PKCE verifier |
| `secrets` | Encrypted per-user credentials (`gemini`, `smtp`, `telegram`) | `UNIQUE(user_id, kind)`, FK cascade |
| `projects` | Video projects and pipeline state | status/version/script/SEO/package fields |
| `versions` | Immutable draft history | `UNIQUE(project_id, version)`, FK cascade |
| `connections` | YouTube / Meta accounts | `UNIQUE(user_id, provider)`, encrypted token blob |
| `schedules` | Skill → platform/connection + times | FK `connection_id` cascade |
| `publish_queue` | Upload jobs | status/attempts/remote_id/last_error/scheduled_at |
| `notifications` | In-app notifications | read flag (0/1), kind |

Fresh DB must contain **0 rows in all 10 tables** — no seeding, no bootstrap admin.

Time values are UTC ISO-8601 strings from `datetime.now(timezone.utc).isoformat(timespec="seconds")`.

---

## 5. API contract

General:

- JSON request/response (`application/json; charset=utf-8`) except media/static downloads.
- All responses carry the security headers in §7. `/api/*` (except skill previews and `.xlsx`)
  carries `Cache-Control: no-store`.
- Errors: `{"detail": "<friendly message>"}` with status 400/401/403/404/409/422/429. 429 includes
  `Retry-After` seconds. FastAPI validation errors are normalised to a cleaned message in 422.
- Mutations (`POST`, `PUT`, `DELETE`) require `writer()`: valid session → Origin must equal
  `APP_BASE_URL` origin or `http(s)://127.0.0.1:<port>` / `localhost:<port>` same scheme/port →
  `Sec-Fetch-Site` (when present) must be `same-origin` or `none` → `X-CSRF-Token` must match the
  session's token (constant-time).
- Reads require `require_user` unless marked public. Owner-scoped resources return **404** for
  another user's IDs.

### 5.1 Auth and account

`GET /api/config/status` (public) →
```json
{"app":"RePlace","google_login_configured":false,"meta_configured":false,
 "app_base_url":"http://127.0.0.1:8000",
 "redirect_uris":{"google_login":"…/api/auth/google/callback","youtube":"…/api/connect/youtube/callback","meta":"…/api/connect/meta/callback"},
 "public_media_base_url_configured":false}
```

`GET /api/auth/google/start`: extra rate limit `google_login` (20/min); 302 to Google with
`scope="openid email profile"`, `response_type=code`, `code_challenge_method=S256`,
`include_granted_scopes=true`, `prompt=select_account`, state cookie-less. If not configured → 400.

`GET /api/auth/google/callback?code&state`: burns state, exchanges code, upserts user, creates
session, sets cookie, 302 to `/?...` with either success or `auth_error`; callback logic runs on
`/` and the frontend strips params.

`GET /api/me` → `{user:{id,email,name}, csrf_token, gemini:{configured}, alerts:{smtp:{configured,host,port,username,from_addr,to_addr,security,has_password}, telegram:{configured,chat_id,has_token}}, app_base_url}`.
No key/password/token values ever appear.

`POST /api/auth/logout` (writer) → `{ok:true}`, deletes session row, clears cookie.

`POST /api/gemini/key` (writer; extra bucket `gemini_verify` 15/min) body `{api_key}` (1–300 chars)
→ verifies live via `GET <base>/models` with `x-goog-api-key`; on success stores encrypted
`{"api_key": …}` and meta `verified_at` → `{configured: true, verified_at}`. Validation messages
are returned as 400.

`DELETE /api/gemini/key` (writer) → removes secret → `{configured: false}`.

### 5.2 Skills and projects

`GET /api/skills` → `{skills:[{id,name,tagline,description,aspect_ratio,resolution,
duration_range_seconds,scene_count_range,accent_color,sample_cues,has_preview,preview_url}]}`.
Never includes `gemini_system_prompt` or config internals.

`GET /api/skill-previews/{filename}` (public): `filename` must be `<valid-skill-id>.png`; serves
`skills/<id>/preview.png` or renders a 1080×1350 fallback via `renderer.render_skill_preview` with
`Cache-Control` allowed (static-like). Unknown names → 404.

`POST /api/projects` (writer; bucket `project_create` 20/min) body:
```json
{"skill_id":"crimson-editorial-reel","title":"3–140 chars","reference_url":"optional https URL",
 "language":"English|Hinglish","alert_method":"in_app|email|telegram"}
```
Checks: skill exists; trimmed/collapsed title ≥ 3 chars; language/alert method valid; SMTP/Telegram
configured for chosen alert method; user has a stored Gemini key; reference URL passes
`validate_public_https_url`. Inserts `queued` project, starts draft thread, returns 201 with full
project serialisation.

Project full serialisation fields: `id, skill_id, skill_name, title, language, alert_method,
status, version, error, created_at, updated_at, reference_url, script, seo, feedback_log,
versions[{version, feedback, created_at, video_url}], media{video_url, thumbnail_url, tracker_url},
queue[{id, platform, status, scheduled_at, attempts, remote_id, last_error, connection_name}]`.
List serialisation: `id, skill_id, skill_name, title, language, alert_method, status, version,
error, created_at, updated_at, has_package`.

`POST /api/projects/{id}/revise` body `{feedback}` (trimmed ≥ 3 chars, ≤1500) — requires Gemini key
and `draft_ready|packaged` (else 409).
`POST /api/projects/{id}/approve` — requires Gemini key and `draft_ready` (else 409).
`POST /api/projects/{id}/retry` — only `failed` (else 409) → status `queued`, starts fresh draft.
`DELETE /api/projects/{id}` — 409 if active; removes project (cascade versions/queue) and package
folder (path validated under `videos/`).
`GET /api/projects/{id}/media/video?version=&download=` — streams chosen version (default latest
ready) MP4; 404 if not rendered; `download=1` adds attachment filename `<slug>_v<N>.mp4`.
`GET /api/projects/{id}/media/thumbnail?download=` — packaged thumbnail PNG; 404 before package.

### 5.3 Tracker

`GET /api/tracker/summary` → `{exists, download_url, packaged:[{id,title,skill_name,version,updated_at}], columns:[…12 names…]}` (columns reflect the tracker headers).
`GET /api/tracker.xlsx` → workbook attachment if file exists, else 404 JSON detail.

### 5.4 Connections and alerts

`GET /api/connections` → `{connections:[{id,provider,external_id,display_name,account_type,status,
meta:{channel_url,username,ig_user_id,page_name,page_id,token_expires_at,reason},created_at,updated_at}],
google_configured,meta_configured,public_media_base_url_configured}`. Only whitelisted meta keys.

`GET /api/connect/youtube/start` (session; `connect_start` 20/min): 400 if Google OAuth not
configured; else 302 to Google with PKCE S256, state (provider `youtube`, user_id), scopes
`youtube.upload` + `youtube.readonly`, `access_type=offline`, `prompt=consent`.
`GET /api/connect/youtube/callback`: consumes state; exchanges code with verifier; ensures refresh
token; calls YouTube `channels?part=snippet&mine=true`; stores connection (`external_id=channelId`,
`display_name=channel title`, `meta.channel_url`); redirects `?view=connections&connected=youtube`
or `?connect_error=…`.

`GET /api/connect/meta/start` (session; `connect_start`): 400 if Meta not configured; 302 to
`https://www.facebook.com/v21.0/dialog/oauth` with PKCE S256, comma-separated scopes
`instagram_basic,instagram_content_publish,pages_show_list`, state (provider `meta`, user_id).
`GET /api/connect/meta/callback`: consumes state; exchanges code (+`code_verifier`), upgrades to
long-lived token, reads `/me/accounts?fields=id,name,access_token,instagram_business_account{id,username}`.
No Page with linked IG, or IG `account_type` not in `BUSINESS|CREATOR|MEDIA_CREATOR` → upsert
`status=needs_business` without tokens, redirect `?view=connections&needs_business=meta`.
Eligible → `status=connected`, encrypted `{page_token,user_token}`, meta `ig_user_id, username,
page_id, page_name, token_expires_at` (~55 days), redirect `?connected=meta`. Errors →
`?connect_error=<friendly>`.

`DELETE /api/connections/{id}` (writer) → removes row; 404 if not owned.

`GET /api/settings/alerts` → `{smtp:{configured,host,port,username,from_addr,to_addr,security,
has_password}, telegram:{configured,chat_id,has_token}}`.
`PUT /api/settings/alerts/smtp` body `{host,port,username,password,from_addr,to_addr,security}`
(`security ∈ ssl|starttls|none`; valid email for `to_addr` and `from_addr`/username fallback;
blank `password` reuses saved password; host no whitespace).
`PUT /api/settings/alerts/telegram` body `{bot_token,chat_id}` (`chat_id` matches `^-?\d{3,20}$`
or `@name`; blank token reuses saved token).
`POST /api/settings/alerts/test` body `{channel:"email"|"telegram"}` → sends test; 400 with the
delivery error if settings missing/failing; `{ok:true,message}` on success.

### 5.5 Schedules, queue, notifications

`GET /api/schedules` → `{schedules:[{id,skill_id,skill_name,platform,connection_id,connection_name,
connection_provider,times,enabled,created_at}]}`.
`POST /api/schedules` body `{skill_id,platform:"youtube"|"instagram",connection_id,times:[HH:MM…]}`
— validates skill, platform, time format, 1–6 unique sorted times, owned connection with matching
provider/status, duplicate (user, skill, platform, connection) → 409. Returns 201 `{id,skill_id,
platform,connection_id,times}`.
`DELETE /api/schedules/{id}` → `{ok:true}` or 404.
`GET /api/queue` → `{queue:[{id,project_id,platform,scheduled_at,status,attempts,remote_id,
last_error,created_at,updated_at,project_title,connection_name}]}` (latest 100).
`POST /api/queue/{id}/retry` (writer; only `failed` → 409 otherwise) → status `queued`, attempts 0,
scheduled_at now.
`GET /api/notifications` → `{notifications:[{id,project_id,kind,message,read,created_at}], unread}`.
`POST /api/notifications/read` → `{ok:true}`.

---

## 6. Domain logic requirements

### 6.1 Gemini integration

- Base URL default `https://generativelanguage.googleapis.com/v1beta`; header `x-goog-api-key`.
- `verify_api_key`: `GET /models` status 200 = valid; length 20–200, no whitespace. Maps 400/401/403
  to "Gemini rejected this API key…", 404 to model-unavailable guidance, 429 to quota message, 5xx
  to temporarily unavailable.
- `generate_script`: `POST /models/<model>:generateContent` with `system_instruction` = skill
  `gemini_system_prompt` + global output contract (language rules, scene count rule, 9:16 vertical,
  duration range, field limits: badge ≤ 26, headline ≤ 58, narration ≤ 190, caption ≤ 105,
  visual_cue ≤ 150 chars) + user prompt (topic, optional reference context). `responseMimeType:
  application/json`, `responseSchema: SCRIPT_SCHEMA`, temperature ~0.85.
  Output = `{title, hook, cta, scenes:[{badge, headline, narration, caption, visual_cue,
  duration_seconds}]}` coerced to strings/numbers with whitespace collapsed and length caps.
- `revise_script`: sends previous storyboard + feedback, requires same schema; preserves structure.
- `generate_seo`: `SEO_SCHEMA` → `{seo_title, caption, description, tags[], thumbnail_headline}`.
- Friendly `GeminiError` messages for missing candidates/blocked safety/empty output/malformed JSON.

### 6.2 Renderer

- Dimensions `W=1080`, `H=1920` (scenes, video), thumbnail `1080×1350` (4:5), 30 fps, H.264
  (`libx264`, `yuv420p`, `-movflags +faststart`, no audio).
- Per scene: draw still at full res, FFmpeg `zoompan` Ken-Burns (alternating zoom in/out, 1.00↔1.08),
  `fade` in/out 0.14 s, `frames = max(24, round(duration*30))`, duration clamp 1.2–30 s; concatenate
  clips via concat demuxer with stream copy.
- Text fitting helpers must avoid clipping/overlap inside 1080×1920 and the 4:5 safe zone
  (1080×1350): wrap long words, shrink font until it fits max lines, truncate with ellipsis as last
  resort. Thumbnail headline stays within safe margins so Instagram's grid crop does not cut it.
- Skill-specific scene/thumbnail renderers: `_crimson_*`, `_dossier_*`, `_unable_*`,
  `_overthinking_*`; unknown ids fall back to crimson.
- Fonts loaded from `apps/server/assets/fonts`; missing font must degrade gracefully to Pillow default.
- `find_ffmpeg()` prefers `shutil.which("ffmpeg")`, falls back to `imageio_ffmpeg.get_ffmpeg_exe()`;
  unavailable → `RenderError("FFmpeg is not available…")`.
- All output paths pass `safe_resolve_under(videos_dir, …)`; failure → `RenderError`.
- Preview generation: `render_skill_preview(skill)` uses skill name + `preview_headline`.

### 6.3 Skills loader

- Scans direct child folders of `skills/`, ignoring dot/`__pycache__`.
- Required keys: `id, name, tagline, description, aspect_ratio, duration_range_seconds,
  scene_count_range, gemini_system_prompt`; `id` must match folder and `^[a-z0-9][a-z0-9-]{1,48}$`.
- `duration_range_seconds`: two numbers `0 < lo ≤ hi ≤ 180`; `scene_count_range`: two ints
  `1 ≤ lo ≤ hi ≤ 12`; invalid folder is skipped with a warning.
- `preview_image` (basename only) default `preview.png`.
- Ordering: the four bundled ids in fixed order (`crimson-editorial-reel`,
  `crime-doc-dossier-editor`, `unable-tech-dev-reel`, `overthinking-whatif-reel`), then others
  alphabetically by name.
- Public serialisation strips prompts/config.

### 6.4 Notifications

- In-app notification inserted for every dispatch (including failures as `warning`).
- Email via `smtplib` with `ssl.create_default_context()`: mode `ssl` → `SMTP_SSL`, `starttls` →
  `SMTP` + `starttls()`, `none` → plain; login only when username+password present; timeout 20 s.
- Telegram via `POST https://api.telegram.org/bot<token>/sendMessage` JSON
  `{chat_id, text, disable_web_page_preview:true}`, timeout 15 s, text capped ~3900 chars, token
  never logged.
- Test alert endpoint uses the same functions and surfaces failures as 400.

### 6.5 Scheduler and publishing

- `parse_times`: accepts `HH:MM` pairs (00–23, 00–59), invalid entries skipped.
- `next_occurrence(times, now)`: interprets times in the PC's local timezone; chooses the earliest
  occurrence strictly after now (same day if future, else next day); returns UTC ISO timestamp.
- Scheduler thread: interval 10 s; startup `recover_stuck_jobs()` sets `uploading → queued`; each
  tick processes queued jobs with `scheduled_at ≤ now` (claim with conditional UPDATE; skip if
  claim fails).
- Job execution: attempts incremented; on success status `published`, `remote_id` stored, success
  notification; retryable failure with attempts < 3 → status `queued`, `scheduled_at = now + 10 min`,
  `last_error`; otherwise `failed` + warning notification.
- YouTube upload: refresh access token via `https://oauth2.googleapis.com/token` using refresh token
  and client id/secret; resumable init `POST https://www.googleapis.com/upload/youtube/v3/videos?
  uploadType=resumable&part=snippet,status` with `snippet{title ≤100, description ≤4900 incl.
  up to 5 hashtags, tags ≤15, categoryId:"22"}`, `status{privacyStatus from env,
  selfDeclaredMadeForKids:false}`; PUT full MP4 bytes; parse `id`. 401/403 → permanent reconnect
  message; 429/5xx → retryable.
- Instagram publish: requires `ig_user_id` + `page_token` + non-empty `PUBLIC_MEDIA_BASE_URL`;
  builds `video_url = <base>/<relative path of draft_vN.mp4 under videos/>`; `POST
  /<ig_user_id>/media` form `{media_type:REELS, video_url, caption ≤2200 incl. up to 8 hashtags,
  share_to_feed:true, access_token}`; poll `GET /<creation_id>?fields=status_code,status` every 4 s
  up to ~45 times until `FINISHED` (`ERROR`/`EXPIRED` permanent, timeout retryable); `POST
  /<ig_user_id>/media_publish {creation_id}`; fetch `permalink` if available. Graph error codes
  190/102 or HTTP 401 → reconnect; 429/5xx retryable; else permanent.
- Ownership/state checks before upload: project belongs to connection user, connection `connected`,
  project `packaged`, SEO JSON present, approved video exists under `videos/`.

### 6.6 Tracker workbook

- File `videos/content_tracker.xlsx`, sheet "Content Tracker", frozen header row 1, styled with
  crimson fill `DC2626`, white bold font, borders `E4DED3`, widths.
- Headers: `Logged At (UTC)`, `Video Skill`, `Project Title`, `SEO Title`, `Caption`, `Description`,
  `Tags`, `Thumbnail Headline`, `Language`, `Version`, `Video File`, `Thumbnail File`.
- Row values: timestamp ISO, skill name, project title, SEO fields, tags joined as `#tag, #tag`,
  language, `vN`, relative video path, relative thumbnail path.
- `sanitize_excel_value`: strip control chars except tab/CR/LF; if first char or first non-space
  char is one of `= + - @ \t \r \n`, prefix `'`; non-strings left untouched. Workbook reload must
  show zero cells with `data_type == "f"`.
- Existing workbook is loaded and appended; if its header is missing/corrupt it is repaired. An
  OS lock (`PermissionError`) becomes a user message about closing the file.

---

## 7. Security requirements (normative)

1. **Encryption at rest**: AES-256-GCM (96-bit random nonce) for Gemini keys, OAuth tokens, SMTP
   passwords, Telegram bot tokens, and PKCE verifiers; blob format `v1.<b64url(nonce|ct|tag)>`.
   Master key 32 bytes in `data/.master.key`; create with restrictive mode (`0600` on POSIX; hidden
   ACL attempt on Windows); expose `key_file_permissions_ok()`; never served; `data/` git-ignored.
2. **OAuth**: Authorization Code + PKCE `S256` for every flow (login, YouTube, Meta). State token
   random ≥ 32 bytes, only SHA-256 hash stored, single-use (deleted before other checks), 10-minute
   TTL, bound to provider, compared constant-time. No session exists before login callback
   succeeds. Login scopes exactly `openid email profile`; connector scopes exact as §5.4 and never
   mixed with login state.
3. **Sessions**: raw token ≥ 32 random bytes in cookie `replace_session`; server stores only
   SHA-256; cookie flags `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when `COOKIE_SECURE=1`,
   `Max-Age=72h`; expiry checked and expired rows deleted.
4. **CSRF/origin**: all mutations require Origin allow-list + optional `Sec-Fetch-Site` check +
   per-session `X-CSRF-Token` constant-time compare. GET/HEAD routes must not mutate state.
5. **Headers**: on every response (`/api/*`, `/`, static, errors):
   `Content-Security-Policy` = `default-src 'self'; script-src 'self'; style-src 'self'; img-src
   'self' data: blob:; media-src 'self' blob:; font-src 'self'; connect-src 'self'; frame-ancestors
   'none'; base-uri 'self'; form-action 'self'; object-src 'none'`;
   `X-Content-Type-Options: nosniff`; `X-Frame-Options: DENY`; `Referrer-Policy: no-referrer`;
   `Permissions-Policy` disabling camera, microphone, geolocation, payment, usb, interest-cohort;
   `Cross-Origin-Opener-Policy: same-origin`; `Cross-Origin-Resource-Policy: same-origin`.
   `/docs`, `/redoc`, `/openapi.json` disabled.
6. **Markup discipline**: no inline scripts, inline styles, `style=` attributes, `on*=` handlers or
   `javascript:` URLs in `apps/web` HTML or generated templates.
7. **SSRF**: reference URLs only `https://`, default port 443, no userinfo, not localhost/`.local`/
   `.internal`, all DNS answers public (reject private, loopback, link-local incl. 169.254.169.254,
   CGNAT 100.64/10, multicast, reserved, unspecified, IPv4-mapped IPv6); redirects followed manually
   max 3 with re-validation of every hop; response must be HTML/XHTML/text, ≤ 350 KB, timeout 10 s.
8. **Path traversal**: all file operations under `videos/` resolve canonically and require
   `resolved.is_relative_to(videos_dir.resolve())` and not equal to base. Preview filenames limited
   to skill ids.
9. **SQL injection**: 100% parameterised queries; no user input interpolated into SQL identifiers.
10. **Excel injection**: as §6.6.
11. **Rate limiting**: in-memory sliding-window per IP + bucket, `Retry-After` header:
    `/api/auth/`, `/api/connect/` → `oauth` 60/min; `/api/gemini*` → `gemini` 30/min; other
    `/api/*` → `api` 360/min; plus targeted buckets: `google_login` 20/min, `gemini_verify` 15/min,
    `project_create` 20/min, `connect_start` 20/min, `oauth_callback` 60/min.
12. **Network binding**: `127.0.0.1` only; no CORS allowance for third-party origins; no public
    exposure guidance without reverse proxy + HTTPS + `COOKIE_SECURE=1`.
13. **Secret non-exposure**: API responses and logs never contain raw Gemini keys, OAuth tokens,
    SMTP passwords, Telegram tokens, or master key; `/api/me` and `/api/settings/alerts` expose only
    `configured`/`has_*` booleans. No raw secrets in frontend storage.
14. **Isolation**: every project/connection/schedule/queue/notification query scoped by `user_id`;
    cross-user access → 404.
15. **No backdoors**: no demo/fake/bypass/mock routes, no seeded users or content, no login bypass.
16. **Output encoding**: frontend escapes all dynamic text with `esc()`; DOM APIs avoid
    `innerHTML` with raw external values; error messages shown via `textContent`.

---

## 8. Frontend requirements

### 8.1 Structure and routes

- `index.html`: `#view-landing` (landing nav, hero, sign-in/setup card, art cards, steps, footer)
  and `#app-shell` (sidebar with brand + nav + user chip + logout; topbar with eyebrow, title,
  Gemini chip, bell + count, avatar; `#main` containing six `.view` sections: `#view-studio`,
  `#view-projects`, `#view-project`, `#view-connections`, `#view-schedule`, `#view-tracker`;
  bottom nav for small screens), notifications panel, Gemini modal `#modal-gemini`.
- Hash routes: `#/studio` (default after login), `#/projects`, `#/projects/{id}`, `#/connections`,
  `#/schedule`, `#/tracker`. Unknown route → studio. `#/projects/{id}` with non-numeric id → projects.
- On boot: `RP.api.configStatus()` renders landing; `RP.api.me()` decides session. If signed in and
  `gemini.configured` false → open blocking Gemini modal. URL query params from OAuth (`view`,
  `connected`, `needs_business`, `connect_error`, `auth_error`) are handled and removed with
  `history.replaceState`.
- Landing sign-in uses `RP.auth.landingState()`; when Google OAuth is unconfigured, shows a setup
  checklist with copyable redirect URIs.

### 8.2 Views

| View | Requirements |
| --- | --- |
| **Studio** | Skill grid from `/api/skills` (preview, index badge "No. 0N", name, description, ratio/resolution/duration/scene pills, `<details>` visual grammar cues); selecting a card reveals `.create-form` prefilled for that style: topic title (required), reference URL (optional, hint about public HTTPS), language segmented control (English/Hinglish), alert method (In-app/Email/Telegram with availability hints), submit disabled while busy; on success navigate to project detail |
| **Projects** | Header + "New draft" button; empty state ("Nothing on the desk yet."); rows with title, skill, status pill, version, updated time, open link; polls while any project active |
| **Project** | Back link, eyebrow, title, pills (status, version, language, alert label, optional reference link), Download `.mp4` (packaged) and Delete (inactive); autoplay muted looping video preview with controls and optional poster, or progress placeholder while active, or error/retry panel when failed; version chips; feedback textarea + "Render changes · vN" (keeps draft text on polling); Approve & package card; package card with 4:5 thumbnail, Copy buttons for SEO title/caption/description/tags/thumbnail headline, download buttons (mp4, thumbnail PNG, tracker xlsx); storyboard cards (hook/CTA, numbered scenes with badge/headline/narration/caption/visual cue/duration); polling 2.5 s until stable key |
| **Connections** | Publishing accounts cards (YouTube, Instagram/Facebook) with provider mark, status chip, connected account name/meta, connect/reconnect/disconnect buttons, scopes note, configuration guidance if OAuth creds missing, Instagram `needs_business` guidance with Copy-Paste & Save path, `<details>` redirect URIs with copy buttons; Alerts section: SMTP card form + Save + Send test, Telegram card form + Save + Send test, in-app always-on note; never displays password/token |
| **Schedule** | Local-scheduler honesty note; mapping form: skill select, platform select (YouTube Shorts / Instagram Reels), connected account select (eligible only, or disabled with hint), publish times input (comma-separated HH:MM, up to 6); existing mappings list with delete; publish queue table with status/attempts/error and Retry for failed; polls queue every 10 s |
| **Tracker** | Summary of `videos/content_tracker.xlsx` columns, empty state explaining first package creates the workbook, packaged projects list, Download `.xlsx` enabled only when workbook exists |

### 8.3 Design tokens and quality

- Palette: `--cream #FAF7F2`, `--cream-deep`, `--paper #FFFFFF`, `--line #E4DED3`, `--crimson
  #DC2626`, `--gold #D97706`, `--ink #18181B`, supporting green success tokens and stone neutrals.
  **Forbidden**: purple/indigo/violet/magenta/fuchsia/lavender/plum/orchid/amethyst tokens and hex/hsl
  colors in the purple hue band (~232°–326° with saturation/value above threshold), in
  `apps/web/**`, `skills/*/config.json` and the renderer palette.
- Typography: DM Serif Display (display/headings), Barlow (UI/body), IBM Plex Mono (eyebrows,
  labels, metadata), plus per-skill fonts on rendered video. Local `@font-face` only.
- Responsive: desktop sidebar (≥ ~980 px) collapses to top bar + bottom 5-item nav (Studio,
  Projects, Connections, Schedule, Tracker) on narrow screens; no horizontal overflow at 912 px
  and 375 px widths; tap targets ≥ 40 px.
- Accessibility: visible `:focus-visible` outline, modal focus trapping/restore, `aria-label` on
  icon-only buttons, `aria-current` on nav, `role="alert"`/`status` where apt, Escape closes modal
  only when allowed.
- Motion: subtle transitions only; toasts auto-dismiss; loader/progress animations must not
  introduce forbidden colors.

---

## 9. Testing and quality gates

1. `python -m compileall apps/server` and import check (`python -c "import sys; sys.path.insert(0,'apps/server'); from server.api import create_app; create_app()"`).
2. `node --check apps/web/js/api.js apps/web/js/ui.js apps/web/js/auth.js apps/web/js/app.js`.
3. `python scripts/verify_security.py` → exit 0, 30/30 PASS. Must run in isolated temp dirs and
   clean up after itself.
4. Render test: produce `draft_v1.mp4` via `renderer.render_video`; confirm with FFprobe/ffmpeg that
   it is H.264, 1080×1920, 30 fps, valid duration; produce `render_thumbnail` 1080×1350 and inspect
   for clipping.
5. Live smoke test: start server on 127.0.0.1 with temp data dirs; verify `/api/health` 200,
   `/api/config/status` 200, `/` 200 with CSP, unauthenticated `/api/me` 401, preview PNG 200,
   JS/CSS 200. Browser console clean apart from expected initial 401 when signed out.
6. Leave repo clean: no runtime `data/`, `videos/`, `.venv/`, `.env`, `__pycache__` tracked or
   untracked leftovers beyond source; `git status` shows only intended files.

---

## 10. Acceptance checklist

- [x] One-command start scripts for Windows and POSIX; uvicorn bound to 127.0.0.1.
- [x] 10-table SQLite schema, fresh DB empty; parameterised queries; WAL.
- [x] AES-256-GCM at rest with git-ignored 32-byte master key; tamper/wrong-key rejection tested.
- [x] Google login + YouTube + Meta OAuth with PKCE S256, hashed single-use 10-min state, exact scopes.
- [x] HttpOnly SameSite=Lax sessions; Origin + per-session CSRF token on mutations; logout destroys session.
- [x] Strict CSP + all security headers; docs disabled; no inline script/style/handlers.
- [x] 2-Tap Gemini helper forced after login, live-verified, encrypted, never echoed.
- [x] 4 bundled skills with exact ids + previews + system prompts server-side only.
- [x] Draft → render MP4 → notifications → revise v2+ → approve & package (SEO, 4:5 thumbnail, tracker row, downloads).
- [x] Tracker formula-injection neutralisation verified by workbook reload.
- [x] SSRF + path traversal + rate-limit guards verified.
- [x] YouTube/Instagram connectors with professional-account verification and friendly guidance.
- [x] Local scheduler with mapping, timezone conversion, overdue catch-up, retry/backoff, startup recovery.
- [x] Editorial Cream & Crimson UI, zero purple tokens, no demo data, responsive, visually inspected.
- [x] README + docs + 30/30 verify script.
