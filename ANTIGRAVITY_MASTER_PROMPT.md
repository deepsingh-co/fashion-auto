# Google Antigravity — Master Build Prompt for RePlace v2.0

Copy and paste everything below this line directly into **Google Antigravity** inside the `C:\Users\ANURUDH\fashion-auto` workspace.

---

You are building **RePlace v2.0** from scratch inside this repository (`https://github.com/deepsingh-co/fashion-auto`), a local-first AI video studio and creator skills hub with an exportable public landing page.

**Mandatory Brand Tagline:** `"Everything can be replaced, but not RePlace."`

### 1. First — Read the Grounded Specs in This Repo
Before writing code, read all four files already prepared in this repository and follow them strictly:
- `docs/PRD.md` (Product Requirements, UX flows, and design tokens)
- `docs/TRD.md` (System Architecture, FastAPI routes, security guardrails, and directory structure)
- `docs/PROJECT_SPEC.md` (Verified URLs, API endpoints, existing 8 `skills/` folders, and QA checklist)
- `setup.ps1` (1-command Windows installer & browser auto-launcher)

Do **NOT** delete `.git/`, `.env`, `.venv/`, `videos/`, or the 8 existing skill folders inside `skills/`.

### 2. Locked Visual Design System (Editorial Cream & Crimson)
- Background: `#FAF7F2` (Warm Cream)
- Cards: `#FFFFFF` with `1.5px–2px solid #18181B` charcoal borders and editorial offset shadows (`4px 4px 0px #18181B`)
- Primary Buttons & Active Accents: `#DC2626` (Crimson Red)
- Secondary Badges / Fork CTA: `#D97706` (Warm Amber) / `#FEF3C7`
- Success / Ready Indicator: `#16A34A`
- Font: `Inter` sans-serif + `ui-monospace` for prompts and CLI commands.
- **STRICT RULE:** Zero purple or neon gradients anywhere in the UI.

### 3. Build All 5 Core Modules End-to-End

#### Module A — FastAPI Local Backend (`apps/api/`)
Create `requirements.txt` (`fastapi`, `uvicorn[standard]`, `httpx`, `python-dotenv`, `pydantic`, `edge-tts`, `mpt` — strictly the official **`mpt`** package, NEVER the third-party `MoneyPrinterTurbo` pip package) and implement:
1. **`GET /api/health`**: Checks Python version, `mpt` installation, `ffmpeg` binary, Ollama availability, and local `skills/` count so the frontend auto-detects `Local Engine Ready ✓`.
2. **`GET /api/skills` & `POST /api/skills/import`**: Automatically scans all folders in `skills/` (starting with the 8 preserved folders: `ast-ai-documentary`, `ast-cartoon-videos`, `crime-doc-dossier-editor`, `crimson-editorial-reel`, `meanwhile-mayank`, `overthinking-whatif-reel`, `paise-decode-skill-ast`, `unable-tech-dev-reel`) and merges them with the 8 additional showcase skill blueprints (`water-2d-animation`, `minecraft-voxel-lyric`, `stitched-felt-story`, `kaagaz-safety-thriller`, `kinetic-paper-office`, `yt-unlocked-hybrid`, `interactive-whiteboard`, `cream-gold-explainer`) to render a full 16-skill hub. `POST /api/skills/import` safely writes imported `SKILL.md` files into `skills/<safe-slug>/SKILL.md`.
3. **`GET /api/explore/meta`, `/api/explore/search`, `/api/explore/item/{slug}`**: Proxies the public HTTP API at `https://claudeskills.info/api/v1/meta`, `https://claudeskills.info/api/v1/search`, and `https://claudeskills.info/api/v1/items/{slug}` (42,828+ skills across 61+ categories) with 1-hour caching, strips affiliate/ad fields, and falls back gracefully to `data/explore_cache.json` when offline.
4. **`POST /api/studio/generate`, `GET /api/studio/jobs/{job_id}`, `POST /api/studio/jobs/{job_id}/regenerate`**:
   - **No chatbot.** Clean direct pipeline powered by BYOK LLM (`Gemini`, `Claude`, `Grok`, `OpenAI`, `DeepSeek`, or free local `Ollama`) + free `Pexels` / `Pixabay` stock footage + free `Edge TTS` + `bgm/royalty-free/` (disable uncleared default BGM) + official `mpt` / `FFmpeg` rendering to `9:16`, `16:9`, or `1:1` MP4s saved in `videos/`.
   - Supports **Batch Queue** (multiple topics queued sequentially) and **Edit Script & Re-render**.
5. **`GET /api/gallery`, `DELETE /api/gallery/{filename}`, `GET /api/settings`, `POST /api/settings`, `GET /api/settings/fork-sync`**:
   - Reads/writes `.env` securely using an explicit allowlist of keys (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `OLLAMA_BASE_URL`, `PEXELS_API_KEY`, `PIXABAY_API_KEY`, `ELEVENLABS_API_KEY`, `DISCORD_INVITE_URL`, `GITHUB_REPO_URL`). Never returns plaintext secret values to the browser.
   - Enforces path traversal protection on all file reads/writes and SSRF allowlisting (`claudeskills.info`, `raw.githubusercontent.com`, `api.github.com`, `api.pexels.com`, `pixabay.com`).

