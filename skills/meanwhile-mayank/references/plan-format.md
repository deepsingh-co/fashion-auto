# plan.json format

Two working examples: `example-plan.json` (voice-over, widgets) and `example-action-plan.json` (no voice-over:
a rigged character, a keyframed hand, a pose swap, a drip). **They only show syntax. Never copy their shots,
actions, positions or colours.** Design everything new for each video.

```json
{
 "ratio": "9:16",                 // 9:16 | 16:9 | 1:1 | 4:5
 "fps": 30,
 "images": "images",              // folder with 01…NN images
 "voice": "vo.mp3",
 "words": "words.json",           // from align.py
 "music": {"on": true, "mood": "curious", "level_db": -21},   // add "seed" only to keep a liked take
 "sfx":   {"on": true, "level_db": -14},
 "look": {
   "font": "anton",                                     // anton | bebas | oswald
   "text": "#FFF3DC", "glow": "#FFB347",                // line-1 colour, default glow
   "accents": {"a": ["#top", "#bottom"], "b": [...], "c": [...]},  // gradient pairs for line-2 styles
   "text_scale": 1.0,
   "word_stagger": 0.085,
   "grade": {"contrast": 1.06, "saturation": 1.08, "warmth": 0.03, "tint": 0.0, "gamma": 1.0,
             "vignette": 0.33, "grain": 0.02, "bloom": 0.1, "shadows": "#1a0f05", "highlights": "#fff2dc"}
 },
 "shots": [ { … one per shot, in order … } ]
}
```

## Shot
| key | meaning |
|---|---|
| `say` | **required**: the next exact words of script.txt covered by this shot (punctuation is ignored). The shot starts on its first word. |
| `bg` | `{"image": "03"}`, or `{"board": {"colors": ["#top", "#mid", "#bottom"], "texture": "lines|grid|paper|dots|none", "light": [x, y], "glow": 0.22}}`, or `{"color": ["#a", "#b"]}`. Add `"flip": true` to mirror an image. |
| `bg_blur` | constant background blur, as a fraction of height (0.004–0.012), for depth behind EL layers |
| `focus` | `"in"`: background starts soft and sharpens. `"out"`: it softens at the end. |
| `camera` | `{"zoom": [z0, z1], "pan": [x0, y0, x1, y1], "ease": "inout|out|linear", "shake": 0.002}`. Pan is a fraction of the frame. |
| `transition` | how this shot comes in: cut, whip_left, whip_right, whip_up, whip_down, zoom_blur, zoom_out, defocus, flash, slide_push, fade |
| `layers` | list of images (EL cut-outs, or any image as a card); see below |
| `widgets` | list of code-drawn graphics; see below |
| `particles` | `{"kind": "dust|sparkle|bokeh|snow|bubbles|embers", "n": 40, "color": "#hex", "opacity": 1}` |
| `text` | caption lines: `[{"t": "LINE ONE", "cue": "word"}, {"t": "PUNCH LINE", "cue": "word", "style": "a|b|c"}, {"t": "NEXT IDEA", "cue": "word", "new": true}]`. `new` starts a new caption block; `scale` resizes one line. |
| `sfx` | extra manual hits: `[{"name": "riser|boom|heartbeat|shimmer|…", "at": "word", "gain": 0.6}]` |

**Cues and `at`**: a word from this shot's `say` (`"hospital"`, or `"hospital#2"` for its second occurrence,
or a phrase), or a number of seconds after the shot starts.

## Layer
`{"image": "07", "x": 0.5, "y": 0.95, "h": 0.6, "anchor": "bottom|center|top", "in": "drop|slide_l|slide_r|slide_up|slide_down|toss|pop|grow|fade|none", "at": "word", "dur": 0.45, "out": "fade|slide_l|slide_r|drop|pop", "out_at": "word", "rot": 0, "float": 0.006, "move": [dx, dy], "scale_to": 1.05, "spin": 0, "flip": false, "shadow": true, "parallax": 1.0, "frame": "polaroid|card", "tape": true, "sfx": "impact"}`

- `h` / `w` = size as a fraction of the frame height / width. Positions are fractions of the frame.
- Green or blue screen images are keyed automatically (cut-outs are cached in `_cutouts/`).
- Fast entrances get motion blur automatically. Props landing on boards: `in: drop` + `shadow: true`.

