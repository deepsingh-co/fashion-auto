# cartoon-shorts-kit

A free kit for making vertical animated story shorts with Claude: flat 2D "card" characters inside a painted 3D world,
built in code with **three.js** and turned into video by **Remotion**.

It has four parts:
- **a skill** (`SKILL.md` + `references/`) that walks Claude through the whole short: script, production sheet, set, characters, animation, camera, review, checkers, render;
- **a character system** (`kit/character/`): a 3D skeleton with planted feet under a flat drawing, clothes that turn on an invisible cylinder, a face shade that follows the light, staged face changes, mouths from word timings;
- **an example scene** (`examples/pirate_ship/`): 10 seconds on the deck of a sloop at sea, two characters, one continuous camera;
- **checkers** (`checkers/`) that measure the camera and every contact and say PASS or FAIL, plus tools for sound (`audio/`).

![The example scene, frame 120 at 540x960](docs/example_still.jpg)

## What you need
- **Claude Code** on a paid Claude plan. A whole short uses a lot of usage: on smaller plans expect fewer shorts per week.
- **Node.js 18 or newer** (the kit was tested with Node 26) from https://nodejs.org. To check, open a terminal and type `node -v`.
- **About 1 GB of free disk** (dependencies ~300 MB, Remotion's browser ~300 MB once unpacked, assets 20 MB) and an internet connection for the setup.
- **A computer with 8 GB of RAM or more** (rendering the example used ~3 GB). A graphics card makes renders much faster;
  Remotion renders every frame in a headless browser. Tested on Windows 11; macOS and Linux should work but were not tested.
- **The voice is yours**: record it or use a voice tool you have the rights to. The kit has no voices, music or sound effects.
- Only for sound and the video checker: **Python 3.10+** with `pip install numpy scipy pillow` (optional: `soundfile`, `faster-whisper`) and **ffmpeg** on the PATH.

## Get it working in 3 steps (Claude Code)

### 1. Put the folder in your skills folder
Download the kit as a ZIP (on GitHub: the green **Code** button → **Download ZIP**) and unzip it.
GitHub names the folder `cartoon-shorts-kit-main`: **rename it to `cartoon-shorts-kit`**. Then move it into your skills folder
(create the `skills` folder if it does not exist):
- Windows: `%USERPROFILE%\.claude\skills\cartoon-shorts-kit\` (type it like that in the File Explorer address bar)
- macOS and Linux: `~/.claude/skills/cartoon-shorts-kit/`

Check: the file `SKILL.md` must be directly inside `cartoon-shorts-kit`, not one folder deeper.
(The `.claude` folder is hidden: on Windows type the path above in the File Explorer address bar; on a Mac press Cmd+Shift+. in Finder.)

Or do step 1 in a terminal, with the ZIP in your Downloads folder:
- Windows (PowerShell):
  ```
  Expand-Archive "$HOME\Downloads\cartoon-shorts-kit-main.zip" "$HOME\Downloads"
  New-Item -ItemType Directory -Force "$HOME\.claude\skills"
  Move-Item "$HOME\Downloads\cartoon-shorts-kit-main" "$HOME\.claude\skills\cartoon-shorts-kit"
  ```
- macOS and Linux (if Safari already unzipped it, skip the first line):
  ```
  unzip ~/Downloads/cartoon-shorts-kit-main.zip -d ~/Downloads
  mkdir -p ~/.claude/skills
  mv ~/Downloads/cartoon-shorts-kit-main ~/.claude/skills/cartoon-shorts-kit
  ```

### 2. Run the setup steps (once, about 2 minutes plus downloads)
The skills folder holds the instructions. You make your shorts in a **working copy** of the kit, here called `my-shorts`.
Open a terminal (Windows: **PowerShell**; Mac: **Terminal**) and paste these lines one by one.

**Windows (PowerShell).** Type `npm.cmd`, not `npm`: on a new PC PowerShell blocks `npm` ("running scripts is disabled").
```
Copy-Item -Recurse "$HOME\.claude\skills\cartoon-shorts-kit" "$HOME\my-shorts"
cd "$HOME\my-shorts"
npm.cmd install
npm.cmd run fetch-assets
npm.cmd run typecheck
npm.cmd run check
npm.cmd run still
```

**macOS and Linux (Terminal).**
```
cp -R ~/.claude/skills/cartoon-shorts-kit ~/my-shorts
cd ~/my-shorts
npm install
npm run fetch-assets
npm run typecheck
npm run check
npm run still
```

What each line does and what you should see:
| Command | What it does | What you see when it works |
|---|---|---|
| `install` | downloads the software the kit uses (~80 MB download, ~300 MB on disk, under a minute) | `added 278 packages`. Warnings about "vulnerabilities" or "install scripts" are normal: **do not** run `npm audit fix --force`, it changes the versions the kit was tested with. |
| `run fetch-assets` | downloads 6 free CC0 files from Poly Haven (~20 MB) into `public/` | six lines starting with `downloaded` |
| `run typecheck` | checks the code | two lines with the command and nothing else (= 0 errors) |
| `run check` | measures the example's camera and contacts | a list of checks and, last, `RESULT: PASS` |
| `run still` | renders one test frame. **The first time it also downloads Remotion's browser (~125 MB)**: let it finish | `out/test.png`: two cartoon sailors on a ship's deck at sea, with a caption |

Optional: `run render:test` renders the whole 10 s example at 540x960 to `out/test.mp4` (under a minute with a graphics
card), and `run studio` opens the example in your web browser, where you can scrub through it. The flicker checker for
videos is explained in `examples/pirate_ship/README.md`.

### 3. Ask for a short
Start Claude Code **in the `my-shorts` folder** (in the same terminal: `claude`) and ask:
*"Use the cartoon shorts kit to make a 60-second short about …"*.
Claude stops four times for your okay: the idea, the script (then you record the voice), one still of the set, and the
final video. Each short is built in its own folder, `shorts/<name>/`, and renders on your computer.

## If something goes wrong
| You see | Do this |
|---|---|
| `npm.ps1 cannot be loaded because running scripts is disabled` | Windows PowerShell: type `npm.cmd` instead of `npm` (and `npx.cmd` instead of `npx`). |
| `'node' is not recognized` / `command not found: npm` | Node.js is not installed, or the terminal was open before you installed it: install it and open a new terminal. |
| `ENOENT ... package.json` | You are not in `my-shorts`: run the `cd` line again. |
| `FAILED ... (download it by hand from ...)` in fetch-assets | Download that file by hand (table below) and run `fetch-assets` again: it skips the files you already have. |
| `npm run check` ends in `RESULT: FAIL` | Read the line marked FAIL: it names the frame and the number. In your own short, ask Claude to fix that number. |
| The first `still` seems stuck | It is downloading the browser (~125 MB). If it fails: `npx remotion browser ensure` (Windows: `npx.cmd remotion browser ensure`). |
| Yellow lines `THREE.WebGLRenderer: Texture marked for update but no image data found` | Harmless: a texture was asked for before its file finished loading. Ignore them. |
| `A delayRender() "skies and textures" was called but not cleared` or a WebGL / GPU error | The 3D scene could not use your graphics card. In `package.json`, change `--gl=angle` to `--gl=swangle` and `--concurrency=2` to `--concurrency=1` (it then draws with the processor, much slower: 30 test frames took ~65 s instead of a few seconds). |
| Claude does not use the kit | Check that `SKILL.md` is at `.claude/skills/cartoon-shorts-kit/SKILL.md` and say "use the cartoon shorts kit". |

## claude.ai (no Claude Code)
Make a ZIP of the skill folder **without** `node_modules/`, `public/` and `out/`, so that `SKILL.md` sits in the folder at the
top of the ZIP. In claude.ai open **Settings → Capabilities**, turn on code execution, and under **Skills** choose
**Upload skill** (menu names can change; look for "Skills"). There Claude can write the idea, the script, the production
sheet and the code, and run the checkers; the video itself still renders on your computer with the steps above.

## Folder structure
```
cartoon-shorts-kit/
├── SKILL.md                  the skill Claude follows, step by step
├── references/               measured rules per step (script, look, characters, acting, camera, sound, known errors)
├── kit/
│   ├── character/            skeleton.ts, build.ts, paint.ts, motion.ts, hats.ts, props3.ts, debug.ts, Character3.tsx
│   └── *.ts                  set toolkit: light, sea, ink, painted wood, materials, builder, rope, cloth
├── examples/pirate_ship/     layout.ts (numbers), cast.ts, acting.ts, ship.ts, props.ts, lights.ts, world.ts,
│                             PirateShip.tsx, Root.tsx, index.ts, checks.ts
├── checkers/                 camera_check.ts, contacts.ts, flaw_scan.py, hit_scan.py, cam_dump.cjs
├── audio/                    voice_prep.py, sound.py, sfxlib.py, loudness.py
├── scripts/fetch_assets.mjs  downloads the CC0 assets
├── docs/example_still.jpg    what `npm run still` should give you
├── package.json, package-lock.json, tsconfig.json
└── LICENSE, LICENSE-mr-omi, NOTICE.md
```
Your own shorts go in `shorts/<name>/` inside the working copy.

## Free assets (CC0, downloaded, not included)
`npm run fetch-assets` downloads them from Poly Haven (https://polyhaven.com, CC0). To get them by hand, open each page,
download the size shown and save it with the name in the last column:

| Asset | Page | Size | Save as |
|---|---|---|---|
| Rough Linen (diffuse, normal GL, roughness) | https://polyhaven.com/a/rough_linen | 1k JPG | `public/tex/rough_linen_col_1k.jpg`, `rough_linen_nor_1k.jpg`, `rough_linen_rough_1k.jpg` |
| Kloppenheim 06 (Pure Sky) | https://polyhaven.com/a/kloppenheim_06_puresky | 2k HDR | `public/sky/kloppenheim_06_puresky_2k.hdr` |
| Rogland Moonlit Night | https://polyhaven.com/a/rogland_moonlit_night | 2k HDR | `public/sky/rogland_moonlit_night_2k.hdr` |
| Spruit Sunrise | https://polyhaven.com/a/spruit_sunrise | 2k HDR | `public/sky/spruit_sunrise_2k.hdr` |

## Honest limits
- **It is not a one-click video maker.** Your first short will look like the example scene, not like a channel's thirtieth video. Quality comes from rounds: measure, fix, check.
- **The checkers warn, they do not fix.** They measure and print PASS or FAIL with a number; you (or Claude) change the numbers and run them again.
- The example is one 10 s shot, not a whole short. A short is many shots like it, cut to the voice.
- No voices, music or sound effects are included. Build your own CC0 sound library (`audio/sfxlib.py` indexes it).
- Rendering uses your computer. Measured on a PC with an RTX 3060 Ti (8 GB), an i5-12400F and 16 GB of RAM: one test frame
  in ~25 s (most of it is preparing the code) and the 10 s example at 540x960 in ~25-30 s, using ~3 GB of RAM. Without the
  graphics card (`--gl=swangle --concurrency=1`) 30 frames took ~65 s, so the example takes several minutes. A full 60 s short at 1080x1920 with your own,
  bigger sets takes much longer: the skill renders 10 frames first and tells you the total before the full render.
- Characters, stories and designs must be your own. Study a style by measuring it; do not copy anyone's frames, characters or scripts.

## Credits
Started from Mr omi's free MIT skill **Claude Animated Shorts**; his licence is in `LICENSE-mr-omi`. Thank you!
Details, asset credits and the licences of the software it uses are in `NOTICE.md`. This kit is MIT (`LICENSE`).
