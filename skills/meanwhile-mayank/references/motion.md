# Motion design: every shot needs a real action

The reference videos never show a frozen character. In almost every shot something **happens**: a hand
comes in and points, a boy covers his face, a drop falls, a clot forms, a phone gets typed on, a prop lands.
A camera zoom alone is NOT an action.

Design the actions **new for every video, from its own script**. The demo and example plans only show what
the engine can do. Never copy their shots, poses, timings or positions. Read each sentence of the script and ask:
"what would a viewer SEE happening while this is said?", then build that with the tools below.

## Every shot = 3 layers of motion
1. **Main action** (1 per shot, timed to the key word with `at` / keyframe times): the thing the line is about.
2. **Life** (always on): `breathe` on characters, `sway` on a bone, `float` on props, particles, light flicker.
3. **Camera**: push-in / pull-out / drift / slight `shake` for shock. Add `parallax` above 1 for foreground layers,
   and `focus: in` when entering a scene.

## Action vocabulary (verb → how to build it)
| What happens | Build it with |
|---|---|
| lean, bend, bow, nod, look up/down, slump, straighten up | `bones` on the character: hip pivot (region above), neck pivot (region above). Keep it ≤12° at the hip and ≤18° at the head. |
| head shake ("no"), shiver, laugh | neck bone with `wiggle: [amp, freq, t0, t1]` (shake 4–6°, 2.5–4 Hz; shiver 1–2°, 8 Hz) |
| point, wag a finger, wave, knock, tap | a separate hand/arm EL: `keys` to enter, then a wrist bone with `wiggle` |
| pinch nose, cover mouth, rub eyes, scratch, hold head | pose A → pose B `swap` at the key word, plus a small bone nod after it |
| give / take / hand over / throw / drop / put down | prop EL with `keys` (position + rotation, `ease: out` or `back`). Fast moves get motion blur automatically. |
| eat / drink / smell | hand+object EL `keys` to the mouth, head bone nods forward, then a `swap` to the "eating" pose if available |
| sit down, stand up, lie down, turn around, walk in | two poses (`swap`) **plus a cut or whip** to hide the jump, or `keys` sliding the character in from off-screen |
| phone search / typing | phone EL in a hand (`keys` lift-in), `text` widget appears on the screen with a typing-like word stagger |
| bleeding, sweat, tears, a leak | `drip` widget (colour, size, number of drops, fall distance) |
| something spreads, cracks, a vessel tears | `draw` with a `points` path (red / dark), then `ring` pulse at the spot |
| blood flow, air flow, cells moving, virus spreading | `particles` (bubbles/embers/dust in the right colour) + cell ELs with `keys` / `float` drifting along a path |
| pressure, heat, cold | `gauge`, `bars`, `shake`, particles (embers for heat, snow for cold), `flash` transition |
| a number / year / study | `counter`, `bignum`, `doc` + `highlight`, `stamp` |
| myth vs truth | `draw tick_fail`, `stamp` (GALAT / SACH / MYTH), `cross` |
| time passing | `clock` with `minutes`, or a counter on the clock face |
| an object appears on a board | `in: drop` + `shadow: true` (thud SFX), `pop` for small icons, `toss` for paper |

## Variety rules (so no two videos look the same)
- Never use the same action type in two shots in a row.
- Change where things come from (left, right, top, bottom, toward the camera) and how fast.
- Mix wide scenes, close-ups of hands, inside-body shots and board shots. Don't repeat a layout.
- Make up new keyframe paths each time: arcs, overshoots, pauses, small settles. Don't move in a straight line only.
- Long videos: give each chapter its own setting or lighting, and bring the opening scene back at the end.

## Making cut-outs feel real
- Read pivots with `python3 keyer.py --grid image.png grid.png` (fractions of the cut-out: x = cyan lines,
  y = yellow lines). Hip ≈ where the torso meets the legs; neck ≈ the base of the head; wrist ≈ the bangles or cuff.
- `match: 0.25–0.4` on every character or prop placed in a photo BG (it pulls the colour toward the room light).
- `contact` shadow for anything sitting on a surface, `shadow` for props on boards.
- Foreground hands: `parallax 1.1–1.25`, `blur 0.0015–0.003` (depth of field).
- Put characters where the BG has a floor or bed (check the BG with stills) and keep feet or seats on it.
- Check stills at the start, middle and end of each action (`--stills`) before the full render.

## Professional look: light, depth, air (every shot, like the reference)
The reference never looks like stickers on a photo. Every shot has its own light, depth and air.
- **Light**: decide the light source of each shot (window sun, tube light, lamp, heater, street light, screen glow)
  and its side. Every cut-out uses `match` 0.3–0.45 to that BG; characters and props get a soft shadow falling
  AWAY from the light (`contact` + `shadow` with an offset away from the light). Bright practicals (lamp, heater,
  sign, window) get a glow: a soft bloom on that area, and a slow flicker for fire/heater/tube light.
  Board shots: light from the top, darker corners, soft shadow under each prop.
- **Depth**: sharp subject, soft far background (`bg_blur` small or a blurred far layer), foreground pieces
  (FG images, hands) with `blur` 0.0015–0.003 and `parallax` 1.1–1.25, background layers `parallax` 0.85–0.95.
  Add light haze or dust in the air for deep rooms. Camera moves always show parallax between layers.
- **Air / life**: something in the scene moves on its own all the time:
  curtain or dupatta waving in the wind (wave the curtain region of the BG with a slow sine displacement that
  grows from the rail down, 0.3–0.6 Hz), dust floating in a light beam, steam from tea or food, ceiling fan
  shadow, leaves outside the window, bokeh twinkling, cells/particles drifting in 3D shots.
  If the engine has no option for one of these, add a small function for it in `render.py` (e.g. a `wave`
  region remap on the BG, a `rays` light-beam overlay with dust masked into the beam, a `bloom` on bright
  areas) and use it; keep it subtle and natural.

## Seated, lying and leaning characters
- The chair, stool, bed edge or sofa comes WITH the character (same green image). The BG plate has no such
  furniture at that place, so nothing is doubled.
- Place the character so the chair legs and feet stand on the floor line of the plate (check stills).
  Hip bone pivot at the seat; only the upper body bends, the chair never moves.
- Tables, bed edges and anything in front go in an FG layer ABOVE the character, so the character is really
  behind or at the table.

## Hands without visible cuts
- A separate HAND image is only for a hand entering from outside the frame. Its arm runs out of one image
  edge; keep that edge outside the video frame for the whole shot (check the keyframes at their extremes,
  with camera zoom). If the edge would show, move the layer further out or hide the edge behind an FG layer.
- A character's own hand never becomes a separate cut-out stuck on the body: use pose A → pose B (`swap`).
- Soft cut-out edges, colour matched, with a soft shadow on what the hand is over.

## Realism checklist (every still before the full render)
1. Seated people sit ON the seat, feet/chair legs on the floor, nothing floating.
2. No visible cut end of any hand or arm, no green fringe, no doubled furniture.
3. All cut-outs lit from the same side as the BG, with a shadow on the right side.
4. Depth: foreground soft, subject sharp, background softer; parallax when the camera moves.
5. Something alive moves (breathing, curtain, dust, steam, flicker, particles) besides the main action.
6. Everything looks Indian (rooms, streets, people) and there is no stray text in the images.
