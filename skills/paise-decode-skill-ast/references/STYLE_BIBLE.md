# Indian money-explainer style: measured style bible

Measured 2026-11-27 from 2 reference long-form explainers (3840×2160, 60 fps, AV1; 737 s and 767 s).
The reference videos, proxies, stills, CSVs and contact sheets are NOT part of this skill (study only, never
redistributed); only the measured numbers are kept, in `references/data/*.json`. To measure your own references, see
"Re-measuring" in README.md.
Numbers in `references/data/*.json` come from `scripts/analyze_ref.py` and the still/60 fps measurements.

Tags: **[M]** measured by code · **[E]** estimated by eye from stills / 60 fps strips · **[D]** our default.
Pixel sizes are given at **1080p (16:9)**; 9:16 (1080×1920) uses the same pixel sizes for UI (cards, pills, HUD,
dots) and wraps the hero type to the narrower width [D].

**Genre only.** Never name, tag or imitate the reference channel in anything public (titles, captions, end card,
description). Never reuse its scripts, characters, mascot designs, frames, logo or end card. The CTA is the user's
own channel line, or no channel line.

---

> **v3 (2026-11-28): the default look follows the 1.1M-view reference** (§8): **no background dots**, smooth
> gradient backdrops, true 3D iso dioramas and glossy 3D characters (three.js), ruled-notebook cards, VS split boards,
> status pills. The dot grid below (Look A) is kept only as an opt-in legacy flag (`"dots": true`).

## 0. The style in 12 lines
1. Two looks, one grammar. **Look A "canvas"** (ref 2: 98 % of frames): one endless warm-cream dot-grid board, the camera glides and whips across it, props and cards live on it. **Look B "boards"** (ref 1): hard cuts between full-bleed colour boards (red, sunflower, green, blue, orange, indigo, black) carrying one giant line or number, mixed with pastel mascot scenes, isometric 3D sets and paper notes. Most videos mix both.
2. Canvas: `#F1EBE6` with a soft peach glow `#F4DBCA` [M]. **v3 default: dot-free.** Legacy opt-in: `#DDD4CE` dots (r 3.3 px, every 90 px).
3. Statement boards: indigo radial `#3A2B72 → #241C4A`, white Inter-Black-style caps, one keyword in sunflower `#FDC83F`, a smaller second line, a wide-tracked mono kicker line [M].
4. A top-right money HUD card ("HAATH MEIN ₹1") follows the money through the story and ticks on every change [M/E].
5. Headlines on the canvas: top-left, bold wide grotesque, words pop one by one, one or two words in a filled pink/orange pill [E].
6. White floating cards (radius 0.20 × height, soft shadow falling straight down) with a title, a sparkle/icon and a grey sub-line [M].
7. 2.5D props with soft gradients and contact shadows: blob mascots, simple people, coins, notes, chairs, barriers, signs; each tagged with a cream pill label in condensed red caps [E].
8. Something changes every **1.7–2.4 s** (median, residual after removing the camera move) [M].
9. Cuts: 14.8/min in the boards look, 2.7/min in the canvas look (median shot 3.6 s vs 7.8 s) [M].
10. Camera: **busy**: a whip every ~1.2 s (canvas) / 0.6 s (boards) hold, each ~0.45 s over half a frame or more at ~9,400 px/s peak; 10–14 whips a minute, plus a slow creep-in between [M, 60 fps].
11. Voice: Hindi, second person ("tum"), 150–156 words/min, starts within 0.2 s, paradox-number hook [M].
12. Sound: dense master −17 LUFS, LRA 2 LU; bed 21–26 dB under the voice; ~34 short SFX transients per minute [M].

---

## 1. Pacing and joins
| Measure | Ref 1 (boards) | Ref 2 (canvas) | Source |
|---|---|---|---|
| Visual changes / min | 29.0 | 19.7 | [M] `ref_v*_summary.json` |
| Median gap between changes | **1.7 s** | **2.4 s** | [M] motion-compensated residual > 2.0 |
| p90 gap | 3.7 s | 5.5 s | [M] |
| Longest gap | 16.1 s | 14.7 s | [M] (long form; shorts target ≤ 6 s [D]) |
| Hard cuts / min | 14.8 | 2.7 | [M] colour-histogram break |
| Median shot | 3.6 s | 7.8 s | [M] |

Join types seen [E from 60 fps strips, `analysis/clips60/`]:
- **Cut** (most common in Look B), often onto a colour board with an impact hit.
- **Wipe/slide**: the next board slides in from the right with a thin white leading edge; edge travels the frame in **~9 frames (0.15 s), expo-out** [M `motion_60fps.json` wipe_red_left_edge].
- **Whip pan** on the canvas: ~**0.35–0.4 s** of heavy directional blur, then the new area settles [E, v2 318 s, frames 174–198].
- **Zoom-through**: the statement board scales up and fades into the next scene in ~0.2 s [E, v1 431 s, f150–162].
- **Push-in** into an isometric set, motion-blurred for ~5 frames [M v1 431 s blur frames 189–193].

