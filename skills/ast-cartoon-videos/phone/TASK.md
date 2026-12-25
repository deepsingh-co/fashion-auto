# Gemini task mode (phone or web) — run ast-cartoon-videos in the cloud

Upload the repo zip (GitHub → Code → Download ZIP, or a release zip) to Gemini in **task mode**, then paste ONE of these prompts.

## A) Render the example film (R36, 88 s) — to test that it works
> Unzip the file I uploaded. It is the ast-cartoon-videos skill. Read SKILL.md and LESSONS.md. Then run `TEST=1 bash tools/render.sh` and show me a frame of the result; if it looks right run `bash tools/render.sh` and give me `engine/out/r36_never_stop_final.mp4`. Do not change any code.

## B) Make a new film with me
> Unzip the file I uploaded. It is the ast-cartoon-videos skill: read SKILL.md and LESSONS.md and follow them exactly. Ask me the start questions one by one. I will upload my voice-over when you ask for it.

## What the machine needs (the scripts install it)
- Node.js 18+ (`node -v`), internet for the first `npm ci` (~300 MB) and Remotion's headless browser (~125 MB).
- Linux libraries for the browser, if a `.so` is missing:
  `apt-get install -y libnss3 libdbus-1-3 libatk1.0-0 libatk-bridge2.0-0 libgbm1 libasound2 libxrandr2 libxkbcommon0 libxfixes3 libxcomposite1 libxdamage1 libpango-1.0-0 libcairo2 libcups2`
- Arial / Arial Black for the captions (else a similar font):
  `echo ttf-mscorefonts-installer msttcorefonts/accepted-mscorefonts-eula select true | debconf-set-selections && apt-get install -y ttf-mscorefonts-installer`
- For new films: Python 3 with `numpy` and `Pillow` (`pip install numpy pillow`), `ffmpeg`, and for word timings `pip install faster-whisper`.

## Time
No graphics card in the cloud → CPU renderer (`GL=swangle`, the default): about 1–3 s a frame → **45–120 min** for an 88 s film. `SCALE=0.5` for a quick 540x960 draft.
