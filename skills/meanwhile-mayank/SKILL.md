---
name: meanwhile-mayank
description: Makes Hinglish health/science myth-buster explainer videos (Shorts 9:16 or long 16:9) in one fixed editing style (key-phrase captions top-left that appear word by word, AI images animated in code, golden explainer boards, 3D medical renders, flip counters, highlighter, clocks, whip/zoom transitions), with fresh colours, fresh music and fresh SFX every time. Flow: 10 Hinglish topics → popups for ratio, length, music, SFX → clean paste-ready voice-over script → a shot-by-shot action plan and ONE copy-paste prompt for the Google Flow agent (Indian look; empty plates, characters on green with their chair/bed, pose B as new images with a reference, hands entering from the frame edge, foreground pieces) → user sends the voice-over and the images → code-animated full MP4 where characters really act (rigged bending, pose swaps, keyframed hands, drips, flows), designed new for every video. Use whenever the user says "topic do", "video banao", "script do", "image prompts do", "Meanwhile Mayank style", "myth buster video", "health facts short", or sends a voice-over and images for this kind of video, even if they don't name the skill.
---

# Meanwhile Mayank: Hinglish myth-buster videos

The **editing style always stays the same** (see `references/style.md`).
**Everything else is new every video**: topic, colours, background boards, caption accent colours,
font choice among the condensed fonts, camera moves, transition mix, music and SFX.
Never reuse a previous video's palette, music seed, image list or shot order. A video must never look
like a template.

Talk to the user in **Roman Hinglish** (Roman script, not Devanagari, not Urdu script, not English).

## Step 1: 10 topics

Give **10 fresh topics** as a numbered list, in Hinglish. Each topic should be a common belief or habit
from South Asian homes that science busts or explains (health, body, food, home remedies, daily habits).
Each line has a hook title plus a one-line angle. The topics must work equally well for Indian and
Pakistani viewers: no religion, no festivals, no country-only things.

Example line: `1. Khana khaane ke baad nahana khatarnak? (Digestion aur blood flow ka sach)`

End with exactly:

> **Koi topic pasand aaya? Number likh dein. Ya "aur 10 do" likhein, main naye 10 topic de deta hoon.**

If they ask for more, give 10 completely new ones and never repeat a topic.

## Step 2: Popups (one after another)

Use the **AskUserQuestion** tool (popup). If that tool is not available, ask the same thing as numbered
options in chat. Ask in this order, one popup at a time:

1. **Ratio**: `9:16 (Shorts/Reels) (Recommended)`, `16:9 (YouTube long)`, `1:1 (Square)`, `4:5 (Instagram feed)`
2. **Length**, chosen by ratio:
   - Short (9:16, 1:1, 4:5): `1 minute (Recommended)`, `45 seconds`, `1.5 minutes`, `2 minutes`
   - Long (16:9): `8 minutes (Recommended)`, `5 minutes`, `10 minutes`, `12 minutes`
3. **Background music**: `On (Recommended)`, `Off`
4. **SFX**: `On (Recommended)`, `Off`

## Step 3: Voice-over script

Read `references/script-rules.md` first. Write the script in **Hinglish (Roman Urdu/Hindi)**, using only
words that both Indians and Pakistanis use. Check the facts. If a web search tool is available, verify
every number and study before you use it. Never invent a study.

Give the script as **one clean block of plain text, ready to paste into a voice tool**:
- no timestamps, no headings, no "Scene 1", no cards, no bullet points, no emojis, no stage directions
- just the spoken words, in paragraphs
- length: about **150 words per minute** (1 min ≈ 140–160 words, 8 min ≈ 1150–1250 words)

After the script, ask: **"Script theek hai? Approve karein to main image prompts banata hoon, ya batayein kya badalna hai."**
Save the approved script as `script.txt` in the working folder, exactly as approved.

## Step 4: Shot and action plan + ONE Flow prompt (after approval)

Read `references/motion.md` and `references/image-prompts.md`.

