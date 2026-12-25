# AI Documentary (by Grow With AST)

Plan a **faceless AI documentary** for YouTube (history, sea, space, disasters, mysteries, 3-20 min) with any AI
chat app. The AI first gives you 6 topic ideas (ask for more, or type your own), asks 6 more short questions one by
one (length, language, voice, video tool, clip length, look), then gives you:

1. **Research, done by the AI with web search:** 15-25 hard facts with the links it opened (never made-up links),
   the one central question, a myth vs truth, a callback and everyday comparisons. You verify them and say OK.
   (Turn on web search in your chat app.)
2. **Script:** the AI writes a documentary narration with a proven formula: an exact-moment cold open, a flipped question, a
   counter that drives the story, the asks placed inside the story, and a quotable last line. Like it? Record your voice-over on it. Or send your own script instead.
3. **Shot list:** one row per AI clip (8 s by default) with what moves, on-screen text, sound and music mood.
4. **Two prompts per clip:** a start-frame picture prompt (make it free in Gemini / ChatGPT) and a motion prompt
   (turn the picture into a clip in your AI video tool). One style line in every prompt, so all clips match.
5. **Start card:** the one-line AI disclosure for the first 2 seconds.
6. **Ready cards:** every map, diagram, number card and text card rendered as a video file by `make_cards.py`
   (pure Python: numpy + Pillow, ffmpeg if you have it), in the same dark look, each exactly as long as its slot.
7. **Clips in Google Flow (laptop + Claude Code with Chrome, optional):** the AI can queue every clip in your own
   Flow account after showing you the credit cost, then files each clip under its shot number.
8. **The finished video:** `assemble.py` times every shot to your voice-over and joins clips, cards, voice, a music
   bed that ducks under the voice and the start card into one 1080p MP4 (ffmpeg; Colab has it).

`doc_check.py` checks it all (length, cold open, ask positions, shot count, prompts, start card). Plain Python,
nothing to install. Example: `examples/chernobyl_demo.md` (3 min, passes).

You make the clips in your own AI video tool, inside its free quota, record the voice (or use a free text-to-speech
voice) and cut it in any editor. The skill never spends money or credits.

## Install

### Claude app (web, desktop, phone) — free plan too
1. Settings → Capabilities → turn on **Code execution and file creation**.
2. On GitHub: **Code → Download ZIP**, unzip it, and compress the inner `ast-ai-documentary` folder into a zip
   (phone: Files app → long-press the folder → Compress).
3. Customize → Skills → **+** → Upload a skill → choose that zip.
4. New chat: *"AI documentary banao"* or *"Make a documentary about Chernobyl"*.

### Claude Code (laptop)
Copy the folder to `~/.claude/skills/ast-ai-documentary/` and ask for a documentary.

### Gemini CLI / Antigravity
Put the folder in your project and say: *"Read ast-ai-documentary/GEMINI.md and make a documentary"*.

### Gemini app (phone) / Google Colab
Upload `SKILL.md`, `reference.md` and `examples/chernobyl_demo.md` to the chat and say *"follow SKILL.md"*. Gemini
then does the hand checks. To run the checker, upload `doc_check.py` to a Colab notebook and run
`!python doc_check.py documentary.md`.

## Honesty
Every video starts with the AI start card and is uploaded with YouTube's "altered or synthetic content" box ticked.
Facts come with sources; anything unsure is marked. Genre only: never copy another channel's script, titles or
thumbnails.
