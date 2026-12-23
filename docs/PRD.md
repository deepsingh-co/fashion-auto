# RePlace — Product Requirements Document (PRD)

| Field | Value |
| --- | --- |
| Product | RePlace — local-first AI video studio & auto-publisher |
| Version | 1.0 |
| Status | Implemented (bundled skills, local scheduler, security audit passing) |
| Platform | Local web app on `http://127.0.0.1:8000` (Windows, macOS, Linux) |
| Runtime | Python 3.10+ (FastAPI, SQLite, Pillow, FFmpeg) + static vanilla JS SPA |
| Document owner | Product / Engineering |

---

## 1. Product vision

Independent creators, faceless-channel operators, coaches and small agencies need to
publish a steady stream of vertical short-form videos. Existing tools are either
expensive cloud subscriptions that pool AI credits, or brittle editing templates that
still require manual copywriting, rendering and publishing.

**RePlace** is a white-label, multi-user, local-first studio that turns one topic into a
finished vertical video package using the creator's **own Gemini API key**, renders it
on the creator's own PC, and publishes it to the creator's own accounts through official
OAuth connectors on a local schedule. No paid cloud hosting, no shared keys, no mock
data, no lock-in.

**One-liner:** Type a topic, pick a style, and get a rendered reel, SEO package,
thumbnail, tracker row and scheduled upload — all from one local app.

### Product principles

1. **Local-first, private by default.** Binds `127.0.0.1`, stores everything on disk,
   encrypts every credential at rest, never exposes secrets to the browser.
2. **Bring your own Gemini key.** Every AI call runs server-side with the signed-in
   user's verified key. No bundled/shared key.
3. **Real output only.** Every draft is a playable H.264 1080×1920 MP4 rendered with
   Pillow + FFmpeg; every package is a downloadable folder plus a real `.xlsx` row.
4. **Zero demo theater.** Fresh installs start with empty tables, no fake users, no
   fake projects, no bypass routes.
5. **Official integrations only.** Google OAuth 2.0 + PKCE; Meta Graph API OAuth. Never
   asks for social passwords.
6. **Editorial Cream & Crimson identity.** Calm cream paper, crimson accents, serif
   headlines; no purple/indigo/violet tokens anywhere.

---

## 2. Problem statement

| Pain | Current workaround | RePlace answer |
| --- | --- | --- |
| AI video tools charge recurring credits and keep prompts/keys in the cloud | Monthly subscriptions, quota limits, shared keys | Local app; each user's own Gemini key encrypted on their PC |
| Script → visuals → voice/captions → thumbnail → copy → upload is 6 tools | Copy-paste across ChatGPT, Canva, CapCut, Notes, Studio | One pipeline: storyboard → render → feedback loop → package → tracker → publish |
| Feedback changes restart everything | Manual re-edit from scratch | "Render changes" produces v2, v3… keeping older versions playable |
| Publishing cadence is manual and time-zone messy | Phone reminders | Smart style-to-channel mapping + local scheduler with overdue catch-up |
| Copy-paste to spreadsheet has formula injection risk | Blindly pasted text | Tracker writer neutralises every cell that starts with `= + - @` or control chars |

---

## 3. Target users & personas

| Persona | Profile | Primary jobs |
| --- | --- | --- |
| **Solo faceless creator** | Runs a Shorts/Reels channel, no camera, wants 1–2 posts/day | Pick a style, enter a topic, preview draft, approve, let schedule upload to YouTube |
| **Agency operator** | Manages several clients' channels from one PC | Separate Google sign-ins per operator; per-user connections and encrypted tokens; white-label |
| **Coach / educator** | Explains frameworks; values Hinglish/English mix | Hinglish narration, editorial style, caption-first preview |
| **Casual creator** | No developer skills; does not want terminal work | `start.bat`/`start.sh` + 2-tap Gemini helper inside the app |

### Jobs to be done

- *When* I have an idea for a short video, *I want* to pick a proven visual style and
  type one line, *so that* I get a watchable vertical draft without opening an editor.
- *When* the draft is 80% right, *I want* to describe the change in plain words, *so
  that* I get Draft v2 without redoing setup.
- *When* it is right, *I want* the SEO title, caption, description, tags, a 4:5
  thumbnail and a tracker row prepared, *so that* publishing is copy/paste or one click.
- *When* I approve packages regularly, *I want* each style to map to a channel and local
  publish times, *so that* uploads happen automatically while my PC is on and overdue
  uploads catch up when it wakes.
