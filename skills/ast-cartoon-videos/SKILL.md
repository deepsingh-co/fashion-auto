---
name: ast-cartoon-videos
description: Makes 9:16 cartoon story Shorts (1080x1920, 30 fps) by Grow With AST — flat 2D card characters acting in a painted 3D room built in code (three.js inside Remotion), timed word-by-word to the user's own voice-over, filmed as ONE TAKE (the camera always moves, no hard cuts), with captions, sound effects on every action and a ducked music bed. Asks the start questions one by one, writes the script, times the voice, plans every shot, shows a storyboard of real frames, renders only after the user's OK, and checks the film (0 cuts, no black frames, seams, loudness). Runs in Claude Code, Antigravity, Gemini CLI, Gemini task mode (cloud), Colab and any computer with Node 18+. Use for "ast-cartoon-videos", "cartoon short like R36", "never stop working video", "card cartoon story short", "make a cartoon video of my voice-over".
---

# ast-cartoon-videos

Cartoon story Shorts made from code, from the user's own voice. Worked example inside: **R36 "Never Stop Working"** (`engine/shorts/r36_never_stop/`, the final film is in the README).

**Read `LESSONS.md` first.** It is every fix from the first film written as a rule (45 of them). Every new note from the user is added there.

## Where it runs (be honest with the user)
| Place | What works |
|---|---|
| Claude Code · Antigravity · Gemini CLI · OpenCode (a computer with Node 18+) | everything, incl. the render |
| Gemini **task mode** / any cloud Linux machine that can run commands | everything; render on the CPU (`GL=swangle`, ~1–3 s a frame) — see `phone/TASK.md` |
| Google Colab (phone browser too) | everything via `colab/ast_cartoon_videos.ipynb` (untested; CPU render) |
| Claude or Gemini **chat app** without a code sandbox that can install packages | questions, script, production sheet, scene code; the render then runs in task mode / Colab / a computer |

## Start: the questions — ONE per message
Ask in the user's language, numbered choices, default in [brackets], wait for each answer:
1. **Question 1 of 6 — Topic / story?** (the user's idea; or "suggest 3" → give 3 one-line ideas)
2. **Question 2 of 6 — Length?** 1) 30 s 2) [60 s] 3) 90 s
3. **Question 3 of 6 — Voice?** 1) [I record my own after the script] 2) I already have a voice file 3) a voice tool I have the rights to
4. **Question 4 of 6 — Caption language?** 1) [Roman Hinglish] 2) English 3) Hindi (Devanagari)
5. **Question 5 of 6 — World?** 1) [the R36 room: desk, bed, door, window, outside with house, trees, mountains] 2) a new place (describe it)
6. **Question 6 of 6 — Render where?** 1) [this computer] 2) Gemini task mode / Colab (cloud, CPU) 3) two computers (split)

## The flow (stop for the user's OK at ★)
1. **Script ★** — hook in the first second (a person doing something with an object), one big exaggeration, a mocker who pays at the end, a payoff object that comes back, a CTA if it's for YouTube. Show every spoken line in the chat.
2. **Voice** — the user records it (any phone app). Cut stray words: `python3 tools/cut_word.py voice.wav --near <s>` then `--cut a b`.
3. **Word timings** — `python3 tools/make_words.py transcribe voice.wav --lang hi`, write the caption spelling one line per spoken line in `lines.txt`, then `make_words.py build words_raw.json --lines lines.txt --ts engine/shorts/<film>/words.ts`.
4. **Production sheet** — one row per spoken line: anchor word + frame, what is seen, camera, place, light (`examples/r36/production_sheet.md` is the format). Real-world logic (LESSONS E).
5. **Build the scene** — copy `engine/shorts/r36_never_stop/` to `engine/shorts/<film>/` and change only that copy:
   `layout.ts` (timings, light per frame, props per frame, SHOTS camera keys, BOARD rows, FRAMES), `room.ts` (the set), `cast.ts` (looks + faces), `acting.ts` (poses per frame), `R36.tsx`/`Root.tsx` (compositions; rename `R36*` ids to the film's). Never edit `engine/kit/`. Everything is a pure function of the frame number.
6. **Storyboard ★** — `BOARD=1 SHORT=<film> COMP=<Film>Final bash tools/render.sh` then `python3 tools/make_board.py --short <film> --words words.json --out storyboard.jpg`. Show the sheet; fix what is wrong; show again.
7. **Checks before the render** — `node tools/check_camera.mjs <film>` → 0 moving frames inside a character, largest step < 0.9 m.
8. **Render ★** (only after the OK) — `SHORT=<film> COMP=<Film>Final bash tools/render.sh` (GPU: `GL=angle`; CPU: default). Two computers: `FRAMES=0-999 …` on one, `FRAMES=1000-<last> …` on the other, then `bash tools/join_parts.sh film.mp4 mix.wav part1.mp4 part2.mp4`.
9. **Sound** — write the cue sheet (one cue per action, Epidemic search words for anything missing; `examples/r36/cues.json`), then `python3 tools/mix_audio.py cues.json --sfx <sfx folder> --music <music folder> --out mix.wav`. Copy `mix.wav` to `engine/public/<film>/mix.wav` (the Final composition plays it), or lay it on with `ffmpeg -c:v copy` when only the sound changed.
10. **Final checks** — `python3 tools/check_film.py film.mp4 --frames <N> --seams <first frame of part 2>` → 0 hard cuts, no unexplained brightness jumps, clean seams, ≈ −14 LUFS. Then hand over.
11. **Notes from the user** — fix in code, re-render only what changed (or only the sound), add the note to `LESSONS.md`.

## If available (not needed)
- **VideoHub** (the author's review app): register the MP4 for frame notes.
- **A reviewer model** (e.g. a second agent) checks the script and the storyboard against LESSONS before the user sees them.
- **A second computer**: split the render (step 8).

## Files
| path | what |
|---|---|
| `LESSONS.md` | every fix as a rule — read first |
| `engine/` | the cartoon-shorts-kit (MIT, WinkLore) + the R36 film in `shorts/r36_never_stop/` (`public/r36/voice.mp3`, `mix.m4a`) |
| `tools/render.sh` · `join_parts.sh` | render (full / test / board / frame range) · join parts + sound |
| `tools/make_words.py` · `cut_word.py` | word timings · remove a stray word |
| `tools/mix_audio.py` | sound from a cue sheet |
| `tools/make_board.py` | storyboard sheet |
| `tools/check_camera.mjs` · `check_film.py` | camera checks before render · film checks after |
| `examples/r36/` | script, production sheet, words, cue sheet of the example |
| `phone/TASK.md` | paste-ready job for Gemini task mode |
| `colab/` | Colab notebook |