## 2. Surfaces and colour
| Surface | Colours | Source |
|---|---|---|
| Cream canvas | bg `#F1EBE6`; dots `#DDD4CE`, r **6.5 px @4K = 3.3 px @1080p**, pitch **181 px @4K = 90.5 px** | [M] FFT autocorrelation + blob NN distance (scorer re-measures 90.6) |
| Canvas glow | `#F4DBCA` at (0.45 W, 0.39 H), half-strength radius 0.18 W; drifts slowly | [M] |
| Indigo statement | edge `#27204F`/`#241C4A`, top `#342A63`, centre ~`#3A2B72` | [M] edges, [E] centre (text covers it) |
| Colour boards (edge) | red `#CC2A30`, sunflower `#F5B61A`, green `#1A956A`, blue `#1D4DB0`, orange `#E2580F`, maroon `#7A1020`, black `#0F0E14`; centre ≈ edge +12–15 % lighter (radial) | [M] border clusters + stills |
| Pastel mascot scenes | lavender `#DFD5F5` edge → `#F2ECFD` centre; soft blobs lavender/pink/yellow/blue | [M] |
| Warm quote / paper | peach `#FDEBD6`–`#FEF4E7` | [M] |
| Time share | ref 1: colour boards 30 %, black 22 %, pastel 18 %, indigo 12 %, sets 10 %, cream 5 %, slate 3 % · ref 2: cream 98 % | [M] border classifier |

Accents: statement yellow `#FDC83F` [M], pill pink-red `#E8265E` / barrier stripe `#FE3A59` [M], orange `#F26B21` [E], green `#2FB36A` [E], ink `#141414` [M], card sub-text `#6C6663` [M].

## 3. Camera, props and motion
### 3.1 Camera [M at 60 fps, `scripts/camera_moves.py`, `references/data/ref_v*_camera_moves.json`]
**Correction (2026-11-27):** the first pass measured the camera on a 10 fps proxy. At that rate a fast pan moves one
dot-grid pitch per frame and the periodic grid aliased it to ~0, so it reported "pans are rare". Re-measured every
frame at 60 fps with each frame's flow seeded by the previous motion (validated on the 318 s whip: 1,628 px in 0.45 s).

| Measure | Ref 2 (canvas) | Ref 1 (boards) |
|---|---|---|
| Camera moves / min | **21.1** | 44.2 |
| Whips / min (peak > 1,500 px/s) | **9.7** | 14.2 |
| Slower pans / min | 1.9 | 3.2 |
| Pan / whip length (p25 / p50 / p75) | 0.37 / **0.45** / 0.47 s | 0.23 / **0.43** / 0.72 s |
| Distance per pan (p50 / p75 / p90) | **1,034** / 1,675 / 2,092 px (≈ 0.54 / 0.87 / 1.1 frame widths) | 388 / 1,031 / 1,591 px |
| Peak speed (p50 / p90) | **9,400** / 17,400 px/s | 3,900 / 16,200 px/s |
| Hold between moves (p25 / p50 / p75) | 0.42 / **1.2** / 3.45 s | 0.17 / **0.57** / 1.3 s |
| Share of time the camera is moving | 14 % | 27 % |
| Pan direction | 85 % horizontal | 55 % vertical |
| Speed profile | fast start, peak at ~40 % of the move, long settling tail (engine ease `cam`) | peak at ~25–30 % |

Units: px at 1920×1080, flow coverage 98.5–99.4 % of frames. Between moves the frame still creeps in (zoom
moves median 0.5–0.7 %), so the rhythm is **hold ~1 s → whip ~0.45 s over half a frame or more → hold**.
Engine defaults: `autocam` scenes whip to each new prop group as it lands (0.45 s, ease `cam`), 3 % push during holds,
plus a 1.2 %/s creep and a slight float [D]; motion blur samples follow the smear length so whips read as smears.
Target for a 30 s reel: ~10 camera events (≈ 20/min) [D from 21–44/min].

### 3.2 Entrances [E from 60 fps strips unless marked]
- Cards and pills: small pop (scale ~0.6 → ~1.05 → 1 over ~0.4 s); on the canvas many cards are already in place and arrive *with the camera* (v2 318 s: the "State" cards keep a constant 188 px width while the whip lands) [M].
- Statement words: one word at a time, synced to the voice, ~0.1–0.4 s apart; each word rises ~20 px and fades in over ~6 frames.
- Mascots: hop in place (alternating), squash slightly on landing, contact shadow shrinks while airborne [E v1 0:10]; coins drop in a row above them.
- People: walk / hop in rows; barrier arms lower; signs pop.
- HUD value: changes in steps on the beat (frames 49, 64, 120 of the v1 0:09 clip, i.e. 0.25–0.9 s apart) [M]; the engine eases a 0.55 s count and flashes red (down) / green (up) [D].

