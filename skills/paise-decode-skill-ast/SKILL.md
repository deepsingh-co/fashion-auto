---
name: paisa-decode-reels
description: >-
  Makes Indian money / business explainer videos in the measured "decode the business" finance style, 9:16
  Shorts/Reels or 16:9 long form: smooth dot-free backdrops, true 3D isometric dioramas (roads, moving cars, land
  plots, a petrol pump building up, tilt-shift) and glossy 3D clay characters rendered with three.js, ruled-notebook
  cards, green-vs-red VS boards, status pills, a cream canvas the camera glides and whips across, white
  floating UI cards, a top-right money HUD that ticks ("HAATH MEIN ₹2"), 2.5D blob mascots and props with contact
  shadows and pill labels, dark indigo statement boards with one sunflower keyword, colour boards with giant
  count-up numbers, rupee maths cards, stamps, and a synced procedural SFX + music bed. Every rule is measured from
  two reference videos (references/STYLE_BIBLE.md). The user always brings their own voice; the skill writes the
  script if asked, plans the shots, gives ChatGPT/Gemini prompts for complex props, and ALWAYS shows a storyboard
  of real frames and renders only after the user approves it. Free and local (HyperFrames canvas, whisper, rembg,
  ffmpeg), macOS and Windows. Use for "/paisa-decode-reels", "paisa decode reels", "business decode reel", "money breakdown
  explainer", "how much does a ___ really earn" shorts, or a money/business topic, script or
  voice-over the user wants in this look.
---

# Money-explainer reels (decode-the-business style)

`SKILL_DIR` = the folder this file is in. Run every script with any Python 3.9+, the same way on macOS and Windows:
`python "SKILL_DIR/scripts/preel.py" <command> …` (use `python3` on macOS if `python` is missing).

## Start (the user typed `/paisa-decode-reels`, "start", or asked for a video)
Do this right away, without waiting for more instructions:
1. Run the setup check (Step 0) quietly. If something is missing, ask once to install it (say what and how big);
   install only after a yes. If everything is READY, don't mention it beyond one line.
2. Send the start questions (Step 1) in **one** message. If the user already said some answers (topic, length …),
   fill them in and ask only the rest.
Installing for the first time from the GitHub link? Follow `INSTALL_FOR_AI.md`.

Assume the user is a beginner (not a developer): say in one or two plain sentences what each step does and what comes next, always
give full paths, and never leave them guessing what you need.

## Hard rules
1. **ALWAYS show the storyboard and STOP before any render, on every single run.** After every `build`, run
   `preel.py storyboard PROJECT`, show `work/storyboard/storyboard.png` (send the image) **and** paste
   `work/storyboard/storyboard.md`, then stop and ask exactly:
   *"Here is the storyboard of real frames. Reply OK to render the video, or tell me which shot/prop/text to change."*
   Run `preel.py approve PROJECT` only after the user's own OK in chat, then `preel.py render PROJECT`.
   The code enforces it: `storyboard` hashes `comp/scene.json` + `plan.json` (SHA-256), `approve` writes that hash to
   `work/approved.json`, and `render` exits with an error if the approval is missing or older than the current
   scene. Notes → edit `plan.json` → `build` → `storyboard` → show again → wait for a new OK.
2. **No voice work, ever.** The user records their own voice. Never generate, clone or change a voice. Without a
   recording, build and review the animation with SFX + music only; re-time to the recording when it arrives.
3. **SFX + music bed on every build**, voice or not (`make_sfx.py` + `mix_audio.py` run inside `build`).
4. **Free and local only**: no paid APIs, no cloud render, no credits. `.hyperframes/credit-limit.json` stays
   `{"credits": 0}`. Prop images come from the user's own ChatGPT / Gemini (we only write the prompts).
5. **Genre only**: never name or imitate the reference channel in anything public (titles, captions, on-screen text,
   end card, description); never reuse its scripts, mascot designs, frames or logo; never feed its frames to
   `cutout`. The CTA is the user's channel line, or none.
6. No running captions burned in unless the user asks; on-screen text is the designed type.

## Step 0: setup check (first time on a computer)
`python SKILL_DIR/scripts/preel.py setup` prints READY / MISSING for the Python venv (`~/.paisa-reels/venv`),
Node.js 22+, ffmpeg, transcription (whisper.cpp, else faster-whisper) and rembg (optional).
- All READY: say so in one line.
- Python part missing: it needs ~150 MB; ask "Can I install it now?", then `preel.py setup --install`
  (`--rembg` adds background removal, ~250 MB, only when they want custom prop images).
