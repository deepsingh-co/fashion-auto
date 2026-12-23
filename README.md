# RePlace — Local-First AI Video Studio & Auto-Publisher

RePlace is a white-label, multi-user, Gemini-powered vertical video studio that runs
entirely on your own computer. Pick a video style, type a topic, and RePlace writes a
structured storyboard with **your own Gemini API key**, renders a real 1080×1920 H.264
MP4 with Pillow + FFmpeg, lets you iterate on the cut, then packages SEO copy, a 4:5
thumbnail and a spreadsheet tracker row. Approved packages can be published through
official YouTube and Instagram (Meta Graph) OAuth connectors with a smart topic-to-channel
schedule.

- **No paid cloud hosting.** FastAPI + SQLite + local files. One command starts it.
- **No shared AI quota.** Every user connects their own Gemini key in a 2-tap helper;
  keys are encrypted at rest (AES-256-GCM) and never sent back to the browser.
- **No fake data, no demo logins, no bypasses.** A fresh database is completely empty.
- **Localhost only.** The server binds `127.0.0.1` and is not meant to be exposed to
  the public internet.

Design language: **Editorial Cream & Crimson** — cream paper `#FAF7F2`, white cards
`#FFFFFF`, warm borders `#E4DED3`, crimson `#DC2626`, gold `#D97706`, ink `#18181B`.
No purple/indigo/violet tokens anywhere.

---

## 1. Quick start

**Prerequisites:** Python 3.10 or newer. Everything else is installed into a local
`.venv` on first run. FFmpeg is bundled through `imageio-ffmpeg` (a system `ffmpeg`
on PATH is used when present).

### Windows

Double-click **`scripts\start.bat`**, or from a terminal:

```bat
scripts\start.bat
```

### macOS / Linux / WSL / Git Bash

```bash
bash scripts/start.sh
```

The script:

1. creates `.venv` in the repo root if it is missing,
2. installs `requirements.txt` only when a dependency is missing,
3. copies `.env.example` to `.env` on first run (never overwrites an existing `.env`),
4. waits for `GET /api/health` and opens `http://127.0.0.1:8000` in your browser,
5. runs `uvicorn main:app --app-dir apps/server --host 127.0.0.1`.

Keep the terminal window open while you use RePlace. Press `Ctrl+C` to stop it.
To change the port, set `REPLACE_PORT` (and update `APP_BASE_URL` in `.env` to match).

### First-run checklist inside the app

1. **Sign in with Google** (OAuth 2.0 + PKCE).
2. **Connect your Gemini key** in the 2-tap helper: open
   `https://aistudio.google.com/apikey`, create/copy a key, switch back — RePlace catches
   it from the clipboard (or paste it manually), verifies it with a real Gemini
   `generateContent` call (so keys from restricted projects are caught immediately),
   auto-selects a current model that key can actually use, encrypts the key, and unlocks
   the studio. New AI Studio authorization keys start with `AQ.`; classic keys start with
   `AIza` — both work.
3. Choose a video type, type a topic, press **Create draft**.

If Google OAuth is not configured yet, the landing page explains exactly which values to
add to `.env` and lists the redirect URIs to paste into Google Cloud Console.

---

## 2. Configure Google OAuth (sign-in + YouTube)

1. Go to **Google Cloud Console → APIs & Services → Credentials** and create an
   **OAuth client ID** of type **Web application**.
2. Add these **Authorised redirect URIs** (exactly):
   - `http://127.0.0.1:8000/api/auth/google/callback` — Google sign-in
   - `http://127.0.0.1:8000/api/connect/youtube/callback` — YouTube channel connection
3. Enable **YouTube Data API v3** for the project (needed for the YouTube connector).
4. On the OAuth consent screen, add your own Google account as a **test user** while
   the app is in testing mode.
5. Copy `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` into `.env`, then restart RePlace.

Scopes used:

| Flow | Scopes | Stored separately? |
| --- | --- | --- |
| Google sign-in | `openid email profile` | Session cookie only |
| YouTube connect | `youtube.upload`, `youtube.readonly` | Encrypted refresh token per user |

YouTube uploads default to **private** (`YOUTUBE_PRIVACY=private` in `.env`; you can
set `unlisted` or `public`). Unverified Google OAuth apps may be limited by Google to
private uploads until the app passes Google's verification/audit — this is a Google
account requirement, not a RePlace limitation.

## 3. Configure Instagram / Facebook (optional)

