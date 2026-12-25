# Paise Decode Skill (paisa-decode-reels)

Make Indian **money / business explainer videos**, "₹10 ki chai mein kitna bachta hai?" style, from a topic, a script
or **your own voice-over**. Works in **Claude (Code tab / Claude Code), Google Antigravity, Gemini CLI, OpenAI Codex (ChatGPT's coding
agent)** and any AI tool that can run commands. **No coding needed: paste one message, type `/paisa-decode-reels`.** **macOS and Windows.** 100 % free and local: no API keys, no credits.

<p align="center"><img src="docs/preview_v3.gif" width="270" alt="v3 look: 3D diorama, 3D character, boards"> <img src="docs/preview.gif" width="270" alt="canvas look"></p>

What you get:
- **true 3D isometric dioramas** (road, moving cars, land plots, a petrol pump that builds up, tilt-shift) and **glossy 3D
  characters** (three.js, free, runs locally); `.glb` models load too
- smooth **dot-free backdrops** (night bokeh with moon, lavender, tabletop) and a cream canvas the camera **glides and whips** across
- a **ruled notebook** with handwriting, ticks and a red ring around the key number; **green-vs-red VS** boards; status pills
- a top-right **money tracker** that ticks ("HAATH MEIN ₹10 → ₹2")
- white **floating cards**, **2.5D mascots and props** that drop and bounce with shadows and **pill labels**
- dark **statement boards** with one yellow keyword, colour boards with **giant count-up numbers**, maths cards, stamps
- **sound effects synced** to every pop, whip, tick and hit, plus a light **music bed**, mixed under your voice
- **9:16** (Shorts / Reels) or **16:9** (YouTube)

Examples: **v3 look (default)** [`examples/zameen_pump_v3/plan.json`](examples/zameen_pump_v3/plan.json) ·
storyboard [`docs/storyboard_v3.jpg`](docs/storyboard_v3.jpg) — older canvas look
[`examples/chai_tapri_30s/plan.json`](examples/chai_tapri_30s/plan.json) · demo
[`docs/demo_30s_no_voice.mp4`](docs/demo_30s_no_voice.mp4) · storyboard [`docs/storyboard_example.jpg`](docs/storyboard_example.jpg)

Every video gets the measured camera rhythm automatically: punches on every number / line that lands, whips between
VS halves, notebook glides, 3D diorama pans (about 20–40 camera moves a minute, like the reference).