- *When* I connect YouTube or Instagram, *I want* official OAuth with clear guidance and
  no passwords shared, *so that* my account is safe.

---

## 4. Scope

### 4.1 In scope (v1)

- One-command local start for Windows (`scripts/start.bat`) and POSIX/Git Bash (`scripts/start.sh`).
- Google OAuth 2.0 login with PKCE `S256`, scopes `openid email profile`, server-side
  sessions and logout.
- 2-Tap Gemini Key Helper immediately after sign-in: open AI Studio in one click, auto-detect
  copied key on window focus (manual paste fallback), live verification, AES-256-GCM
  encryption, unlock studio.
- Dynamically loaded video skills from `skills/<id>/config.json` + `preview.png`.
- Four bundled skills (exact ids):
  - `crimson-editorial-reel` — Crimson Editorial Reel
  - `crime-doc-dossier-editor` — Crime Doc Dossier
  - `unable-tech-dev-reel` — Unable Tech Dev Reel (exactly 9 scenes)
  - `overthinking-whatif-reel` — Overthinking What-If Reel ("Day X of Overthinking")
- Project creation with style, topic title, optional reference URL (public HTTPS only),
  language (English / Hinglish), alert method (in-app / email / Telegram).
- Gemini structured storyboard generation (JSON schema) → Pillow scene rendering →
  FFmpeg H.264 1080×1920 MP4.
- Notifications: in-app always; optional SMTP email and Telegram bot; test buttons.
- Revision loop ("Render changes") → v2, v3… with version chips and preserved draft history.
- Final Approve & Package: Gemini SEO fields, 4:5 thumbnail (1080×1350) with grid-safe
  headline, folder under `videos/<skill_id>/<slug>-<project_id>/`, tracker row in
  `videos/content_tracker.xlsx`, one-tap Copy buttons and downloads (`.mp4`, PNG, `.xlsx`).
- Official connectors: YouTube OAuth (PKCE S256; `youtube.upload`, `youtube.readonly`;
  channel lookup) and Meta Graph OAuth (PKCE S256; `instagram_basic`,
  `instagram_content_publish`, `pages_show_list`; professional IG + linked Page check;
  friendly guidance otherwise).
- Smart topic-to-channel mapping and local scheduler (10-second tick, retries, overdue
  catch-up, interrupted-upload recovery).
- Security architecture and 30-check verification script (`scripts/verify_security.py`).
- Documentation set (`README.md`, `docs/`).

### 4.2 Out of scope (v1)

- Cloud hosting, multi-tenant SaaS billing, team roles/permissions.
- AI voice-over, music libraries or audio mixing (rendered videos are silent motion-card
  reels with captions, intended for native platform audio).
- Video upload of user-supplied footage or image-to-video models.
- Direct publishing to TikTok, LinkedIn, X, or Facebook feed (only YouTube + Instagram).
- Mobile native apps; mobile browsers are supported by the responsive layout.
- Bulk creation / batch topic lists.
- Built-in media hosting for Instagram; operators either configure `PUBLIC_MEDIA_BASE_URL`
  or use Copy-Paste & Save.

---

## 5. Functional requirements

### 5.1 Onboarding & authentication

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-AUTH-1 | Google login uses OAuth 2.0 Authorization Code with PKCE `S256` and scopes `openid email profile` | Start URL has `code_challenge_method=S256`, 43-char challenge, exact scope string; state is single-use |
| FR-AUTH-2 | Sessions are server-side, HttpOnly, SameSite=Lax cookies, 72-hour TTL; raw token is never stored | DB stores SHA-256(token); expired sessions rejected 401 and deleted |
| FR-AUTH-3 | Logout kills the session server-side | Requires CSRF + Origin; subsequent `/api/me` is 401 |
| FR-AUTH-4 | Every mutating route requires Origin + per-session `X-CSRF-Token` | Missing/wrong values return 403; state unchanged |
| FR-AUTH-5 | If Google credentials are missing, landing shows a setup checklist with exact redirect URIs and copy buttons | No crash; no secret shown; `google_login_configured=false` |