- Node or ffmpeg missing: show the command the table prints (macOS `brew install node@22 ffmpeg`, Windows
  `winget install OpenJS.NodeJS Gyan.FFmpeg`), ask them to run it, check again.

## Step 1: the start questions (one message)
Copy `references/start_questions.md`: story (topic / script / voice file), language, shape (9:16 / 16:9 / both),
length, channel line, custom prop images or prompts. Use the defaults for anything skipped and say which. The
message always ends with: **"I will ALWAYS show you a storyboard of real frames first to review and approve before
rendering any video."**

## Step 2: walkthrough (tell the user where they are: "Step 3 of 7: plan")
| # | You do | The user does |
|---|---|---|
| 1 | `preel.py init PROJECT --aspect 9:16` (PROJECT = a folder they choose, e.g. `videos/chai-tapri`) | — |
| 2 | **Script** (topic only): paradox-number hook ≤ 5 s → money traced step by step (HUD) → the reveal → contrast → one-line lesson → CTA. Words = length × 2.5 (~150 wpm). If the user's project has its own script / voice rules file, follow it too. Wait for OK. | approve, record |
| 3 | **Voice** (when given): `preel.py transcribe PROJECT VOICE --lang hi`, read `work/lines.txt` + `words_index.txt`. | send the path |
| 4 | **Plan**: start from `examples/zameen_pump_v3/plan.json` (the default v3 look: dot-free, 3D diorama + 3D character, boards, notebook, VS); the camera on 2D scenes is automatic, so leave out `cam` keys unless you need a special move. Write `PROJECT/plan.json` from `references/scene_planning.md` (templates, HUD keys, camera keys, props). Props that need a real image → `preel.py prompts PROJECT` and show `work/prop_prompts.md`; cut their images with `preel.py cutout PROJECT IMAGE NAME`. | make prop images (optional) |
| 5 | `preel.py build PROJECT` (scene + SFX + bed + composition + lint), then `preel.py storyboard PROJECT`. **Show storyboard.png + storyboard.md and STOP.** | OK or notes |
| 6 | Notes → edit plan → build → storyboard → show → stop. | OK |
| 7 | On the user's OK only: `preel.py approve PROJECT` → `preel.py render PROJECT` → `preel.py score PROJECT <mp4>` → give the MP4 path and the score lines. | watch |

Live preview at any time (no render): `preel.py preview PROJECT` (opens the HyperFrames studio in the browser).
If the user has a review tool that can open a HyperFrames folder (for example VideoHub), point it at `PROJECT/comp`;
it never replaces the storyboard OK.

## What the pieces do
- `build_scene.py`: plan → `comp/scene.json` (absolute times, voice word sync, camera keys, storyboard times per
  camera stop, and the SFX cue list derived from the same numbers the engine animates).
- `three_diorama.mjs`: the true 3D layer (three.js, bundled, runs in the same page): iso dioramas with the measured
  41° / 15° camera + tilt-shift, buildings that build up, looping cars, signposts; glossy `character3d` / `mascot3d`;
  `.glb` models (`glb3d`). Storyboard, preview and render all show it, with no separate pre-render.
- `pd_engine.js`: the canvas engine, a pure function of time (no random, no clock) at 1080×1920 or 1920×1080:
  surfaces, world camera with motion blur on whips, all items, HUD, sub lines, transitions (cut, whip, zoom, dissolve).
- `make_sfx.py` / `mix_audio.py`: 30 synthesized sounds + a light 108–112 bpm groove; absolute levels with or without
  a voice; dark-board low-pass switch; master −14 LUFS (voice) / −16 LUFS (no voice), −1 dBTP.
- `new_comp.py`: the HyperFrames composition (fonts, engine, scene.js, mix audio tag; never a render.js).
- `storyboard.py`: real snapshot frames (no render) → sheet + table (shot, time, scene type, camera move, props, text).
- `score_render.py`: PASS/WARN/FAIL vs measured ranges (surface colours, dot pitch, change gaps, cuts/min, still
  share, push-in speed, loudness, peak, SFX rate).
- `prop_cutout.py`: ChatGPT/Gemini prompts + rembg cut-outs. `analyze_ref.py`: the measuring tool used on the references.

## Known limits (say them, don't hide them)
- Only two references; motion curves (spring overshoot, whip length, HUD easing) are eye estimates [E].
- Fonts are free OFL look-alikes (Inter, Archivo, Poppins, Geist Mono, Instrument Serif).
- Isometric 3D sets and detailed characters are not drawn in code: use the prop prompts + cut-out path.
- 16:9 runs from the same plan with a wider camera; for a polished 16:9 add `x16/y16` overrides.
- Tested on macOS; Windows uses the same pure Python + Node + ffmpeg path (run setup first).
