# RePlace — Product Requirements Document (PRD v2.0)

**Product Name:** RePlace  
**Brand Tagline (Mandatory across UI & generated videos):** *"Everything can be replaced, but not RePlace."*  
**Repository:** `https://github.com/deepsingh-co/fashion-auto`  
**Model:** Local-First Open-Source Web App (`localhost`) + Exportable Public Landing Page (GitHub Pages / Vercel)  

---

## 1. Product Vision & Goals
RePlace is a local-first AI video studio and creator skills hub that runs on a user's PC with **zero cloud hosting cost**. Anyone can fork the GitHub repository, run **one command** (`.\setup.ps1`), and immediately open RePlace in their browser.

RePlace unites **two complementary video creation workflows** under one clean interface (with **no chatbot clutter**):
1. **16 Skills Hub + Explore 42,828+ Skills:** Curated high-craft animated video styles (Water 2D Animation, Crime Dossier, Minecraft Voxel Lyric, Stitched Felt Story, Dev Reels, etc.) using a 2-step **Gemini App Master Prompt** workflow plus a native in-app catalog of 42,828+ community skills.
2. **Direct Auto Video Studio (BYOK + Local MIT Engine):** One-screen faceless and batch MP4 generator powered by the user's own AI API key (**Gemini, Claude, Grok, OpenAI, DeepSeek, or free local Ollama**) paired with **official `mpt` (MoneyPrinterTurbo MIT)**, free **Pexels/Pixabay** stock footage, free **Edge TTS**, synced subtitles, and royalty-free BGM.

---

## 2. Locked Brand & Design System
- **Theme:** Editorial Cream & Crimson (strictly **no purple or neon gradients**).
- **Color Tokens:**
  - Background Canvas: `#FAF7F2` (Warm Editorial Cream)
  - Card Surfaces: `#FFFFFF` (Crisp White)
  - Primary Ink & Borders: `#18181B` (Charcoal Ink, `1.5px–2px` borders, subtle hard editorial offset shadows `4px 4px 0px #18181B`)
  - Primary Action Accent: `#DC2626` (Crimson Red)
  - Secondary Highlight / Badges: `#D97706` (Warm Amber) & `#FEF3C7` (Soft Amber Fill)
  - Success / Ready State: `#16A34A` (Green)
- **Typography:** `Inter` sans-serif, bold/black editorial headings (`font-weight: 800–900`), clean mono (`ui-monospace`) for prompts, repo links, and CLI commands.
- **Responsiveness:** Desktop, tablet, and narrow/mobile widths cleanly supported with 1-line top nav and mobile drawer.

---

## 3. Core Features & User Flows

### 3.1 Top Navigation & Ecosystem Bar
- **Left:** RePlace red-square `R` logo + brand title.
- **Center Tabs:** `16 Skills Hub` | `Auto Video Studio` | `Explore 42K+ Skills` | `Gallery` (with live item count badge) | `Settings`.
- **Right Actions:**
  - **Fork Repo (Amber Pill):** Recommends forking `https://github.com/deepsingh-co/fashion-auto` so any new skills pushed by the creator sync automatically to the user's local copy.
  - **Discord Community Button:** Opens the Discord invite modal (`DISCORD_INVITE_URL` from `.env` / Settings) so creators can connect and share their custom `skills/` folders.

### 3.2 Landing Page & 16 Skills Hub (Default View)
- **Animated "How to Use" Header Section:**
  - Interactive 5-step animated walkthrough bar (auto-cycles with Pause/Play toggle + clickable steps):
    1. **Choose Skill** — Pick from the 16 visual skill boxes.
    2. **Copy Prompt 1** — Copy the full Master Skill prompt.
    3. **Open Gemini App** — Paste Prompt 1 so Gemini loads the skill rules.
    4. **Copy Prompt 2** — Return to RePlace, enter your topic, copy Prompt 2 with reference media, and paste it in Gemini.
    5. **Generate Video** — Generate storyboard, voiceover, and 1080p video (or switch to Auto Video Studio for 1-click MP4s).