> **New here?** Jump to [Install in 3 steps](#install-in-3-steps-no-coding-needed).
>
> **The one rule:** the skill **always shows you a storyboard of real frames first**. It renders only after you
> reply OK. This is enforced in code: `render` refuses unless your approval matches the current plan.

---

## Install in 3 steps (no coding needed)

You only talk to your AI. It does the installing for you and asks before installing anything.

**Step 1. Open an AI app that can work on your computer**

| App | Where to type |
|---|---|
| **Claude** desktop app → **Code** tab, or Claude Code | the chat box |
| **Google Antigravity** | the agent chat |
| **Gemini CLI** | the `gemini` prompt |
| **OpenAI Codex** (ChatGPT's coding agent: app, IDE or CLI) | the chat box |

> Plain chat websites (claude.ai chat, gemini.google.com, chatgpt.com) can't install programs on your computer.
> Use one of the apps above.

**Step 2. Copy this message, paste it in the chat and send it**

```text
Install this skill for me: https://github.com/growithAST/Paise-Decode-Skill-AST
Follow INSTALL_FOR_AI.md in that repo. I am not a developer, so do every step yourself,
explain simply, and ask me before installing any program.
```

The AI checks what your computer already has (git, Python, Node.js, ffmpeg) and asks *"Can I install ___?"* for
anything missing. Reply **yes**. On a Mac it may ask you to paste one command into the Terminal app if a program
needs your Mac password (Homebrew), and on Windows you may see "Allow this app to make changes?": click **Yes**.
It takes about 5–15 minutes the first time.

> The repo is private: if the AI says it can't download it, sign in to GitHub when the login window opens, or download
> the ZIP (green **Code** button → **Download ZIP**), unzip it, and tell the AI where the folder is.

**Step 3. Start a new chat and type**

```text
/paisa-decode-reels
```

That's it. The skill starts and asks you **6 questions** (below). In Codex the command may appear as
`/prompts:paisa-decode-reels`. If your app has no slash commands, type: *Use the paisa-decode-reels skill and start.*

---

## Making a video

### 1. Answer the questions

Type `/paisa-decode-reels` (you can add your idea after it: `/paisa-decode-reels samosa wala kitna kamata hai, 45 s`).
The AI asks **six questions in one message** (skip any, defaults in brackets):
1. **Story**: a topic (it writes the script), your script, or your voice-over file
2. **Language** of the voice-over (Hindi)
3. **Shape**: 9:16, 16:9 or both (9:16)
4. **Length**: 30 / 45 / 60 / 90 s / other (60 s)
5. **Channel name** for the ending line (none)
6. **Prop images**: your own images, or ask it for ChatGPT / Gemini image prompts (optional)

### 2. Script and voice

- Gave a topic? The AI writes a short Hinglish script (hook → money trail → twist → lesson → follow line). Say OK.
- **Record it in your own voice** (phone or mic is fine) and send the file path. The skill **never makes a voice**.
- No voice yet? It can build the video with sound effects + music only, and re-time it later when your recording arrives.

The AI then transcribes your voice locally (`preel.py transcribe`) so every card, number and camera whip lands on
the word you say.

### 3. Props that need a real picture (optional)

Simple things (cards, coins, notes, mascots, people, glasses, charts, signs) are drawn in code. For detailed things
(a petrol pump, a shop, a car, a building) the AI writes **copy-paste prompts for ChatGPT or Gemini**
(`work/prop_prompts.md`). Make the image there, send the file path, and the AI cuts the background out
(`preel.py cutout`) and animates it with a shadow, bounce and label.

### 4. Review the storyboard (always)

The AI builds the video and shows you **`work/storyboard/storyboard.png`**: real frames, one per camera stop, with
time, scene, camera move, props and on-screen text, plus the same as a table (`storyboard.md`).

> "Here is the storyboard of real frames. Reply OK to render the video, or tell me which shot/prop/text to change."

Reply with changes ("make shot 3 faster", "change the yellow word to KHARCHA") as many times as you like.
Want to watch it moving before rendering? Ask for `preel.py preview` (opens a live preview in the browser, no render).

### 5. Render

Reply **OK**. The AI runs `approve` → `render` → `score` and gives you the MP4 path
(`PROJECT/PROJECT_9x16.mp4`, 1080×1920, 30 fps, with sound). The score lines compare it with the measured style
(camera whips per minute, pacing, colours, loudness).

---

## Manual install (for developers)

The same thing the AI does for you in the 3-step install above.

### Manual 1. Install the tools (once per computer)

You need **Python 3.9+**, **Node.js 22+**, **ffmpeg** and **git**.

**macOS** (with [Homebrew](https://brew.sh)):
```bash
brew install python node@22 ffmpeg git
```
**Windows** (PowerShell):
```powershell
winget install Python.Python.3.12 OpenJS.NodeJS Gyan.FFmpeg Git.Git
```
Close and reopen the terminal after installing.

### Manual 2. Download the skill

```bash
git clone https://github.com/growithAST/Paise-Decode-Skill-AST.git
cd Paise-Decode-Skill-AST
```
(Private repo: sign in to GitHub first, or download the ZIP from the green **Code** button and unzip it.)

### Manual 3. Add it to your AI tool

```bash
python install.py
```
This adds the skill to every supported tool at once. Or pick one:

| Your AI tool | Command | Where it goes |
|---|---|---|
| Claude Code (CLI, desktop app, VS Code / JetBrains) | `python install.py claude` | `~/.claude/skills/` |
| Gemini CLI | `python install.py gemini` | `~/.gemini/skills/` |
| Google Antigravity | `python install.py antigravity` | `~/.gemini/config/skills/` |
| OpenAI Codex / ChatGPT coding agent | `python install.py codex` | `~/.codex/skills/` |
| Any other tool with a skills folder | `python install.py --to PATH` | that folder |

On macOS `python` may be called `python3`. On macOS/Linux the skill is **linked**, so `git pull` updates it everywhere;
on Windows it is **copied**, so run `python install.py` again after a `git pull`.

**Tools without a skills folder** (Cursor, OpenCode, Windsurf, …): just open this folder in the tool.
`AGENTS.md`, `GEMINI.md` and `CLAUDE.md` tell the AI to follow `SKILL.md`.

### Manual 4. Check the setup

```bash
python scripts/preel.py setup
```
It prints **READY / MISSING** for each part. If the Python part is missing:
```bash
python scripts/preel.py setup --install          # ~150 MB, one time
python scripts/preel.py setup --install --rembg  # + background removal for your own prop images (~250 MB)
```
Transcription uses `whisper.cpp` if you have it, otherwise it installs `faster-whisper` (downloads a model on first use).
You can also simply ask your AI: *"run the setup check for the paisa-decode-reels skill"*.


## All commands (for you or your AI)

| Command | What it does |
|---|---|
| `python scripts/preel.py setup [--install] [--rembg]` | check / install the tools |
| `python scripts/preel.py init PROJECT [--aspect 9:16\|16:9]` | new project folder with a starter `plan.json` |
| `python scripts/preel.py transcribe PROJECT VOICE [--lang hi\|en\|auto]` | word-level transcript of your voice |
| `python scripts/preel.py prompts PROJECT` | ChatGPT / Gemini prompts for image props |
| `python scripts/preel.py cutout PROJECT IMAGE NAME` | cut a prop image out → `comp/assets/img/NAME.png` |
| `python scripts/preel.py build PROJECT` | plan → animation + sound effects + music + your voice |
| `python scripts/preel.py storyboard PROJECT` | real frames → `work/storyboard/storyboard.png` + `.md` |
| `python scripts/preel.py preview PROJECT` | live preview in the browser (no render) |
| `python scripts/preel.py approve PROJECT` | record your OK for the current storyboard |
| `python scripts/preel.py render PROJECT` | final MP4 (refuses without a current approval) |
| `python scripts/preel.py score PROJECT [VIDEO]` | quality check against the measured style |

## Using it with ChatGPT (chat only, no coding agent)

Plain ChatGPT chat can't run programs on your computer. Two ways:
1. **Best:** use **Codex** (ChatGPT's coding agent: CLI, IDE extension or app), install with `python install.py codex`,
   and ask as in Step 5.
2. **Manual:** upload `SKILL.md`, `references/scene_planning.md` and `examples/chai_tapri_30s/plan.json` to the chat,
   ask it to write your `plan.json`, save it in your project folder, and run the commands in the table yourself.

## What's inside

```
SKILL.md                      the instructions every AI follows
INSTALL_FOR_AI.md             the install steps your AI follows when you paste the repo link
AGENTS.md GEMINI.md CLAUDE.md pointers for Codex / Gemini / Antigravity / Claude when the folder is opened directly
install.py                    adds the skill to your AI tools
scripts/preel.py              one command for every step
scripts/pd_engine.js          the animation engine (HTML canvas, rendered by HyperFrames)
scripts/build_scene.py        plan.json → timed scene + sound-effect cue list
scripts/make_sfx.py           30 synthesised sound effects + music bed (no samples)
scripts/mix_audio.py          mixes voice + bed + effects, −14 LUFS
scripts/storyboard.py         storyboard of real frames
scripts/score_render.py       quality check · camera_moves.py, analyze_ref.py: measuring tools
references/STYLE_BIBLE.md     every measured number (camera, colours, type, pacing, sound)
references/scene_planning.md  how to write plan.json: scene templates, props, sound map
references/start_questions.md the six start questions
examples/chai_tapri_30s/      the demo plan · docs/: demo video, storyboard, preview
fonts/                        free OFL fonts (Inter, Archivo, Poppins, Geist Mono, Instrument Serif)
```

## Re-measuring with your own reference videos (advanced)

`scripts/analyze_ref.py` (pacing, backgrounds, colours on a 10 fps copy) and `scripts/camera_moves.py` (every camera
move on a 60 fps copy) measure any reference video you have the right to study. Make small copies with ffmpeg first:
```bash
ffmpeg -i ref.mp4 -vf "fps=10,scale=960:540" -an ref_10fps.mp4
ffmpeg -i ref.mp4 -vf "scale=960:540" -r 60 -an ref_60fps.mp4
python scripts/analyze_ref.py ref_10fps.mp4 ref1 analysis --key 120
python scripts/camera_moves.py ref_60fps.mp4 ref1 analysis
```
Keep reference videos outside this folder; only numbers belong in `references/data/`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found (macOS) | use `python3` |
| setup says Node.js too old | install Node 22+ (`brew install node@22` / `winget install OpenJS.NodeJS`) |
| `NO RENDER: … not approved` | working as designed: run `storyboard`, look at it, say OK, then `approve` |
| storyboard / render is slow | it renders real frames in headless Chrome; a 30 s reel takes ~1–2 min to render |
| rembg missing | `python scripts/preel.py setup --install --rembg` |

## Licences and credits

- Fonts: SIL Open Font License 1.1 (`fonts/OFL_LICENSES.txt`).
- Sound effects and music bed: synthesised by `make_sfx.py`, free to publish.
- GSAP (`templates/starter/assets/gsap.min.js`): GreenSock standard licence (free).
- Rendering: [HyperFrames](https://github.com/heygen-com/hyperframes) runs locally via `npx`; the skill never uses cloud credits.
- **Genre only:** this skill was built by measuring the general look of Indian business-explainer videos. It never copies
  any channel's scripts, characters, artwork, logo or end card, and you should never name or imitate a specific channel
  in your titles, captions or descriptions.

Made by **Grow With AST**.
