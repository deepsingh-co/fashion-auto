# RePlace — Technical Requirements Document (TRD v2.0)

## 1. System Architecture Overview
RePlace uses a **Zero-Cloud, Local-First Monorepo Architecture** designed to run cleanly on Windows (primary), macOS, and Linux via a single setup command:

```text
Browser UI (Editorial Cream & Crimson — http://localhost:3000)
   ├── 16 Skills Hub (Reads local skills/ + metadata)
   ├── Auto Video Studio (BYOK + Live 5-step polling, no chatbot)
   ├── Explore 42K+ Skills (Proxied via localhost -> claudeskills.info/api/v1)
   ├── Gallery (Serves rendered MP4s from videos/)
   └── Settings (Local .env key management + Fork Sync check)
            │
            ▼
Local FastAPI Server (Python 3.11 — apps/api/main.py on localhost:3000)
   ├── Static UI Server (apps/web/)
   ├── Skills Loader (scans skills/*/SKILL.md + preview images)
   ├── Explore Proxy + 1-Hour Cache (https://claudeskills.info/api/v1/*)
   ├── Local Secrets Manager (reads/writes .env safely, never leaks keys to frontend)
   └── Video Pipeline Worker (orchestrates official `mpt` + FFmpeg + Edge TTS)
            │
            ▼
Local Render Engine & Storage (User's Hard Drive)
   ├── Official `mpt` (MIT — github.com/harry0703/MoneyPrinterTurbo)
   ├── FFmpeg (local binary for muxing/subtitles/aspect ratios)
   ├── Royalty-Free BGM Folder (`bgm/royalty-free/*.mp3`)
   └── Rendered MP4 Output (`videos/` + SQLite/JSON job tracker)
```

---

## 2. Target Repository Directory Structure
```text
fashion-auto/ (RePlace Repo)
├── setup.ps1                       # 1-command Windows PowerShell installer & launcher
├── setup.sh                        # 1-command macOS/Linux installer & launcher
├── requirements.txt                # FastAPI, uvicorn, httpx, python-dotenv, mpt, edge-tts, etc.
├── README.md                       # GitHub wrapper with Fork badge, 1-click install, Discord link
├── ANTIGRAVITY_MASTER_PROMPT.md    # Complete build prompt for Google Antigravity
├── .env                            # Local user secrets (gitignored — NEVER commit)
├── .env.example                    # Safe template for all supported API keys & links
├── apps/
│   ├── api/
│   │   ├── main.py                 # FastAPI entrypoint, mounts static web UI + API routers
│   │   ├── config.py               # .env loader & safe key masking
│   │   ├── routers/
│   │   │   ├── health.py           # GET /api/health (checks Python, mpt, FFmpeg, Ollama)
│   │   │   ├── skills.py           # GET /api/skills, POST /api/skills/import
│   │   │   ├── explore.py          # Proxy to claudeskills.info/api/v1 + offline cache
│   │   │   ├── studio.py           # POST /api/studio/generate, batch queue, task status, script edit
│   │   │   ├── gallery.py          # List, stream, download, delete rendered MP4s
│   │   │   └── settings.py         # Read masked keys, update .env, check GitHub fork sync
│   │   └── services/
│   │       ├── mpt_runner.py       # Clean wrapper around official `mpt` engine + FFmpeg
│   │       ├── llm_router.py       # Unified BYOK script generator (Gemini/Claude/Grok/OpenAI/DeepSeek/Ollama)
│   │       └── explore_proxy.py    # httpx client with 1-hr TTL cache + data/explore_cache.json fallback
│   └── web/
│       ├── index.html              # Editorial Cream & Crimson SPA (no purple gradients)
│       ├── css/styles.css          # Theme tokens, marquee animation, responsive layout
│       └── js/
│           ├── app.js              # Router, state, toast notifications, modal controllers
│           ├── skills.js           # Animated How-To header, Creator Option Bar, 16-skill marquee/grid
│           ├── studio.js           # 1-command setup auto-detect, BYOK keys, batch queue, 5-step tracker
│           └── explore.js          # 42K+ directory search, category pills, inline SKILL.md drawer
├── bgm/
│   └── royalty-free/               # User's cleared CC0/royalty-free audio tracks (default uncleared BGM disabled)
├── data/
│   └── explore_cache.json          # Pre-cached fallback catalog for offline Explore More browsing
├── docs/
│   ├── PRD.md                      # Product Requirements Document
│   ├── TRD.md                      # Technical Requirements Document
│   └── PROJECT_SPEC.md             # Grounded specs, verified links, and QA acceptance criteria
├── landing/
│   └── index.html                  # Exported static Public Landing Page (GitHub Pages / Vercel ready)
├── scripts/
│   └── export_landing.py           # Builds standalone landing/index.html from apps/web + skills/
├── skills/                         # Local creator skills (8 existing + expandable to 16+ & imported skills)
└── videos/                         # Local rendered MP4 outputs
```

---

## 3. Backend API Contract (`localhost:3000`)

### 3.1 Health & Auto-Detect
- `GET /api/health`
  - Returns: `{ "status": "ok", "python": "3.11.x", "mpt_installed": true, "ffmpeg_installed": true, "ollama_running": false, "skills_count": 8 }`
  - Used by **Start Studio** to auto-flip the setup badge to green **`Local Engine Ready ✓`**.

### 3.2 Local Skills Hub
- `GET /api/skills` — Scans `skills/*/` (reads `SKILL.md` frontmatter, reference media filenames, preview image if present) and merges with RePlace's curated 16-skill showcase metadata.
- `POST /api/skills/import` — Saves a skill selected from **Explore 42K+** (`slug`, `name`, `markdown`, `repo`) directly into `skills/<safe-slug>/SKILL.md`.

### 3.3 Explore 42,828+ Skills Proxy (`claudeskills.info`)
- `GET /api/explore/meta` → Proxies `https://claudeskills.info/api/v1/meta` (1-hour in-memory cache).
- `GET /api/explore/search?q=&category=&sort=stars&limit=24&offset=0` → Proxies `https://claudeskills.info/api/v1/search` with automatic fallback to `data/explore_cache.json`.
- `GET /api/explore/item/{slug:path}` → Proxies `https://claudeskills.info/api/v1/items/{slug}` and fetches raw `SKILL.md` from GitHub if needed.
- Strips any third-party affiliate/ad payloads before returning clean JSON to the RePlace UI.