- **Creator Option Filter Bar:** Quick category pills (`All 16`, `2D Animation`, `Documentary`, `3D & Voxel`, `Dev Reels`, `Faceless`, `Shorts`) + live keyword search + **Scroll View / Grid View** toggle.
- **Scrolling Animated Skill Grid (16 Boxes):**
  - Smooth horizontal auto-scrolling marquee of 16 skill cards (pauses on hover + manual Pause/Resume button), loading thumbnails from `skills/<skill-id>/preview.*` or clean editorial fallback artwork.
  - Automatically detects and loads all folders inside local `skills/` (starting with the 8 existing folders plus 8 curated blueprint slots to reach 16).
- **Skill Detail Modal (on clicking any skill, e.g., Water 2D Animation):**
  1. **One-Click Skill Link Button:** Direct link to that skill's folder inside the configured `GITHUB_REPO_URL` (`skills/<skill-id>`) plus one-click copy.
  2. **Live Topic Customizer:** Text input that dynamically injects the user's topic into Prompt 2 in real time.
  3. **Master Prompt 1 (Skill Setup)** + **Prompt 2 (Topic + Reference Images & Videos):** Full self-contained prompts with 1-click copy buttons and toast confirmation.
  4. **Included Reference Media Pack:** Visual badges/thumbnails of reference images and clips bundled in that skill folder.
  5. **Visual "How This Skill Works" Flow:** 4-stage visual overview directly below the prompts (`Topic Input → Reference Images/Scenes → Voiceover & SFX → Final 1080p Render`).

### 3.3 Auto Video Studio (No Chatbot — Direct 1-Screen Form)
- **Step 1 — 1-Command Setup & Live Auto-Detect:**
  - If the local `mpt` / FFmpeg engine is not yet detected, displays a clean copy-paste PowerShell setup card (`.\setup.ps1`) that installs Python 3.11, official `mpt`, and FFmpeg.
  - Pings `/api/health` every 2 seconds and automatically switches to green **`Local Engine Ready ✓`** once running.
- **Step 2 — Connect Any API Key (BYOK Panel):**
  - Provider selector pills: **Gemini**, **Claude**, **Grok**, **OpenAI**, **DeepSeek**, or **Ollama (100% Free Local)**.
  - Free **Pexels / Pixabay** stock footage API key field.
  - **Voiceover:** Defaults to **Edge TTS (Free, no key required)**, with optional ElevenLabs or local VoiceStudio (`http://localhost:3900`).
  - All keys stored strictly locally in `.env` — never transmitted to third-party servers.
- **Step 3 — Direct Video Generation & Batch Queue:**
  - Single-screen form: Topic textarea + **+ Add to Batch Queue** (queue multiple topics) + Format (`9:16`, `16:9`, `1:1`) + Subtitle style (`Bold Karaoke`, `Clean Capsule`, `Off`) + Background Music (strictly reads from local `bgm/royalty-free/` folder — uncleared default tracks disabled).
  - Big crimson **Generate Video Now** button → live 5-step pipeline tracker (`1. Script → 2. Stock Clips → 3. Voiceover → 4. Subtitles & BGM → 5. Render MP4`).
  - **Edit Script & Re-render** drawer (replaces any need for a chatbot).
  - Finished MP4 plays directly in the in-app preview player, auto-saves to `videos/` and the **Gallery** tab, and offers **Download MP4** + **Safe-Rate Auto-Post** (staggered cooldown protection for YouTube Shorts / Instagram Reels / TikTok).

### 3.4 Explore More — 42,828+ Skills Directory (Inside RePlace)
- Native tab inside RePlace (users **never leave RePlace** and never see third-party ads or iframes).
- Powered by RePlace's local backend proxy to `claudeskills.info` public API (`meta`, `search`, `items/{slug}`), indexing **42,828+ skills** across **61+ categories**.
- Includes keyword search, category filter pills, sort by **Stars** or **Installs**, inline `SKILL.md` preview modal, **Copy as Gemini Prompt**, and **Save to Local `skills/` Folder** (downloads the skill's `SKILL.md` directly into local `skills/`).
- Includes a local fallback cache (`data/explore_cache.json`) so Explore More loads instantly even offline.

### 3.5 Exportable Public Landing Page (`landing/`)
- A build script (`scripts/export_landing.py`) exports a standalone static version of the Landing Page (16 Skills Hub + Creator Option Bar + GitHub Skill Links + Master Prompts + Fork & Discord buttons + "Run Local Studio" setup modal) into `landing/index.html` ready for free 1-click deployment on **GitHub Pages** or **Vercel**.