### Action fields on a layer
- `keys`: keyframes `[{"t": 0, "x": 1.4, "y": 0.5, "rot": -8, "s": 1, "a": 1}, {"t": 0.7, "x": 0.8, "ease": "out|in|inout|linear|back"}, …]`.
  `t` is seconds from the shot start; any field you leave out carries over. When `keys` is set, the entrance defaults to none.
- `bones`: `[{"pivot": [u, v], "region": "above|below|left|right|all", "soft": 0.06, "box": [u0, v0, u1, v1], "angle": [[t, deg], [t, deg, "out"]], "wiggle": [amp, freq, t0, t1], "sway": [amp, freq]}]`.
  The pivot is a fraction of the cut-out (read it from `keyer.py --grid`). A positive angle is clockwise. List parent bones (hip) before child bones (neck).
- `breathe`: `{"amp": 0.012, "period": 2.8, "pivot_v": 0.78}` (chest rises above pivot_v).
- `swap`: `{"image": "06", "at": "word", "dur": 0.28}`: pose A → pose B (same framing), with a short smear.
- `match`: 0.25–0.4 (colour toward the BG light), `contact`: `{"w": 0.8, "opacity": 0.5, "h": 0.09, "dx": 0}` floor shadow,
  `blur`: 0.002 (depth of field), `parallax`: 1.0–1.25.

### Background extras
`"bg": {"image": "05", "crop": [x0, y0, x1, y1], "autotrim": true}`: crop a region (fractions), black bars removed automatically.

### No voice-over (music-only clips, demos)
Set `"voice": null` and give each shot `"dur": seconds`. Cues must then be numbers.

## Widgets (all take x, y, at, and "in": pop|fade|drop|none)
- `drip`: `{"size": 0.011, "fall": 0.09, "drops": 2, "dur": 2.2, "color": "#A3081A"}`: a drop forms at (x, y) and falls, leaving a trail.
- `counter`: `{"to": "2018", "from": "1990", "size": 0.08, "dur": 1.0}`: flip tiles roll to the number (years, ages, counts).
- `bignum`: `{"from": 0, "to": 42, "prefix": "-", "suffix": "%", "size": 0.12, "style": "a", "decimals": 0}`
- `gauge`: `{"r": 0.28, "min": 0, "max": 24, "from": 1, "to": 24, "labels": [1, 5, 24], "dur": 1.4}`
- `clock`: `{"r": 0.25, "time": "8:00", "minutes": 10, "dur": 1.6, "color": "#hex"}`: a red wedge fills the minutes.
- `bars`: `{"w": 0.7, "h": 0.25, "items": [{"label": "BODY", "value": 37, "text": "37°C"}, …]}`
- `doc`: `{"w": 0.75, "title": "real paper title", "source": "Journal · year", "lines": 6, "rot": -1.5}`: research card (only real papers).
- `highlight`: `{"rect": [x, y, w, h], "color": "#FFE14D", "dur": 0.55}`: marker sweep (place it over the doc title or a line).
- `draw`: `{"shape": "tick|tick_fail|cross|circle|underline|question|arrow", "size": 0.3, "color": "#hex", "width": 0.009}`, or `{"points": [[x, y], …, null, …]}`
- `label`: `{"text": "WINDPIPE", "to": [x2, y2], "size": 0.022}`: text with a pointer line to an anatomy part.
- `ring`: `{"r": 0.06, "text": "30-34 °C", "color": "#hex"}`: focus ring / crosshair.
- `stamp`: `{"text": "MYTH", "size": 0.08, "rot": -10, "color": "#hex"}`
- `steps`: `{"items": ["SEEDHA BAITHEIN", "AAGE JHUKEIN"], "cues": ["baithein", "jhukein"], "size": 0.035}`
- `text`: `{"t": "free text", "size": 0.05, "style": "main|a|b|c", "color": "#hex"}`

## Commands
- stills: `python3 render.py plan.json out.mp4 --stills 1,6,12`
- 30-second preview: `python3 render.py plan.json prev.mp4 --preview --from 0 --to 30`
- final: `python3 render.py plan.json final.mp4`

The render fails with a clear message if the shots' `say` texts don't exactly cover the script. Fix the plan and run it again.