#### Module B — Frontend SPA (`apps/web/`)
Build a crisp, responsive multi-tab UI served by FastAPI at `http://localhost:3000`:
- **Top Navbar:** RePlace `R` logo | `16 Skills Hub` | `Auto Video Studio` | `Explore 42K+ Skills` | `Gallery` (live count badge) | `Settings` | Amber **Fork Repo** button (`https://github.com/deepsingh-co/fashion-auto`) | **Discord** button.
- **Tab 1 — 16 Skills Hub:**
  - Animated 5-step **How to Use** header (`1. Choose Skill → 2. Copy Prompt 1 → 3. Open Gemini App → 4. Copy Prompt 2 → 5. Generate Video`) with Pause/Play and clickable steps.
  - **Creator Option Filter Bar** (`All 16`, `2D Animation`, `Documentary`, `3D & Voxel`, `Dev Reels`, `Faceless`, `Shorts`) + search + **Scroll View / Grid View** toggle.
  - Smooth horizontal auto-scrolling marquee of 16 skill boxes (pauses on hover).
  - Clicking any skill opens the **Skill Detail Modal** containing:
    - Crimson **Open Skill Link** button pointing to that skill's folder inside `GITHUB_REPO_URL` (`skills/<id>`)
    - Live **Your Video Topic** input that updates Prompt 2 in real time
    - Copyable **Prompt 1 (Master Skill)** and **Prompt 2 (Topic + Reference Media)**
    - Bundled reference media tags
    - 4-stage visual **How This Skill Works** diagram (`Topic Input → Reference Images/Scenes → Voiceover & SFX → 1080p Render`)
- **Tab 2 — Auto Video Studio (No Chatbot):**
  - Top live status bar that polls `/api/health`; if `mpt` or `ffmpeg` is missing, shows the 1-command PowerShell setup banner (`.\setup.ps1`) with Copy button; once detected, shows green **`Local Engine Ready ✓`**.
  - Left panel: Topic input + **+ Add to Batch Queue**, BYOK AI provider selector (`Gemini`, `Claude`, `Grok`, `OpenAI`, `DeepSeek`, `Ollama Free`), Stock Footage (`Pexels Free`, `Pixabay Free`), Voice (`Edge TTS Free`, `VoiceStudio Local`, `ElevenLabs`), Format (`9:16`, `16:9`, `1:1`), Subtitles, Royalty-Free BGM dropdown, and crimson **Generate Video Now** button.
  - Right panel: Live 5-step pipeline tracker (`1. Script → 2. Clips → 3. Voice → 4. Subs/BGM → 5. Render MP4`), embedded HTML5 `<video>` player for finished MP4s, **Edit Script & Re-render** toggle, **Download MP4**, and **Safe-Rate Auto-Post** modal with cooldown protection.
- **Tab 3 — Explore 42K+ Skills:**
  - Search bar, 61-category pills, sort toggle (`Most Starred` / `Most Installed`), clean skill cards styled in Editorial Cream & Crimson, inline `SKILL.md` preview modal, **Copy as Gemini Prompt**, and **Save to Local `skills/`** button (keeping users 100% inside RePlace).
- **Tab 4 — Gallery:** Play, download, or delete rendered MP4s from `videos/` and view imported community skills.
- **Tab 5 — Settings:** Configure local `.env` API keys (masked), set `DISCORD_INVITE_URL`, copy `.\setup.ps1`, and run **Fork Sync Check**.

#### Module C — Exportable Public Landing Page (`scripts/export_landing.py` → `landing/index.html`)
Write `scripts/export_landing.py` so running `python scripts/export_landing.py` generates a single standalone static `landing/index.html` (deployable free to GitHub Pages or Vercel) featuring the **RePlace Landing Page + Animated How-To Header + Creator Option Bar + 16-Skill Scroll Grid + GitHub Skill Links & Master Prompts + Fork & Discord Buttons + 1-Command Local Studio Setup Modal**.

#### Module D — Cross-Platform Setup (`setup.ps1` & `setup.sh`)
Verify `setup.ps1` (already created) works cleanly on Windows and add a matching `setup.sh` for macOS/Linux.

### 4. Verification Before Finishing
After building all files:
1. Run `python -m py_compile` across all Python files in `apps/api/` and `scripts/`.
2. Start `uvicorn apps.api.main:app --port 3000` and verify `GET /api/health`, `GET /api/skills`, and `GET /api/explore/search?q=frontend` return HTTP 200.
3. Run `python scripts/export_landing.py` and confirm `landing/index.html` is generated cleanly.
4. Confirm zero plaintext secrets appear in any frontend file or API response, and summarize every created file and test result.