### 3.4 Auto Video Studio (`mpt` + BYOK)
- `POST /api/studio/generate` — Accepts `{ topic, batch_topics[], llm_provider, footage_source, voice_engine, aspect_ratio, subtitles_mode, bgm_track }`. Returns `{ job_id, queued_count }`.
- `GET /api/studio/jobs/{job_id}` — Returns live 5-step progress (`1_script`, `2_clips`, `3_voice`, `4_subtitles_bgm`, `5_render`), generated script text, percentage, and `video_url` once complete.
- `POST /api/studio/jobs/{job_id}/regenerate` — Accepts edited script text (replacing any chatbot) and re-renders video clips/voice/MP4.
- **Package Requirement:** Install strictly **`mpt`** (`pip install mpt`), NEVER the third-party `MoneyPrinterTurbo` pip package.

### 3.5 Settings & Fork Sync
- `GET /api/settings` — Returns masked key status (`gemini_configured: true`, etc.), `repo_url`, `discord_url`, and `bgm_tracks[]`.
- `POST /api/settings` — Safely updates `.env` keys on disk (restricted to an explicit allowlist of env keys).
- `GET /api/settings/fork-sync` — Checks upstream GitHub repo (`https://github.com/deepsingh-co/fashion-auto`) for new commits/skills and returns update status.

---

## 4. Security, Privacy & Reliability Guardrails
1. **Zero Secret Leakage:** API keys (Gemini, Claude, Grok, OpenAI, DeepSeek, Pexels, Pixabay, ElevenLabs) live exclusively in local `.env` and are never returned in plaintext to the browser or committed to git.
2. **Path Traversal Protection:** Every skill slug, BGM filename, and video filename is sanitized (`^[a-zA-Z0-9._-]+$`) and verified with `Path.resolve().is_relative_to(...)` before reading or writing.
3. **SSRF Protection:** The Explore proxy only allows outbound requests to `https://claudeskills.info` and `https://raw.githubusercontent.com`.
4. **Copyright-Safe BGM:** Uncleared default tracks are disabled; Studio only loads user-supplied or CC0 tracks inside `bgm/royalty-free/`.
5. **Safe-Rate Publishing:** Auto-post defaults to manual **Download MP4 + Metadata Pack**; optional connected posting enforces a configurable cooldown interval (default 4 hours) to prevent platform spam bans.
