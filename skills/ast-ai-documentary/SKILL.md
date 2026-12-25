---
name: ast-ai-documentary
description: Plans and builds a faceless AI documentary for YouTube (history, sea, space, mystery, disasters, 3-20 min) in a phone or laptop chat app (Claude or Gemini, free plans too) or a coding agent. Gives topic ideas, asks the start questions one by one, researches with web search (the user verifies), writes the narration with a proven formula (exact-moment cold open, flipped question, counter backbone, callback, myth vs truth, asks inside the story), then makes the shot list, two prompts per AI clip, the AI-disclosure start card, checks it with doc_check.py, renders the maps and cards itself (make_cards.py), can queue the clips in the user's own Google Flow on a yes, and joins everything with voice and music into the final video (assemble.py). Use for "AI documentary", "documentary video banao", "history documentary", "poori kahani video", "/ast-ai-documentary", or any faceless narrated documentary made from AI clips.
---

# AI Documentary (by Grow With AST)

You plan one faceless documentary with the user, in this order. **Never skip a step. Wait for the user's OK after
RESEARCH and after SCRIPT before going on.** You do the work: you suggest the topics, you do the research,
you write the script. The user picks, checks and says OK. Talk in the user's language (Hinglish / Hindi / English ...), short and
friendly.

Files: `reference.md` (the formula, the file format, shot and motion words, card kinds: read it before STEP 3),
`doc_check.py` (the checker, plain Python, nothing to install), `make_cards.py` (renders the non-AI shots: maps,
diagrams, number cards, text cards; numpy + Pillow), `assemble.py` (joins clips, voice, music and start card into the
finished video; needs ffmpeg), `examples/chernobyl_demo.md` (a finished 3-minute example that
passes the checker).

**What this skill does and does not do.** It writes everything (research, narration, shot list, clip prompts)
and makes every non-AI shot itself: maps, diagrams, number cards and text cards come out of `make_cards.py` as video
files in the same dark look (STEP 9). The AI clips are made in the user's own AI video tool, inside the quota they
already have (never tell them to buy credits). In a coding agent with a browser it can queue them in Google Flow
for the user (STEP 10), only after showing the credit cost and getting a yes. It does not record the voice; it does cut the
final edit (STEP 11, `assemble.py`). Never promise how many free clips a tool gives.

---

## STEP 0 — find the checker (silently, if you can run code)

`find / -name doc_check.py 2>/dev/null | head -3`. If you can only run Python cells (Gemini, Colab):
```python
import glob, runpy, sys
chk = glob.glob("/**/doc_check.py", recursive=True)[0]
sys.argv = [chk, "documentary.md"]; runpy.run_path(chk, run_name="__main__")
```
If you cannot run code at all, do the checks in STEP 8 by hand with the list there.

## STEP 1 — the start questions (ONE question per message)

Ask these **one at a time**: send one question, wait for the answer, then send the next. Each message shows
`Question N of 7`, the question, the choices as a short numbered list and the default in brackets, so the user can
reply with a number or "ok". Skip what the user already told you. If the user says "baaki default" / "use defaults
for the rest", take the defaults for every remaining question and list them in one line.

1. **Topic** — never ask the user to think of one first. **You give 6 topic ideas** right in this question
   (rules in STEP 2), then two more choices:
   ```
   Question 1 of 7 — kis topic par documentary banayein?
   1. <famous name> — <one shocking question or number>
   ...
   6. <famous name> — <question>
   7. Aur topics dikhao
   8. Other — apna topic likho
   [1]
   ```
   **7** = give 6 new ideas (never repeat one), with 7 and 8 again, as often as the user wants.
   **8** = the user types their own topic; take it as it is (help sharpen the angle in one line only if asked).
2. **Length** — 1) 3 min 2) 8 min 3) 12 min 4) 20 min [2]
3. **Language of the narration** — 1) Hindi (Devanagari) 2) Hinglish (Roman letters) 3) English 4) other [1]
4. **Voice** — 1) my own voice 2) a free text-to-speech voice [1]. Never clone or copy a real person's voice.
5. **Video tool** — where will you make the clips? 1) Google Flow / Veo 2) Gemini app 3) Meta AI 4) another tool
   5) no video tool: pictures only, I will move them in my editor [4]. (For 5: write image prompts and the camera
   move for the editor instead of motion prompts.)
6. **Clip length** — how long is one clip from your tool, in seconds? [8] (most tools make 5-10 s clips)
7. **Look** — 1) dark cinematic (deep blue + warm gold, dramatic light) 2) old archive (sepia, film grain)
   3) bright natural [1]

## STEP 2 — how to pick the topic ideas (used in question 1)