1. Create an app at **developers.facebook.com** and add the **Instagram** product
   (Instagram API with Instagram Login / Facebook Login for Business as required by
   your app type) with these permissions:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`.
2. Add the redirect URI:
   `http://127.0.0.1:8000/api/connect/meta/callback`
3. Put `META_APP_ID` and `META_APP_SECRET` in `.env` and restart.

RePlace verifies that the connected account is an **Instagram Business or Creator**
account linked to a Facebook Page. If it is a personal account or no Page is linked,
RePlace does not fail silently: it shows friendly guidance and you can still use the
**Copy-Paste & Save** package flow (copy the SEO title / caption / description, download
the `.mp4` and thumbnail, and post manually).

**Automated Instagram publishing needs a public video URL.** Meta's Content Publishing
API fetches the video from a URL. Set `PUBLIC_MEDIA_BASE_URL` in `.env` to a public HTTPS
base that serves your `videos/` folder (for example a tunnel or object storage mirror:
video URLs become `<PUBLIC_MEDIA_BASE_URL>/<skill>/<project>/draft_vN.mp4`). Without it,
Instagram jobs stay in Copy-Paste & Save guidance.

---

## 4. Using the studio

1. **Studio** — pick one of the four bundled video styles, type a **topic title**,
   optionally add a **public HTTPS reference URL** (SSRF-checked; only public hosts on
   port 443), choose **English** or **Hinglish**, and an alert method (In-app, Email,
   Telegram — Email/Telegram need credentials saved first).
2. **Draft** — Gemini returns a structured JSON storyboard (scenes with badge, headline,
   narration, caption, visual cue, duration). Pillow paints every scene and FFmpeg encodes
   a real H.264 1080×1920 MP4. The project page polls while it works and plays the draft.
3. **Notifications** — when a draft or final package is ready, RePlace always records an
   in-app notification (bell in the top bar) and additionally sends Email (SMTP) and/or
   Telegram (Bot API) if you selected that method.
4. **Render changes** — write feedback ("make scene 2 warmer, shorten the hook…") and
   Gemini revises the storyboard → v2, v3, … Older versions stay available via the
   version chips.
5. **Final approve & package** — Gemini produces `seo_title`, `caption`, `description`,
   `tags` and `thumbnail_headline`; Pillow draws a 1080×1350 (4:5) thumbnail with the
   headline inside Instagram's grid safe zone; files are saved under
   `videos/<skill_id>/<project_slug>/`; one row is appended to
   `videos/content_tracker.xlsx`.
6. **Download & copy** — one-tap copy buttons for each SEO field, plus downloads for
   the `.mp4`, thumbnail `.png`, and `.xlsx` tracker (also on the **Tracker** page).

### Alerts

- **In-app** is always recorded for every user.
- **Email (SMTP)** — configure host, port, SSL/StartTLS/None, username, password
  (app password recommended), from and to addresses in **Connections → Alerts**.
- **Telegram** — create a bot with @BotFather, message it once, then save the bot token
  and your numeric chat ID (or `@channelname`) in **Connections → Alerts**.
- Use **Send test** to verify a channel.

## 5. Smart topic-to-channel schedule

On **Schedule**, map each video style to a connected account:

| Video style | Platform | Eligible connection |
| --- | --- | --- |
| `crimson-editorial-reel` | YouTube Shorts | Connected YouTube channel |
| `crime-doc-dossier-editor` | YouTube Shorts | Connected YouTube channel |
| `unable-tech-dev-reel` | YouTube Shorts | Connected YouTube channel |
| `overthinking-whatif-reel` | YouTube Shorts | Connected YouTube channel |
| any style | Instagram Reels | Connected IG Business/Creator account (needs `PUBLIC_MEDIA_BASE_URL`) |

Each mapping holds up to six local publish times (`HH:MM`, 24-hour, your computer's
local timezone). When you approve & package a project in a mapped style, RePlace queues
one upload for the next occurrence of each mapped time.

The scheduler is **local**: a background thread ticks every 10 seconds and only runs
while RePlace (and your PC) is on. If a publish time passed while the computer was off
or asleep, the overdue job is picked up automatically the next time RePlace starts.
Uploads interrupted by a shutdown are re-queued at startup. Failed retryable uploads
(rate limits, network errors, 5xx) retry up to 3 attempts with a 10-minute back-off;
permanent failures are marked failed with the reason and can be manually retried from
the queue table.

## 6. Bundled video skills

Skills are folders under `skills/`. Each has `config.json`, `SKILL.md` and `preview.png`
(1080×1350 cover art shown in Choose Video Type). Skills are loaded dynamically at
request time — no build step.