### 3.3 Props and cards [M where numbers given]
- Card: 756×300 px @4K = **378×150 @1080p**; corner radius **0.20 × height** (62 px @4K); title `#141414` wide grotesque, sub `#6C6663` geometric sans.
- Card shadow falls straight down: luma drop below the card 57 at 10 px, 37 at 40 px, 13 at 90 px, ~3 at 180 px (4K) → engine `0 3 8 / 10 %` + `0 20 44 / 20 %` at 1080p. Side drop only 10 → small x spread.
- Pills: cream `#FBF6EF` capsules, condensed bold red caps (`#D1213F`); 228×80 px @1080p with ~37 px caps [E from still].
- HUD card: ~330×152 px @1080p, radius ~21 px, cream `#FCF9F4`; label mono, tracked, grey `#4E4A57`; value navy `#1E1B33`, ~67 px caps [E].
- 2.5D look: gradient fills lit from the top-left, a white specular spot, soft oval contact shadow `rgba(59,42,42,.2–.3)`.

## 4. Type [E: families matched by eye; sizes M]
| Role | Our font (OFL) | Size @1080p 16:9 | Notes |
|---|---|---|---|
| Hero statement | **Inter 900**, tracking −3.5 % | caps **140 px** (≈193 px font), 80 % of frame width | [M] line 1 cap 281 px @4K |
| Second line | Inter 800 | caps **66 px** (≈91 px font) | [M] 133 px @4K |
| Kicker / foot line | **Geist Mono 600**, caps, tracking +0.30 em | caps **29 px** | [M] pitch 75 px vs glyph 36.5 px @4K |
| Canvas headline | **Archivo 900, width 125 %** | ~38 px caps (16:9); 70–76 px font in 9:16 | [M] rows 180–257 @4K |
| Pill tag | **Archivo 800, width 75 %**, +1.5 px | ~37 px caps | [E] |
| Card sub / body | **Poppins 500–700** | 40 px | [E] |
| Quote card | **Instrument Serif** (italic synthesised) | 92 px | [E] |
| Big number | Inter 900 + small unit in 36 % size | cap ≈ 13 % of frame height | [M] |

Captions: the references burn **no running captions**; text on screen is the designed type above. The bottom mono
"subtitle" lines are short punch lines, not transcripts (English small caps by default; Roman-Hindi on request).
House rule: never burn running captions unless the user asks.

## 5. Story and voice [M from local whisper transcripts]
- **150–156 words/min** (whisper word count after removing duplicated segments), first word at 0.16–0.24 s.
- Hook = a paradox with numbers in the first 5 s ("₹100 ka petrol → ₹3 → ₹1… phir bhi sabse badi gaadi unki").
- Second person, a relatable family scene, then the money traced step by step with the HUD, a "teesri cheez" reveal around 55–60 %, a contrast board ("A vs B"), a one-line lesson on a dark board, then the brand/CTA board.
- Our scripts follow the workspace script rules (Pain → Poke → Fix → Payoff → Recap → CTA) on top of this.

## 6. Sound [M]
| Measure | Ref 1 | Ref 2 |
|---|---|---|
| Integrated loudness | −17.0 LUFS | −17.0 LUFS |
| Loudness range | 2.1 LU | 2.0 LU |
| Voice − pause level | 25.6 dB | 21.2 dB |
| Pause share (≥ 18 dB under voice) | 2.5 % | 2.6 % |
| 2–8 kHz transients / min (SFX) | 33.8 | 34.6 |

Our mix: bed 22 dB under the voice (−24 dBFS RMS with no voice), ducked 3 dB more under speech, low-passed to
700 Hz and dropped 5 dB inside dark "impact" boards (the dark statement switch), SFX on every animated event.
Master −14 LUFS with a voice / −16 LUFS without, ceiling −1 dBTP [D: platform targets; refs sit at −17].

## 8. The 1.1M-view reference: the v3 look [M unless marked]
Studied 2026-11-28 frame by frame (720p 60 fps, 737 s; it is the same video as "ref 1" above, so §1–§6 pacing,
camera and sound numbers apply). Data: `references/data/ref_1.1m_scene_families.json`. Six scene families:

### 8.1 Isometric 3D dioramas (land plot → building reveal)
| Thing | Value |
|---|---|
| Camera | **orthographic**, elevation **41°**, yaw **15°** (solved from road edges at 10° and plot edges at ~112° in frame) |
| Tilt-shift | sharpness by height band (top → bottom): 0.02 · 0.18 · 0.51 · 0.85 · 0.96 · 0.96 · 1.0 · 0.98 · 0.38 · 0.29 · 0.14 · 0.09 → sharp band ≈ **25–70 %** of the height, top and bottom blurred |
| Palette | bg cream `#F9E6D2`, sand slab `#EFD2AB` / side `#E0B98E`, grass `#A7D084`, road `#4B424A`, yellow fields `#F1B029`, pink awnings `#E56085`, plot border glowing orange |
| Content | road with moving cars and trucks, lollipop trees, shops with striped awnings, a wedding pandal, a highlighted plot with a signpost ("1 BIGHA"), then a petrol pump (canopy, pillars, fuel islands, office) builds up on the plot |
| Labels | white status pills with a coloured dot, pinned to points in the 3D world |
| Light [E] | warm sun from the upper left, soft long shadows to the lower right, smooth matte clay shading |

### 8.2 3D characters on smooth dark / pastel backdrops
| Thing | Value |
|---|---|
| Night backdrop | radial: top `#191731`, corners `#1A1833` → `#0C0A19` (bottom), no dots |
| Bokeh | soft purple blobs `#31285D`, `#786DCC`, `#222251`, r ≈ 100 px @1080p; crescent moon top-right |
| Warm dark variant | `#2C1C1D` → `#130C0E` with red/orange bokeh (252 s) |
| Peach variant | `#FFF0DF` → `#FDE0C3` with yellow / pink bokeh (420 s) |
| Character | glossy clay figure: teal shirt `#1E908E` / highlight `#48AEAC` with a specular spot, skin `#CB8F6A`, dark trousers `#433948`, big white eyes `#FBF9F6`, blinks and looks around |
| Status pill | bottom-left: **649 × 64 px**, **102 px** from the left edge, **76 px** from the bottom (@1080p 16:9), white, coloured dot + wide mono caps |

### 8.3 Ruled notebook card on a tabletop
| Thing | Value |
|---|---|
| Tabletop | `#D7C5A9` (bottom `#D1BFA1`), smooth, no texture |
| Card | **1236 × 929 px** @1080p 16:9 (64 % × 86 % of frame), centred, tilted **−0.8°**, paper `#FFFCF6`, soft shadow |
| Ruling | blue-grey lines `#EDF0F4` every **90 px**, first at 96 px; pink margin `#F9D0D5` at **130 px** from the left |
| Ink | handwriting (Kalam / Caveat-like): dark `#221D28`, red `#E23643`, blue `#253C99`; ticks ✓, a red hand-drawn ring around the key number (₹0), strike-throughs |

### 8.4 VS split boards
| Thing | Value |
|---|---|
| Halves | split exactly at **50 %**; green `#1C9E71` (corner `#1A9269`) vs red `#D12F35` (corner `#BF2A2F`), or slate `#373342` vs green |
| Badge | white disc `#FFF9F4`, radius **97–102 px** @1080p, centred on the split at 52 % height, soft drop shadow, "VS" in navy; or an arrow → |
| Content | mono kicker above, giant number / words, a small line under, a ✓ / ✗ icon |

### 8.5 Colour boards and giant numbers
| Board | edge | lit centre / top |
|---|---|---|
| yellow | `#F5B416`–`#FECA42` | `#FED048` · text navy `#221B2F` |
| green | `#17825C` | `#1F986E` |
| red | `#7E1118` | `#99171F` (top), glow `#B81D28` |
| purple | `#392495` | `#4830B4` |
| blue | `#234BA7` | `#366AD1` |
| orange | `#D34F01` | `#E75D01` |
Board-to-board joins: the outgoing board smears sideways (4–6 frames) while the next slides in from the right in
**~9 frames (0.15 s)**; giant numbers count up with a horizontal smear on the digits (333 s: −₹0 → −₹934 → −₹3,827).

### 8.6 Phone UI on lavender bokeh
Backdrop lavender `#DFD5F4` → `#E4DDF6` with pastel blobs; phone frame `#1B1723`, screen `#F1EBFC`, **534 px** wide
@1080p, top at ~78 px, running off the bottom; mono kicker ("UPI · PAYMENT"), big number, small grey line.

## 7. Known gaps (say them)
- Only 2 references: ranges are the spread of two videos, not percentiles.
- Whip speed, entrance curves and HUD easing are eye estimates from 60 fps strips; spring overshoot could not be isolated automatically (cards arrive with the camera).
- Fonts are free look-alikes, not the originals.
- Both references are 16:9; every 9:16 layout number is derived [D].
- Isometric 3D sets, detailed characters and buildings are not drawn in code: use the prop prompts + cut-out path.