### 5.2 Gemini key helper

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-GEM-1 | Helper is forced on login until a key is connected; two steps maximum | Modal cannot be dismissed while `gemini.configured=false` |
| FR-GEM-2 | Step 1 opens `https://aistudio.google.com/apikey`; Step 2 auto-detects clipboard key on focus/visibility with manual paste fallback | Detect accepts standard `AIza…` and newer AI Studio authorization `AQ.…` keys; paste + Verify always available |
| FR-GEM-3 | Key is verified with a minimal live Gemini `generateContent` call before saving (not only `models.list`, which answers 200 for restricted projects). If the preferred model has been retired or has zero quota for that key, a current text model from the key's own `models.list` is auto-selected, verified and stored with the key. | Invalid key or a project blocked from inference (e.g. free tier unavailable, billing/verification needed) shows plain, accurate guidance and is not stored; a key from a new project works without editing `.env` (e.g. `gemini-2.5-flash` retired → `gemini-3.5-flash-lite` chosen automatically) |
| FR-GEM-4 | Key stored encrypted (AES-256-GCM) per user; API exposes only `{configured: true/false}` | Raw key absent from DB plaintext and all HTTP responses |
| FR-GEM-5 | All Gemini calls run server-side using the signed-in user's key | No API key in frontend storage; user can remove key |

### 5.3 Skills & studio

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-SKILL-1 | Skills load dynamically from `skills/<id>/config.json`; invalid configs are skipped | Order puts the 4 bundled ids first, then alphabetical |
| FR-SKILL-2 | Studio "Choose a video type" shows a card per skill with preview image, badges (ratio/resolution/duration/scenes), description and cues | Preview served from `/api/skill-previews/<id>.png`; system prompt never serialized |
| FR-SKILL-3 | Selected style reveals the create form: topic title, optional reference URL, language (English/Hinglish), alert method | Email/Telegram options explain prerequisite settings; reference URL validated public HTTPS |
| FR-SKILL-4 | Creating a project returns immediately and processes in background | Project is listed and polled; failures show friendly message with retry |

### 5.4 Draft pipeline

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-DRAFT-1 | Gemini generates storyboard JSON with `title, hook, cta, scenes[{badge,headline,narration,caption,visual_cue,duration_seconds}]` matching skill constraints | Scene counts and total duration respect skill range; JSON schema enforced |
| FR-DRAFT-2 | Renderer paints each scene 1080×1920 with the skill's visual grammar and encodes H.264 MP4 at 30 fps | Output has valid moov, plays in browser, matches skill palette |
| FR-DRAFT-3 | Optional reference URL is fetched safely server-side (public HTTPS only) and supplied as context | Private/loopback/metadata URLs rejected; failure is non-fatal |
| FR-DRAFT-4 | Draft completion dispatches alerts per method (in-app always + email/telegram when chosen) | Notification row exists; delivery failures add warning notification, project stays ready |

### 5.5 Revisions & final package

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-REV-1 | Feedback (1–1500 chars) triggers Gemini revision and a new render `draft_vN.mp4` | Version increments; previous versions remain listed with video URLs; feedback logged |
| FR-REV-2 | `POST /approve` only from `draft_ready`; creates SEO JSON + thumbnail + tracker row atomically enough to report lock errors | Workbook lock gives actionable message; project marked packaged only on success |
| FR-REV-3 | Package folder under `videos/<skill_id>/<slug>-<project_id>/` contains `draft_vN.mp4` and `thumbnail.png` | Paths validated inside `videos/`; downloads use `&download=1` |
| FR-REV-4 | Thumbnail is 1080×1350 (4:5) with `thumbnail_headline` fitted inside safe zone | Headline legible, no clipping; preview visually checked |
| FR-REV-5 | SEO fields (`seo_title`, `caption`, `description`, `tags`, `thumbnail_headline`) shown with Copy buttons; downloads for mp4, PNG, xlsx | Clipboard fallback works; copy uses registry, no inline handlers |

### 5.6 Tracker

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-TRK-1 | Each approved package appends exactly one row with 12 columns (logged UTC, skill, title, SEO title, caption, description, tags, thumbnail headline, language, version, video file, thumbnail file) | Header styled crimson; reload shows one more row |
| FR-TRK-2 | All written strings neutralised against spreadsheet formula injection | Values starting with `= + - @` (or leading tab/CR/LF/space) are prefixed with `'`; never stored as formulas |
| FR-TRK-3 | `GET /api/tracker.xlsx` downloads workbook only when it exists; Tracker page summarizes packages | 404/disabled state before first package; friendly empty state |