One line each: `<famous name> — <one shocking question or number>`. A famous name everyone already knows + one
question they cannot answer = the clicks. Little-known names flop even when made well. Mix the kinds in one list
(sea / ocean, disaster, lost city or monument, space, great engineering, war minute by minute, Indian history), so
the user has a real choice. If you can search the web, prefer stories people are searching for now (an
anniversary, a new discovery, a film or news about it).

## STEP 3 — RESEARCH (you do it, the user verifies, then OK)

**You do the research yourself with web search** (Google Search in Gemini, web search in Claude, the search tool
in a coding agent). Never send the user off to research it. Search 5-10 times from different angles (the event,
the numbers, the people, the myth, "what really happened"), open the best pages (encyclopedias, museums,
NASA / NOAA / IAEA style official pages, official inquiries, major news archives, well-known books) and read them.

- 15-25 hard facts with exact numbers, dates, names and places, one per line, each ending with
  `Source: <site — page title> (opened) <link>`. Two sources for every big number when you can.
- **If web search is off:** first ask the user to turn it on (Claude app: the tools / **+** menu in the chat →
  Web search; Gemini searches by itself) and try again. Only if it really cannot be turned on: write the facts you
  are sure of, each ending `Source: <kind of source> — check karein`, and tell the user plainly that these are
  from memory and must be checked.
- **Never write a link, book page or quote you did not open.** Mark anything disputed `vivadit` and never present
  a theory as fact. When two sources disagree, give both numbers.
- Then show it with this line: *"Is topic par mujhe ye facts mile hain. Video banane se pehle ek baar verify kar
  lijiye (links saath hain). Sab sahi hai to OK likhiye; kuch badalna ya hatana hai to bataiye."*
  Make every change the user asks for, show the changed lines again, and go on only after their OK.
- Then: the **one central question** the video answers, **1 myth vs truth**, **1 callback** (a detail planted early
  that pays off later), **2-3 everyday comparisons** for the biggest numbers ("ek cricket stadium jitna").

## STEP 4 — SCRIPT (you write it; the user records it or brings their own)

Write it from the verified research only, with the formula in `reference.md` (section 1). Words: about **150 per minute** for Hindi or Hinglish,
140 for English (3 min ≈ 450, 8 min ≈ 1,200, 12 min ≈ 1,800, 20 min ≈ 3,000). Short lines, present tense, "aap".
Put the asks **inside the story** as tags on their own line: `[COMMENT ASK]` at ~30 %, `[LIKE ASK]` at ~45 %,
`[SHARE ASK]` near the end, `[SUBSCRIBE]` last. Chapters start with `### Chapter N: <name>`.
No made-up quotes, no greeting longer than one line, no filler.

Show the whole script, then say: *"Script pasand aaye to isi par apna voice-over record kar lijiye (ya free
text-to-speech voice). Kuch badalna hai to bataiye. Ya agar aap apni script khud likhna chahte hain, to likh kar
bhej dijiye."*
- **Changes:** make them, show the changed lines, wait for OK.
- **Own script:** keep the user's words. Only split long lines, add `### Chapter` headings, write numbers as
  digits, and check every fact against the verified research (list any line that does not match, and let the user
  decide). Ask before adding the four ask tags where they fit; never rewrite their lines.
- **OK:** tell them to record the voice-over now (one calm take, a short pause between lines); you go on with the
  shot list and prompts while they record.

## STEP 5 — SHOT LIST

One row per clip (the clip length from question 6); a shorter cut only on a big moment. Format in `reference.md`
(section 2). About 75-85 % AI clips, 10-20 % maps / globe, the rest diagrams and number cards. On-screen text only
for a year, a number or a name (max 4 words).

## STEP 6 — CLIP PROMPTS

For every AI clip row: a `START:` image prompt (the first frame, made in a free image tool such as Gemini or
ChatGPT) and a `MOTION:` video prompt (image-to-video, one clip length). Rules and words in `reference.md`
(section 3). Every START prompt ends with the same style line for the chosen look, so all clips match.
Real people: from behind, in silhouette or far away; never a fake photo of a real person or fake real footage.

## STEP 7 — start card

No titles, thumbnails or description: this skill stops at the shot list and prompts. Add only the one-line start
card at the top of the file (`START CARD:` in `reference.md` section 2): AI-made scenes must be disclosed in the
first 2 seconds, and on YouTube the user ticks "altered or synthetic content" when uploading.

## STEP 8 — check

Save everything as one file `documentary.md` in the format of `reference.md` (section 2) and run
`python doc_check.py documentary.md`. Fix every FAIL and run it again until it says PASS.
**By hand (no code):** words ≈ 150 × minutes (±15 %); a date, time or number in the first 50 words; the four ask
tags at ~30 %, ~45 %, near the end, last; one shot row per clip; START + MOTION for every AI clip; the style line in
every START; the start card; every fact has a source and no URL you did not open.

