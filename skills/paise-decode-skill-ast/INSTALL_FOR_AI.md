# Install guide for the AI assistant (Claude, Gemini, Antigravity, Codex …)

The user pasted this repo's link and asked you to install the skill. They are **not a developer**: do every step
yourself, explain each step in one plain sentence, and **ask before installing any program** (say what it is, why,
and roughly how big). Never ask them to open a terminal unless a step needs their password.

## 1. Find out the computer
Run `uname -s` (macOS / Linux) or check for Windows (`ver` / `$env:OS`). Use the matching commands below.

## 2. Check the required programs
| Program | Check | Needed for |
|---|---|---|
| git | `git --version` | downloading the skill |
| Python 3.9+ | `python3 --version` (Windows: `python --version`) | every script |
| Node.js 22+ | `node --version` | drawing and rendering the video (HyperFrames runs through `npx`) |
| ffmpeg | `ffmpeg -version` | sound and video |

For anything missing, ask: *"You don't have ___ yet. It's free and needed for ___ (about ___ MB). Can I install it?"*
Only after a yes:
- **macOS:** Homebrew first if `brew` is missing (it asks for the Mac password, so ask the user to paste this into
  Terminal themselves: `/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"`),
  then `brew install git python node@22 ffmpeg` (only the missing ones). If `node` is still older than 22 after that,
  use `/opt/homebrew/opt/node@22/bin` (Apple Silicon) or `/usr/local/opt/node@22/bin` (Intel).
- **Windows:** `winget install --id Git.Git -e`, `winget install --id Python.Python.3.12 -e`,
  `winget install --id OpenJS.NodeJS -e`, `winget install --id Gyan.FFmpeg -e` (only the missing ones), then tell the
  user that new programs may need a new chat / restarted app to be found.
- **Linux:** `sudo apt install git python3 python3-venv ffmpeg` + Node 22 from nodesource (needs their password).

## 3. Download the skill
Clone into a stable folder (not Downloads, not a temp folder):
```bash
git clone https://github.com/growithAST/Paise-Decode-Skill-AST.git ~/AI-Skills/Paise-Decode-Skill-AST
```
Windows: `git clone https://github.com/growithAST/Paise-Decode-Skill-AST.git "$HOME\AI-Skills\Paise-Decode-Skill-AST"`.
If it already exists, run `git -C <that folder> pull` instead.
If cloning fails because the repo is private: tell the user to sign in to GitHub (`git` will open a browser login), or to
download the ZIP from the repo page (green **Code** button → Download ZIP), unzip it into `AI-Skills`, and give you the path.

## 4. Add it to the AI tools
```bash
cd ~/AI-Skills/Paise-Decode-Skill-AST
python3 install.py
```
(Windows: `python install.py`.) This installs the skill for Claude Code, Gemini CLI, Antigravity, Codex and the shared
`~/.agents/skills` folder, and adds the **`/paisa-decode-reels`** command where the tool supports custom commands.

## 5. Install the skill's own parts
Ask first ("about 150 MB of free Python packages"), then:
```bash
python3 scripts/preel.py setup --install
```
It must end with **ALL READY**. If it lists something MISSING, fix that item (step 2) and run it again.
Transcription uses whisper.cpp if present, otherwise faster-whisper (its speech model, ~1.6 GB, downloads the first
time a voice-over is transcribed; say so). Background removal for custom prop images is optional:
`python3 scripts/preel.py setup --install --rembg` (~250 MB), only if they want their own prop pictures.
HyperFrames itself needs no install: `npx` downloads it the first time a video is built (needs internet once).

## 6. Tell the user how to start
Say exactly this (adapt the tool name):

> Done! The **paisa-decode-reels** skill is installed.
> Start a **new chat** (or restart the app), then type **`/paisa-decode-reels`** and press Enter.
> I'll ask you 6 quick questions (topic or script or your voice-over, language, 9:16 or 16:9, length, channel name,
> prop images). Then I write the script, you record your voice, and I always show you a storyboard before making the video.

If the user's tool has no slash commands, they can instead type: *"Use the paisa-decode-reels skill and start."*