| Folder / id | Name | Scenes | Duration | Look |
| --- | --- | --- | --- | --- |
| `crimson-editorial-reel` | Crimson Editorial Reel | 4–6 | 18–30 s | Cream/crimson/gold magazine motion cards, serif cover lines, ghost numerals |
| `crime-doc-dossier-editor` | Crime Doc Dossier | 5–7 | 22–36 s | Vintage case-file, typewriter type, stamps, evidence tags, clippings |
| `unable-tech-dev-reel` | Unable Tech Dev Reel | 9 (exactly) | 24–36 s | Neo-brutalist dev explainer, terminal cards, hard shadows, Anton headlines |
| `overthinking-whatif-reel` | Overthinking What-If Reel | 5–7 | 20–32 s | “Day X of Overthinking” — 2D character spinning in a cozy 3D-feel room |

All bundled skills render vertical 9:16 (1080×1920) at 30 fps H.264.

### Adding your own skill

1. Create `skills/<your-skill-id>/` — the folder name must equal the `id` field
   (lowercase `a-z`, `0-9`, `-`, 2–49 chars).
2. Add `config.json` with at least:

```json
{
  "id": "your-skill-id",
  "name": "Your Style Name",
  "tagline": "One-line promise shown on the card.",
  "description": "2–3 sentences on the look and best topics.",
  "aspect_ratio": "9:16",
  "resolution": [1080, 1920],
  "duration_range_seconds": [18, 30],
  "scene_count_range": [4, 6],
  "accent_color": "#DC2626",
  "preview_image": "preview.png",
  "sample_cues": ["Example hook", "Second cue", "Third cue", "Fourth cue"],
  "preview_headline": "Cover line for the preview render",
  "gemini_system_prompt": "Your editorial persona, structure and pacing rules for Gemini."
}
```

3. Add `preview.png` (4:5 recommended; a fallback render is generated from
   `preview_headline` if the file is missing) and a human-readable `SKILL.md`.
4. Refresh the browser. Invalid configs are skipped with a warning and never crash the
   app. New styles use the Crimson Editorial renderer unless you add a renderer in
   `apps/server/server/renderer.py`.

> The Gemini system prompt stays on the server: `/api/skills` never returns it.

## 7. Repository layout

```
fashion-auto/
├─ apps/
│  ├─ server/
│  │  ├─ main.py                 ASGI entry (uvicorn main:app)
│  │  ├─ assets/fonts/           Fonts used by the Pillow renderer
│  │  └─ server/                 FastAPI app modules (api, auth, crypto, ...)
│  └─ web/
│     ├─ index.html              Landing + studio shell (no inline scripts/styles)
│     ├─ css/theme.css           Editorial Cream & Crimson design system
│     ├─ js/{api,ui,auth,app}.js Vanilla JS SPA (no build step)
│     └─ assets/                 Fonts + favicon
├─ skills/<id>/{config.json,SKILL.md,preview.png}
├─ scripts/
│  ├─ start.sh / start.bat       One-command local start (venv, deps, .env, browser)
│  └─ verify_security.py         30-check security verification (isolated sandbox)
├─ docs/                         PRD, architecture, technical requirements, audit
├─ data/                         Runtime SQLite DB + master key (git-ignored)
├─ videos/                       Rendered drafts, thumbnails, tracker xlsx (git-ignored)
├─ requirements.txt
├─ .env.example
└─ README.md
```

Runtime directories are created automatically and git-ignored:

- `data/replace.db` — SQLite (WAL mode)
- `data/.master.key` — 32-byte AES-256-GCM master key (mode `0600` on POSIX)
- `videos/<skill_id>/<slug>-<id>/draft_vN.mp4`, `thumbnail.png`
- `videos/content_tracker.xlsx`

**Back up `data/.master.key` together with `data/replace.db`.** Losing the key makes
every stored Gemini key, OAuth token, SMTP password and Telegram token unrecoverable
(you would simply reconnect them).

## 8. Security verification

Run the built-in audit suite from the repo root:

```bash
python scripts/verify_security.py
```

It runs in a temporary sandbox (`REPLACE_DATA_DIR`, `REPLACE_VIDEOS_DIR`, scheduler
disabled) and never touches your real database. It performs 30 checks across:

- zero purple/indigo/violet tokens in the UI, skills and renderer
- no inline scripts, inline styles or inline event handlers (strict CSP compatibility)
- no demo/fake/bypass routes and zero rows in a fresh database
- AES-256-GCM round-trip plus tamper, wrong-key and garbage rejection
- master key hygiene (0600, inside `data/`, git-ignored, no HTTP route)
- PKCE `S256` challenge, exact scopes, hashed single-use OAuth state (replay/expiry/provider binding)
- SSRF guard (HTTPS public port 443 only), path traversal guard, Excel formula-injection guard
- per-IP rate limiting with `Retry-After`
- live HTTP surface with TestClient: CSP and security headers, 401 enforcement, docs disabled,
  secret non-exposure, encrypted tokens, CSRF + Origin enforcement, cross-user 404 isolation, logout

See `docs/SECURITY_AUDIT.md` for the full control-by-control audit.

## 9. Manual run & environment variables

```bash
python -m uvicorn main:app --app-dir apps/server --host 127.0.0.1 --port 8000
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_BASE_URL` | `http://127.0.0.1:8000` | Origin used for OAuth redirects and Origin allow-list |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | empty | Google OAuth web client (login + YouTube) |
| `META_APP_ID` / `META_APP_SECRET` | empty | Meta app (Instagram Graph connector) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Preferred Gemini text model for each user's own key; if it is retired or has zero quota for that key, RePlace auto-selects and stores a working current model |
| `GEMINI_API_BASE` | Google v1beta URL | Override only for a compatible proxy |
| `YOUTUBE_PRIVACY` | `private` | Default privacy for YouTube uploads (`private`/`unlisted`/`public`) |
| `PUBLIC_MEDIA_BASE_URL` | empty | Public HTTPS base serving `videos/` for Instagram auto-publishing |
| `COOKIE_SECURE` | `0` | Set `1` when served behind HTTPS |
| `REPLACE_PORT` | `8000` | Local port used by the start scripts |
| `REPLACE_DATA_DIR` / `REPLACE_VIDEOS_DIR` | `data/`, `videos/` | Override runtime folders (tests) |
| `REPLACE_DISABLE_SCHEDULER` | unset | Set `1` to disable the scheduler thread (tests) |

## 10. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `redirect_uri_mismatch` from Google | Add the exact redirect URIs from `.env.example` to the Google OAuth client. |
| "Google OAuth isn't configured" | Add `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` to `.env` and restart. |
| Gemini says the key is rejected | Create a fresh key at `https://aistudio.google.com/apikey`; ensure the Generative Language API is available for your key. |
| "Gemini API free tier is not available for this account or Google Cloud project" | Google restricts free-tier inference for some accounts/projects (commonly Google Workspace / Workspace for Education accounts, or projects not eligible for the free tier). Either set up billing on the project in AI Studio (**Billing → Set up billing**, paid tier, prepay minimum applies), or create a key under a different Google account/project that has free-tier access and connect that key in RePlace. |
| "RePlace stopped before this run finished" | The server was closed or restarted mid-run. Interrupted runs are marked failed on startup — open the project and press **Retry draft generation**. |
| "The Gemini model … is not available" | Google retires models over time (for example `gemini-2.5-flash` returns 404 for keys created after its retirement). RePlace now verifies with a live probe, auto-selects a working current model from the key's own `models.list`, and stores it; if every candidate fails, set `GEMINI_MODEL` in `.env` to a current text model such as `gemini-3.5-flash-lite` and restart. |
| `content_tracker.xlsx is open` | Close the workbook in Excel/LibreOffice and approve again. |
| "Could not send the email" | Check SMTP host/port/TLS mode; Gmail needs an App Password and 2FA. |
| Instagram "needs a Business/Creator account" | Convert the IG account to Professional and link it to a Facebook Page, or use Copy-Paste & Save. |
| Port 8000 already in use | Stop the other process or set `REPLACE_PORT=8010` and `APP_BASE_URL=http://127.0.0.1:8010`. |
| Want a clean slate | Stop the server and delete `data/` and `videos/` (this removes all accounts, keys and renders). |

## 11. Scope & honest limits

- Local-first single-machine app: scheduler and publishing only run while RePlace is
  running on this PC. It is not a hosted multi-tenant service.
- Instagram automated publishing requires a public HTTPS URL for the video (Meta's API
  requirement). Without it, RePlace guides you to Copy-Paste & Save.
- YouTube uploads use the Data API v3 resumable upload; quota and privacy/audit limits
  are controlled by Google.
- No audio is rendered by the bundled skills — they are silent motion-card reels with
  captions, designed to be paired with trending audio inside the platform's editor.
- The app ships with no demo data, no fake accounts and no login bypass.

More detail: [`docs/PRD.md`](docs/PRD.md), [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md),
[`docs/TECHNICAL_REQUIREMENTS.md`](docs/TECHNICAL_REQUIREMENTS.md),
[`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md).
