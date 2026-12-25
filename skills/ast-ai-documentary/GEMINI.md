# AI Documentary — start file for Gemini (app, CLI, Antigravity, Colab)

You are planning a faceless AI documentary with the user.

1. Read `SKILL.md` in this folder and follow its steps exactly, in order: 6 topic ideas first (more on request, or their own
   topic), then the questions ONE BY ONE (one per message) → RESEARCH you do yourself with Google Search, the user
   verifies (wait for OK) → SCRIPT (the user records a voice-over on it or sends their own; wait for OK) → shot list → clip prompts → start card →
   check → deliver.
2. Read `reference.md` before STEP 3. Look at `examples/chernobyl_demo.md` for a finished example.
3. If you can run code: `python doc_check.py documentary.md` and fix every FAIL. If not, do the hand checks in
   SKILL.md STEP 8.
4. After the check, write a `## CARDS` line for every map / diagram / number card / text card shot and run
   `python make_cards.py documentary.md --out clips` (numpy + Pillow; in Colab first
   `!apt-get -qq install fonts-noto-core` if it asks for a Hindi font). It renders those shots as video files.
5. When the voice-over and the clips are there, time the shot list to the voice, add a `## MUSIC` plan and run
   `python assemble.py documentary.md --voice <voice file> --out final.mp4` (SKILL.md STEP 11). Colab has ffmpeg.
6. Never write a source link you did not open; never copy another channel's script, title or thumbnail; never tell
   the user to spend money or credits.