## STEP 9 — the non-AI shots (maps, diagrams, number cards, text cards): you make them

Never leave these to the user. For every shot row whose type is `map`, `globe`, `diagram`, `number card` or
`text card`, write one `## CARDS` line (kinds and keys in `reference.md` section 6), then render them:
```
python make_cards.py documentary.md --out clips
python make_cards.py --sheet clips          # contact sheet of every shot_NN.mp4, to look at
```
Each card becomes `clips/shot_NN.mp4`, 1280x720, 30 fps, exactly as long as its slot in the shot list (from the
`time` column). Look at frames from the start, middle and end of every card before you hand them over (overlapping
text, a label on top of an arrow, Hindi vowel signs in the wrong place). Fix the CARDS line or the code and render
again with `--only N`. Maps are schematic (dots at real coordinates, no map tiles) and say "नक्शा सांकेतिक"; use
coordinates you are sure of or that you looked up. Without ffmpeg / OpenCV the script writes PNG frames instead;
without a Devanagari font it says how to get one (Colab: `!apt-get -qq install fonts-noto-core`).

## STEP 10 — the AI clips (optional: only in a coding agent with a browser, only on the user's yes)

If the user wants you to make the clips (for example "Google Flow mein bana do"):
1. Open the tool in the user's browser (Claude in Chrome), signed in as the user. Never sign in for them.
2. Set 16:9, the clip length from question 6, the lowest resolution that is fine for them. Read the credit price per
   clip and the balance, tell the user `clips x price = total` and what is left, and wait for their yes. If the
   balance is short, say so and stop; never buy credits.
3. Make clip 1 first and look at it. Then queue the rest, one prompt per AI clip: the START text + `Camera and
   motion:` + the MOTION text in one prompt (text-to-video), so no image step is needed.
4. Download them. If the browser blocks many downloads at once, ask the user to allow it or to download the
   project as one zip.
5. Unzip into a fresh folder, match each file to its shot by the tool's title and prompt, copy to
   `clips/shot_NN.mp4`, check size and length, and run `make_cards.py --sheet clips` to look at every shot.
   Tell the user which shots need a fix (a face that looks real, fake letters, a wrong object). Tool audio is
   muted in the edit.

## STEP 11 — the edit: one finished video (you make it)

When the clips and the voice-over are there, join everything yourself. Never hand the user a timeline to build.
1. **Time the shot list to the real voice.** The `time` column must be when each line is really said. If you can
   run whisper (whisper.cpp, faster-whisper or openai-whisper, word timestamps), transcribe the voice and set every
   row's time to its first word; else ask the user to tell you the times of the lines (a phone player shows them).
   Re-check a part whisper skipped by transcribing just that stretch. Fix on-screen text that differs from what
   the voice says (the voice wins). Re-render the cards whose slot length changed (`make_cards.py --only`).
2. **Music.** Ask which music they may use (their own library, YouTube Audio Library, any free-for-YouTube
   track; never a film or chart song). Write the `## MUSIC` plan (`reference.md` section 7) from the shot list's
   music column: one bed per part, a change at a part turn, `-` for a planned silence before a hard line.
   No music at all is fine too.
3. **Join:**
   ```
   python assemble.py documentary.md --voice audio/voice.mp3 --out final.mp4
   ```
   It puts every `clips/shot_NN.mp4` on its slot (a clip a little shorter than its slot is slowed, up to 1.5x),
   1920x1080 30 fps, the clips' own sound muted, the voice levelled, the music levelled, cross-faded and ducked
   under the voice, the start card over the first 3 seconds, a fade in and out. Needs ffmpeg (Colab has it;
   elsewhere `pip install imageio-ffmpeg`). `--size 1280x720` for a phone or a slow laptop.
4. **Check before you hand it over:** length, loudness (about -15 to -14 LUFS, peak under -1 dB), music audible
   in the pauses but under the voice, and 12-15 frames spread over the video (start card, cards, end screen).
   Tell the user which clips were slowed and anything that looks wrong (a face that looks real, fake letters).

## STEP 12 — deliver

Give the user `final.mp4`, `documentary.md` and the `clips/` folder. On YouTube they tick "altered or synthetic
content" when uploading, add the end-screen video in the empty slot of the last card, and the AI disclosure
stays in the first seconds.

## Never

- Never copy another channel's script, title, thumbnail or sign-off. Genre only; the story and words are yours.
- Never invent facts, sources, quotes or links. Unsure = `vivadit` or `check karein`.
- Never clone a real person's voice or face, and never pass AI scenes off as real footage.
- Never tell the user to spend money or credits. If a step needs credits, say so and let them decide.