### 5.7 Connections & alerts

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-CONN-1 | YouTube connection uses Google OAuth PKCE S256 with upload + readonly scopes, access_type=offline, prompt=consent, separate from login | Stored refresh token encrypted; channel title/id fetched live and shown |
| FR-CONN-2 | Meta connection uses Facebook OAuth PKCE S256 with `instagram_basic, instagram_content_publish, pages_show_list` | Instagram Business/Creator linked to a Page becomes connected; otherwise `needs_business` guidance is shown with Copy-Paste & Save path |
| FR-CONN-3 | Users can disconnect either account; deleting removes tokens | UI reflects state; API never returns tokens |
| FR-CONN-4 | SMTP/Telegram settings stored encrypted; only non-secret metadata and booleans returned | Passwords/tokens never echoed; test alert reports actionable error |
| FR-CONN-5 | If OAuth app credentials are missing, guidance explains exact `.env` values needed | Buttons disabled/blocked with guidance; no crash |

### 5.8 Scheduling, queue & publishing

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| FR-SCH-1 | Map each skill to an eligible connected account and 1–6 local times `HH:MM`; duplicates blocked | Platform/provider/status validated; times sorted |
| FR-SCH-2 | Approval enqueues uploads for each mapped schedule at next local occurrence (converted to UTC) | One queue row per mapped platform per schedule; IG without public media base logs warning and skips |
| FR-SCH-3 | Local scheduler ticks every 10 s; claims due queued jobs; uploads via official APIs | YouTube resumable upload returns video id; IG container→poll→publish returns media id/permalink |
| FR-SCH-4 | Retryable failures requeue with 10-minute back-off up to 3 attempts; permanent failures marked failed with notification | Queue page shows status, attempts, error; failed rows can be retried manually |
| FR-SCH-5 | Startup recovers `uploading` jobs to `queued`; overdue jobs run on next tick | Simulated restart leaves no stuck uploading jobs |
| FR-SCH-6 | Queue page shows recent jobs and polling updates; notifications bell shows unread count | Polling stops on view change; mark all read works |

---

## 6. Non-functional requirements

| Area | Requirement |
| --- | --- |
| **Performance** | Project creation responds immediately (<1 s, background thread). Local UI polls every 2.5–10 s only on relevant views. Server is single-process uvicorn, fine for one operator on a laptop. |
| **Reliability** | SQLite WAL, per-call connections; pipeline errors update project `status=failed` with a friendly error; file locks (Excel) reported clearly; scheduler recovers interrupted uploads. |
| **Security** | See `SECURITY_AUDIT.md`. Encryption at rest, PKCE S256, hashed single-use OAuth state, CSRF + Origin, strict CSP, SSRF/path/Excel guards, rate limits, 127.0.0.1 binding. |
| **Privacy** | No telemetry, no analytics, no third-party scripts or CDNs. Fonts and icons are local. Remote channel avatars are not loaded (initials monograms). |
| **Usability** | Zero terminal work after start; friendly empty states; inline guidance for every prerequisite; responsive desktop + mobile layouts; keyboard-accessible modal with focus return. |
| **Portability** | Windows 10/11, macOS, Linux, WSL/Git Bash. Python 3.10+. No Node/build step required at runtime. |
| **Maintainability** | Small single-responsibility modules under `apps/server/server/`, plain JS namespaces (`RP.api`, `RP.ui`, `RP.auth`, `RP.app`), skills data-driven, docs in `docs/`. |
| **Accessibility** | Semantic landmarks, labelled inputs, visible focus rings, `aria-label`s on icon buttons, status text not colour-only (`statusPill` includes labels), reduced-motion friendliness via simple transitions. |
| **Design** | Editorial Cream & Crimson tokens only; Anton/DM Serif/Barlow/IBM Plex Mono local fonts; no purple hues; no inline styles/scripts (CSP compatible). |

---

## 7. Key user journeys

### Journey A — First draft (new user)

1. Runs `scripts/start.bat` → browser opens landing with sign-in card and style showcase.
2. **Continue with Google** → consent → redirected back signed in → Gemini helper opens automatically.
3. Step 1 opens AI Studio; user copies a key; returns → key auto-detected → **Verify & connect** → studio unlocks.
4. **Studio** → selects *Crimson Editorial Reel* → title "Why your best ideas arrive in the shower" → English → In-app → **Create draft**.
5. Project page shows live pipeline progress; draft video autoplays muted; bell shows notification.
6. Plays draft; writes feedback "Make the hook shorter and add a scene about walking" → **Render changes · v2**; v2 finishes and autoplays.
7. **Final approve & package** → SEO copy, 4:5 thumbnail, tracker row and downloads appear.

### Journey B — Schedule to YouTube

1. **Connections** → *Connect YouTube* → Google consent with YouTube scopes → account verified with channel name.
2. **Schedule** → style *Overthinking What-If Reel* → YouTube Shorts → channel → times `11:00, 19:00` → Save mapping.
3. Next approval in that style enqueues uploads for the next 11:00 and 19:00 local time.
4. PC sleeps past 11:00; on wake RePlace's scheduler runs the overdue job, uploads privately, logs the remote id and adds a success notification.

