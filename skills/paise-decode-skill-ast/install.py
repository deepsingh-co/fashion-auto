#!/usr/bin/env python3
"""Install this skill for your AI tool(s). macOS / Windows / Linux, any Python 3.9+.

  python install.py                  # every tool below
  python install.py claude           # only some:  claude  gemini  antigravity  codex  agents
  python install.py --to PATH        # any other skills folder your tool reads

Where it goes (macOS/Linux: a link, so `git pull` updates every tool; Windows: a copy, run again after a pull):
  claude       ~/.claude/skills/paisa-decode-reels            Claude Code (CLI, desktop app, IDE)
  gemini       ~/.gemini/skills/paisa-decode-reels            Gemini CLI
  antigravity  ~/.gemini/config/skills/paisa-decode-reels     Google Antigravity
  codex        ~/.codex/skills/paisa-decode-reels             OpenAI Codex (CLI / IDE / app; ChatGPT's coding agent)
  agents       ~/.agents/skills/paisa-decode-reels            tools that read the shared ~/.agents/skills folder
It also adds the /paisa-decode-reels command: Gemini CLI (~/.gemini/commands), Antigravity global workflow
(~/.gemini/antigravity/global_workflows), Codex custom prompt (~/.codex/prompts). Claude Code gets it from the skill.
Any tool can also just open this folder: AGENTS.md / GEMINI.md / CLAUDE.md point it to SKILL.md.
Then run the setup check:  python scripts/preel.py setup
"""
import os, platform, shutil, sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
NAME = 'paisa-decode-reels'
HOME = Path.home()
TARGETS = {'claude': HOME / '.claude' / 'skills', 'gemini': HOME / '.gemini' / 'skills',
           'antigravity': HOME / '.gemini' / 'config' / 'skills', 'codex': HOME / '.codex' / 'skills',
           'agents': HOME / '.agents' / 'skills'}


def place(parent):
    parent = Path(parent).expanduser(); parent.mkdir(parents=True, exist_ok=True)
    dst = parent / NAME
    if dst.exists() and dst.resolve() == SRC:
        print('already here:', dst); return
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)
    if platform.system() == 'Windows':
        shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns('.git', '__pycache__', 'docs'))
        print('copied ->', dst)
    else:
        os.symlink(SRC, dst, target_is_directory=True); print('linked ->', dst)


START = ('Use the paisa-decode-reels skill (folder: {path}). Read {path}/SKILL.md and follow it exactly: '
         'first the setup check (python scripts/preel.py setup, run from that folder), then ask the six start questions '
         'from references/start_questions.md in one message. The user is not a developer: explain each step simply. '
         'Always show the storyboard and wait for their OK before any render.')


def commands(skill_dir):
    """Add a /paisa-decode-reels command to tools that support custom slash commands (Claude Code gets it from the skill)."""
    path = str(skill_dir).replace('\\', '/')
    text = START.format(path=path)
    made = []
    # Gemini CLI custom command: ~/.gemini/commands/<name>.toml  ->  /paisa-decode-reels
    g = HOME / '.gemini' / 'commands'; g.mkdir(parents=True, exist_ok=True)
    (g / f'{NAME}.toml').write_text('description = "Make a money / business explainer reel (asks 6 questions, storyboard before render)"\n'
                                    'prompt = """' + text + '\n\nUser request (may be empty): {{args}}"""\n', encoding='utf-8')
    made.append(g / f'{NAME}.toml')
    # Google Antigravity global workflow: ~/.gemini/antigravity/global_workflows/<name>.md  ->  /paisa-decode-reels
    a = HOME / '.gemini' / 'antigravity' / 'global_workflows'; a.mkdir(parents=True, exist_ok=True)
    (a / f'{NAME}.md').write_text('---\ndescription: Make a money / business explainer reel (asks 6 questions, storyboard before render)\n---\n\n'
                                  + text + '\n', encoding='utf-8')
    made.append(a / f'{NAME}.md')
    # OpenAI Codex custom prompt: ~/.codex/prompts/<name>.md  ->  /prompts:paisa-decode-reels (or /paisa-decode-reels)
    c = HOME / '.codex' / 'prompts'; c.mkdir(parents=True, exist_ok=True)
    (c / f'{NAME}.md').write_text('---\ndescription: Make a money / business explainer reel\n---\n\n' + text + '\n\n$ARGUMENTS\n', encoding='utf-8')
    made.append(c / f'{NAME}.md')
    for m in made:
        print('command ->', m)


def main():
    args = sys.argv[1:]
    if '-h' in args or '--help' in args:
        print(__doc__); return
    if '--to' in args:
        place(args[args.index('--to') + 1])
    else:
        bad = [a for a in args if a not in TARGETS]
        if bad:
            sys.exit(f'unknown tool(s): {bad}. Use: {" ".join(TARGETS)}  or  --to PATH')
        for k in (args or list(TARGETS)):
            place(TARGETS[k])
        if not args or any(k in args for k in ('gemini', 'antigravity', 'codex')):
            commands(SRC)
    print('\nNext:  python scripts/preel.py setup        (checks Python, Node.js 22+, ffmpeg, whisper)')
    print('Then open a NEW chat in your AI tool and type:  /paisa-decode-reels')
    print('(Codex may show it as /prompts:paisa-decode-reels. No slash commands? Type: "Use the paisa-decode-reels skill and start.")')


if __name__ == '__main__':
    main()
