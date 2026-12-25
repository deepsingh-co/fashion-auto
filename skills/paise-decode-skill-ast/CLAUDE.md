# Agent instructions (Claude Code)

**User pasted this repo's GitHub link and asked to install it?** Follow `INSTALL_FOR_AI.md` step by step (ask before installing any program), then tell them to open a new chat and type `/paisa-decode-reels`.

Claude Code loads `SKILL.md` automatically when this folder is installed as a skill (`python install.py claude`).
If you opened this folder directly:

This folder is the **paisa-decode-reels** skill: Indian money / business explainer videos (9:16 or 16:9) with a
dot-grid canvas camera, a money HUD, cards, 2.5D props, statement boards and synced sound effects. Free and local.

When the user asks for a money / business explainer, a "paisa decode" style reel, or gives a money topic, script
or voice-over for this look: **read `SKILL.md` in this folder and follow it exactly.** In short:

1. Setup check: `python scripts/preel.py setup` (`python3` on macOS if `python` is missing).
2. Ask the six start questions in one message (`references/start_questions.md`).
3. Script (if they gave only a topic), wait for OK. The user records their own voice. Never generate a voice.
4. Voice (if given): `python scripts/preel.py transcribe PROJECT VOICE_FILE --lang hi`
5. Plan: write `PROJECT/plan.json` (`references/scene_planning.md`, example in `examples/`).
6. `python scripts/preel.py build PROJECT` then `python scripts/preel.py storyboard PROJECT`.
   **Show `PROJECT/work/storyboard/storyboard.png` and `storyboard.md`, then STOP and ask:**
   "Here is the storyboard of real frames. Reply OK to render the video, or tell me which shot/prop/text to change."
7. Only after the user's own OK: `python scripts/preel.py approve PROJECT`, then `render`, then `score`.
   `render` refuses without an approval of the current plan; never work around it.

Free and local only: no paid APIs, no cloud render, no credits. Genre only: never name or copy the channel this style
was studied from in titles, captions, on-screen text or descriptions.
