# RePlace — Local-First AI Video Studio & Skills Hub

> **"Everything can be replaced, but not RePlace."**

RePlace is a free, open-source, local-first AI video studio and creator skills hub that runs directly on your PC with **zero cloud hosting fees**.

## Recommended: Fork This Repo First
Click **Fork** on [`deepsingh-co/fashion-auto`](https://github.com/deepsingh-co/fashion-auto) before cloning so whenever new creator video skills or master prompts are pushed, you can pull them straight into your local RePlace with one click.

## 1-Command Local Install (Windows PowerShell)
Copy this repo URL to your AI coding agent — or run directly in PowerShell:

```powershell
git clone https://github.com/deepsingh-co/fashion-auto.git
cd fashion-auto
.\setup.ps1
```

`setup.ps1` automatically verifies Python 3.11 & FFmpeg, installs the official `mpt` engine (`pip install mpt`), starts RePlace locally, and opens `http://localhost:3000` in your browser.

## What's Inside RePlace
- **16 Skills Hub:** Animated 5-step **How to Use** guide, Creator Option Bar, scrolling showcase of 16 video styles, direct GitHub skill links, live topic-injected Master Prompts (Step 1 & Step 2) for Gemini App, and 4-stage visual workflows.
- **Direct Auto Video Studio (No Chatbot):** Bring Your Own Key (**Gemini, Claude, Grok, OpenAI, DeepSeek, or 100% free local Ollama**) + free **Pexels/Pixabay** footage + free **Edge TTS** + royalty-free BGM folder + batch queue + live 5-step MP4 render pipeline.
- **Explore 42,828+ Skills:** Native in-app catalog powered by the public [`claudeskills.info`](https://claudeskills.info/) HTTP API — search, preview `SKILL.md`, copy prompts, or import directly into your local `skills/` folder without ever leaving RePlace.
- **Exportable Public Landing Page:** Run `python scripts/export_landing.py` to build a static `landing/index.html` ready for GitHub Pages or Vercel.

## Documentation & Build Specs
- [Product Requirements Document (`docs/PRD.md`)](docs/PRD.md)
- [Technical Requirements Document (`docs/TRD.md`)](docs/TRD.md)
- [Project Specification & Verified Links (`docs/PROJECT_SPEC.md`)](docs/PROJECT_SPEC.md)
- [Google Antigravity Master Build Prompt (`ANTIGRAVITY_MASTER_PROMPT.md`)](ANTIGRAVITY_MASTER_PROMPT.md)
