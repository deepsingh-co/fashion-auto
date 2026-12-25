# ast-cartoon-videos

**By Abhijeet Tomar · Grow With AST** (YouTube: Grow With AST · Instagram: @grow_with_ast)

Cartoon story Shorts (9:16, 1080x1920, 30 fps) made **from code and your own voice**: flat 2D card characters acting in a painted 3D room, filmed as **one take** (the camera always moves, no hard cuts), word-by-word captions, a sound effect on every action and a music bed. Free and local: three.js inside Remotion, no AI video, no credits.

## The first film: R36 "Never Stop Working" (v10, 88 s)

[![R36 Never Stop Working — final film v10](docs/R36_v10_poster.jpg)](docs/R36_v10_preview.mp4)

▶ **[Watch v10 (480p preview)](docs/R36_v10_preview.mp4)** — the full-quality 1080x1920 film renders from this repo with `bash tools/render.sh`.

![frames from v10](docs/R36_v10_frames.jpg)

A creator who never stops: 5 a.m. alarm, the subscriber counter stuck at 312, mummy at the door ("Beta, isse kuch hoga bhi?"), a tower of chai cups that hits the fan and falls, 2 a.m. comments on the phone, the "+1 better" rule, barbell squats (10 → 20 → 30 kg), the counter climbing to 100K and a dance. Every fix made on the way (45 of them) is written down as a rule in **[LESSONS.md](LESSONS.md)**, so the next film starts where this one ended.

## Where it runs
| Place | Render? | How |
|---|---|---|
| **Claude Code** (Mac / Windows / Linux) | ✅ | skills folder, below |
| **Antigravity** | ✅ | skills folder, below |
| **Gemini CLI** · OpenCode | ✅ | skills folder, below |
| **Gemini task mode** (phone or web) | ✅ on the CPU (45–120 min for 88 s) | upload the zip + prompt in [phone/TASK.md](phone/TASK.md) |
| **Google Colab** (phone browser too) | ✅ on the CPU (untested) | [colab/ast_cartoon_videos.ipynb](colab/ast_cartoon_videos.ipynb) |
| Claude / Gemini **chat app** (no command sandbox) | ❌ (planning only) | questions, script, shot plan, scene code; render in task mode / Colab |

Needs **Node.js 18+**, **ffmpeg**, **Python 3** (`pip install numpy pillow`, and `faster-whisper` for word timings). A graphics card makes rendering ~20× faster (`GL=angle`); without one it still works (`GL=swangle`, the default).

## Install (once)

**1. Get the repo** (private — you need access to `growithAST/ast-cartoon-videos`):
```bash
git clone https://github.com/growithAST/ast-cartoon-videos.git
```

**2. Put it where your agent looks for skills:**
| Agent | Folder |
|---|---|
| Claude Code | `~/.claude/skills/ast-cartoon-videos` (or `<project>/.claude/skills/`) |
| Antigravity | `<project>/.agents/skills/ast-cartoon-videos` (or `~/.gemini/antigravity/skills/`) |
| Gemini CLI | `~/.gemini/skills/ast-cartoon-videos` |
| OpenCode | `~/.config/opencode/skills/ast-cartoon-videos` |

e.g. on Mac/Linux:
```bash
mkdir -p ~/.claude/skills && mv ast-cartoon-videos ~/.claude/skills/
```

**3. Install the engine and test** (about 2 min the first time, ~450 MB):
```bash
cd ~/.claude/skills/ast-cartoon-videos && TEST=1 bash tools/render.sh
```
You should get `engine/out/r36_never_stop_test.mp4` (1 second of the film, with sound). The whole example film: `bash tools/render.sh`.

## Start it in chat

Open a chat in your agent (Claude Code, Antigravity, Gemini CLI) and type:

> **Use the ast-cartoon-videos skill to make a 60 s cartoon short about _your topic_.**

or just **`/ast-cartoon-videos`**. It reads `SKILL.md` and `LESSONS.md`, asks 6 questions one by one (topic, length, voice, caption language, world, where to render), writes the script, waits for your voice-over, shows a storyboard of real frames, and renders after your OK.

**Gemini task mode on the phone:** download the repo zip (GitHub → Code → Download ZIP), upload it in task mode and paste:

> Unzip the file I uploaded. It is the ast-cartoon-videos skill: read SKILL.md and LESSONS.md and follow them exactly. Ask me the start questions one by one. I will upload my voice-over when you ask for it.

## Folders
| path | what |
|---|---|
| `SKILL.md` | the flow the agent follows |
| `LESSONS.md` | every fix as a rule (read first) |
| `engine/` | the render engine (cartoon-shorts-kit) + the R36 film (`engine/shorts/r36_never_stop/`) |
| `tools/` | render, join parts, word timings, cut a word, sound mix, storyboard sheet, checks |
| `examples/r36/` | script, production sheet, words, sound cue sheet of the example |
| `phone/` · `colab/` | Gemini task mode · Colab |
| `docs/` | the v10 preview, poster, frames, a storyboard example |

## Credits and licences
- Engine: **cartoon-shorts-kit** by WinkLore (MIT) — `LICENSE-cartoon-shorts-kit`, `NOTICE-cartoon-shorts-kit.md`; it started from Mr omi's free MIT skill *Claude Animated Shorts* (`LICENSE-mr-omi`). The `onetake` camera method shaped the one-take rule.
- Skies and texture: Poly Haven (CC0), downloaded by `npm run fetch-assets`.
- R36 voice: the author's own. `engine/public/r36/mix.m4a` contains Epidemic Sound music and effects licensed to the author: **keep this repo private** or remove `mix.wav` before sharing. Sound-effect files are not in the repo; `examples/r36/cues.json` lists names and search words.