### Journey C — Instagram without a business account

1. **Connections** → *Connect Instagram* → Meta consent → account is personal or has no linked Page.
2. RePlace shows a `needs_business` panel: convert to Professional and link a Page, or use **Copy-Paste & Save**.
3. User still downloads `.mp4` + thumbnail and copies SEO text from the package.

---

## 8. Project status model

```
queued ─► generating ─► rendering ─► draft_ready ─┬─► revising ─► rendering ─► draft_ready (v+1)
                                                   ├─► packaging ─► packaged
                                                   └─► (failure at any step) failed ─(retry)─► queued
```

- `draft_ready`, `packaged`, `failed` are stable states; `failed` can be retried as a fresh
  draft generation; `packaged` can still be revised (becomes `draft_ready` at v+1 and
  clears the package marker until re-approved).
- Delete is refused (409) while a project is active.

Queue job states: `queued → uploading → published` or `failed`; retryable errors return to
`queued` with `scheduled_at = now + 10 min` until `attempts == 3`.

Skill config schema (required keys): `id`, `name`, `tagline`, `description`,
`aspect_ratio`, `duration_range_seconds [lo, hi]` (0 < lo ≤ hi ≤ 180),
`scene_count_range [lo, hi]` (1..12), `gemini_system_prompt`; optional `resolution`,
`accent_color`, `sample_cues`, `preview_image`, `preview_headline`.

---

## 9. Success metrics (local product)

Since RePlace has no telemetry, success is measured by operator outcomes:

| Metric | Target |
| --- | --- |
| Time from first start to first rendered draft | ≤ 5 minutes including OAuth + Gemini key |
| Draft render success without manual file edits | ≥ 95% on a modern laptop for 18–36 s reels |
| Revisions handled without restarting a project | 100% via version loop |
| Final package completeness (mp4 + thumbnail + SEO + tracker row) | 100% of packaged projects |
| Security verification | 30/30 checks pass (`verify_security.py`) |
| Demo/fake content in fresh install | 0 rows, 0 routes |

---

## 10. Risks & mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| User pastes an invalid or quota-exhausted Gemini key | Draft fails | Live verification before saving; friendly errors; retry from project page |
| OAuth redirect mismatch | Cannot sign in / connect | Landing + Connections show exact redirect URIs with copy buttons |
| Instagram account not professional or no public media URL | Auto-publish unavailable | Up-front OAuth verification + guidance + Copy-Paste & Save export |
| Excel file open during approval | Packaging fails | Clear locked-file message; retry approve |
| Formula injection via Gemini/user text in tracker | Spreadsheet exploit | Every written cell passes `sanitize_excel_value`; audited by tests |
| Prompt injection via reference URL page | Skewed storyboard | Page text is clearly quoted as untrusted source context; system prompt hierarchy keeps output schema/limits |
| PC off at scheduled time | Missed upload | Local queue persists; overdue jobs run on next start; UI states scheduler limits honestly |
| Master key loss / theft | Secrets unreadable / exposed locally | Key inside git-ignored `data/`, mode 0600 on POSIX, Windows ACL restriction attempted, no route, backup guidance |
| OAuth token expiry (Meta ~55–60 days) | Publishing fails until reconnect | Permanent failure message tells user to reconnect; re-auth refreshes token |

---

## 11. Future roadmap (post-v1, not committed)

- Optional local voice-over (offline TTS) and auto-captions burned to video.
- More skill renderers, batch topic queues, calendar heat-map of publish slots.
- Export/import encrypted backup bundle (`replace.db` + `.master.key`).
- Optional desktop tray wrapper; still 127.0.0.1 only.
- Facebook Page video publishing and richer analytics read-back from YouTube.

---

## 12. Acceptance summary

The v1 release is accepted when:

1. A fresh clone starts via `scripts/start.bat` (Windows) or `scripts/start.sh` (POSIX)
   and serves the landing page on `127.0.0.1:8000` with no manual setup beyond credentials.
2. Google login, Gemini helper, draft → revise → approve → package, tracker download,
   connectors (with clear guidance when unconfigured), and schedule/queue flows work as
   described above.
3. `python scripts/verify_security.py` reports **all 30 checks passed**.
4. This repo contains the required docs, four skills, scripts and app layout, with zero
   purple design tokens, zero inline scripts/styles in markup, and zero seeded data.
