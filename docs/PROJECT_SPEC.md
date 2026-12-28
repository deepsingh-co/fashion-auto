# RePlace — Project Specification, Verified Links & Requirements

## 1. Verified External Links & Endpoints
All external dependencies and URLs verified for RePlace v2.0:

| Component | Verified URL / Command | Notes |
|---|---|---|
| **RePlace GitHub Repo** | `https://github.com/deepsingh-co/fashion-auto` | Primary repo for Fork button, Skill links, and `setup.ps1` |
| **Explore 42,828+ Skills API (Meta)** | `https://claudeskills.info/api/v1/meta` | Public JSON, no API key, 61+ categories, 51,921 total items |
| **Explore Skills Search API** | `https://claudeskills.info/api/v1/search?q=&category=&sort=&limit=&offset=` | Supports `sort=installs` or `sort=stars` |
| **Explore Single Skill API** | `https://claudeskills.info/api/v1/items/{slug}` | Returns repo metadata, GitHub link, and raw `SKILL.md` path |
| **Explore Agent Docs** | `https://claudeskills.info/llms.txt` | Official HTTP API reference |
| **Auto Video Engine (MIT)** | `https://github.com/harry0703/MoneyPrinterTurbo` | Official pip package is **`mpt`** (`pip install mpt`); do NOT install third-party `MoneyPrinterTurbo` pip package |
| **Free Stock Footage (Pexels)** | `https://www.pexels.com/api/` | Free API key for HD vertical & horizontal clips |
| **Free Stock Footage (Pixabay)** | `https://pixabay.com/api/docs/` | Free API key fallback |
| **Free Local LLM (Ollama)** | `https://ollama.com/` | Optional 100% offline free AI script generation |
| **Free Voiceover (Edge TTS)** | `edge-tts` Python package | Default free voiceover engine (no API key required) |
| **Discord Community** | Configured via `DISCORD_INVITE_URL` in `.env` | Editable in RePlace Settings tab |

---

## 2. Existing Local Skills Inventory (`skills/`)
The following **8 skill folders** are already preserved inside `C:\Users\ANURUDH\fashion-auto\skills\` and must be auto-loaded first by RePlace:
1. `ast-ai-documentary`
2. `ast-cartoon-videos`
3. `crime-doc-dossier-editor`
4. `crimson-editorial-reel`
5. `meanwhile-mayank`
6. `overthinking-whatif-reel`
7. `paise-decode-skill-ast`
8. `unable-tech-dev-reel`

**8 Additional Showcase Slots (to complete the 16-Skill Scrolling Hub):**
9. `water-2d-animation` (Deep-Sea 2D Documentary)
10. `minecraft-voxel-lyric` (3D Voxel Mohalla Music Reel)
11. `stitched-felt-story` (3D Crafted Felt Puppet Story)
12. `kaagaz-safety-thriller` (Real-Life Indian Safety Dilemma)
13. `kinetic-paper-office` (2.5D Office Character-Desk Diorama)
14. `yt-unlocked-hybrid` (Hybrid 2D Character + UI Explainer)
15. `interactive-whiteboard` (60s FigJam AI Tutorial)
16. `cream-gold-explainer` (16:9 YouTube Course Explainer)

*(Every skill card displays its preview image from `skills/<id>/preview.png|jpg` if present, or a clean Editorial Cream & Crimson illustrated fallback card, plus its GitHub URL, live topic-injected Master Prompts 1 & 2, reference media tags, and 4-stage visual workflow.)*

---

## 3. System Requirements
- **OS:** Windows 10/11 (PowerShell 5.1+), macOS 13+, or Ubuntu 22.04+
- **Runtime:** Python 3.11 (`python.org` or `winget install Python.Python.3.11`)
- **Media Engine:** FFmpeg (`winget install Gyan.FFmpeg` or `brew install ffmpeg`)
- **Python Dependencies (`requirements.txt`):**
  - `fastapi>=0.115.0`
  - `uvicorn[standard]>=0.32.0`
  - `httpx>=0.27.0`
  - `python-dotenv>=1.0.1`
  - `pydantic>=2.9.0`
  - `edge-tts>=6.1.12`
  - `mpt` (official MoneyPrinterTurbo package)

---

## 4. End-to-End Acceptance & QA Checklist
Before declaring the build complete, verify all 8 checks pass:
1. **1-Click Launch:** Running `.\setup.ps1` installs dependencies, starts FastAPI on `http://localhost:3000`, and automatically opens the default browser.
2. **Editorial Cream & Crimson UI:** `#FAF7F2` background, `#FFFFFF` cards, `#DC2626` crimson buttons, `#D97706` amber badges, `#18181B` ink, zero purple gradients.
3. **Animated How-To & 16 Skills:** Header animates through Steps 1–5; scrolling marquee pauses on hover and toggles cleanly to Grid View; clicking any skill opens GitHub URL + live-updating Prompt 1 & Prompt 2 + 4-stage workflow.
4. **No Chatbot in Studio:** Studio is a clean 1-screen form with 1-Command Setup auto-detect, BYOK provider selector (`Gemini`, `Claude`, `Grok`, `OpenAI`, `DeepSeek`, `Ollama`), Batch Queue, 5-step live progress tracker, and Edit Script & Re-render.
5. **Real Local MP4 Render:** Submitting a topic with a valid LLM key (or Ollama) + Pexels key generates a real playable MP4 inside `videos/` and lists it in Gallery.
6. **Explore 42K+ Proxy:** `/api/explore/search` returns live skills from `claudeskills.info` (or falls back cleanly to `data/explore_cache.json` offline), opens inline `SKILL.md`, copies Gemini prompt, and saves directly into `skills/`.
7. **Security:** `.env` keys are never exposed in plaintext in any API response; path traversal attempts on `/api/skills` or `/api/gallery` return HTTP 400.
8. **Exportable Landing Page:** Running `python scripts/export_landing.py` generates a self-contained `landing/index.html` ready for GitHub Pages or Vercel.