1. Split the script into shots (one every 2.5–4 s). For **every shot**, decide what is SEEN happening: a main
   action timed to its key word, the "life" motion (breathing, curtain moving in the wind, dust in the light,
   steam, flicker), the light (direction, colour, glow) and the camera with depth. Design these new from this
   script. Never reuse a previous video's or the example's actions. A shot with only a zoom is not allowed.
2. From the actions, list the images: empty BG plates (without the furniture the character uses), characters
   on green WITH their chair/bed, pose B images, hands that enter from the frame edge (arm running out of the
   image edge), FG pieces that sit in front of the character, props, full-frame 3D renders. Everything Indian.
3. Give **ONE prompt in one code block in chat** (no file) in the exact format of `image-prompts.md`:
   phase 1 = all NO REF images together, phase 2 = REF images as NEW generations with the reference added,
   never Edit, then a count check of all N images.

End with the delivery line from `image-prompts.md`.

## Step 5: Build the video (after you have the voice-over and images)

Working folder layout: `work/images/…`, `work/vo.mp3`, `work/script.txt`.

1. Setup (once per session): `bash <skill>/scripts/setup.sh`
2. Put all the images into `work/raw/` (unzip if a zip comes). Flow gives its own file names, so make a sheet
   (`python3 <skill>/scripts/keyer.py --sheet work/raw work/raw_sheet.jpg`), look at it, match every image to
   its prompt number by eye, and copy it to `work/images/NN_<name>.png`. If the count is short, tell the user
   exactly which numbers are missing (Flow may have stacked an edit under its base image). Then check
   `python3 <skill>/scripts/keyer.py --sheet work/images work/cutouts.jpg`. If a cut-out is bad
   (green halo, missing parts) or a BG has the wrong ratio or black bars, tell the user which number to remake.
   Lower-quality images still work (black bars are trimmed and soft images are sharpened), but say so.
   For every character or hand that will be rigged: `python3 <skill>/scripts/keyer.py --grid work/images/NN.png work/grid_NN.png`
   and read the pivot points.
3. Timing: `python3 <skill>/scripts/align.py work/vo.mp3 work/script.txt work/words.json`
   (uses Whisper if possible, otherwise a voice-activity fallback). If the user changed words while recording,
   update `script.txt` to match what they actually said, then run it again.
4. Write `work/plan.json` by following `references/plan-format.md`, `references/style.md` and `references/motion.md`.
   - Build each shot's action from the Step 4 plan: rig bones, pose swaps, keyframed hands and props, drips,
     paths, particles, widgets. Every shot must have a visible action, not only a camera move.
   - Every shot's `say` is the next exact words of the script; together they cover the whole script.
   - Make up a **new look** for this video: `python3 <skill>/scripts/palette.py work/images` suggests colours
     taken from the user's images. Pick accents, board colours, grade, font (anton / bebas / oswald) and music
     mood that suit the topic. Do not copy the example values.
   - Vary the transitions, camera moves and entrances. Never repeat the same pattern twice in a row.
   - `music.on` / `sfx.on` come from the popups. Leave `seed` out so music and SFX are generated fresh.
5. Check before the full render:
   `python3 <skill>/scripts/render.py work/plan.json work/out.mp4 --stills 1,5,9,…` (the start, middle and end of
   each main action), look at the PNGs, and fix overlaps, unreadable text, floating characters, wrong pivots
   (warped limbs) and badly placed layers. Then render a 10-second `--preview --from A --to B` of the hardest
   shot and check the motion in a 6 fps frame strip.
6. Render: `python3 <skill>/scripts/render.py work/plan.json work/final.mp4`
   (multi-core; about 1–3 min per minute of video).
7. QA: pull frames from the finished video (`ffmpeg -i final.mp4 -vf fps=1,scale=270:-1,tile=8x4 qa.jpg`), look
   at them, and check that the audio loudness is about -14 LUFS. Then send `final.mp4` to the user with a short
   note in Hinglish.

If the user wants changes, edit plan.json and render again. Music and SFX come out new on every render,
unless the user liked a take: then put the printed `seed` into `music.seed` to keep it.
