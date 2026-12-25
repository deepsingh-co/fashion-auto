# Look and light

Purpose: the measured look of the target style (detailed drawing, not realism) and the light, lens and set-dressing numbers that produce it.

The goal: clean shapes, saturated clean colour, simple readable texture, lots of small things, light that comes from sources you can see. Anything marked **untested** is checked on a 540x960 test frame before it counts.

## 1. Measure before looking
Convert the frame to CIELAB (e.g. OpenCV). L50 / L90 = 50th / 90th percentile of L*; chroma C = √(a*² + b*²), C50 / C90 its percentiles. Of the pixels with colour (C > 12), the share in four hue families (hue angle of a*, b*): orange-brown 30-110°, green 110-200°, blue-violet 200-320°, pink-red 320-30°. Measure a crop too (e.g. the face).

Reference values of the target style:
| Image | orange-brown | blue-violet | other | C50 | C90 |
|---|---|---|---|---|---|
| Street at night | 30 % | 56 % | — | 28.8 | 48.1 |
| Cell at night | 9 % | 89 % | — | — | — |
| Macro of gold | 93 % | — | 7 % green | 38.1 | — |

**Rule of thumb (derived from those three):** in a wide shot of a place no family goes over 80 %. Orange-brown over 70 % in a wide shot = sepia cast → fix it (cool fill light, sky or a blue source, objects of another colour). Only a macro of a one-colour object (gold, fire) can be almost monochrome, and even then with another family present.

Measure **one frame of every place** and the lead's face in one of them; one line per place in the report.

## 2. Measured targets
| What | Target |
|---|---|
| Mean brightness L50 | exterior day 51-76 · interior day 57-64 · warm interior 35-46 · exterior night 17-26 · interior night 8-22 |
| Contrast | L90 − L50 ≥ 20 |
| Saturation | C90 25-41 (accents 51-56) |
| Face | L* 96-99 by day and indoors; 86-92 at night, tinted toward the nearest source (fire b* +11, street lamp +28, lamp +4, day 0). Never below 86 |
| Brightest thing in frame | the face, 1.06-1.17 × the high brightness of the background |
| Black | pixels with L* < 5 ≤ 3 % |
| Hook (0-3 s) | L50 0.28-0.53 of the scale; if night or a dark interior, light sources in frame and never black |

## 3. Lens and sharpness
| Setting | Value |
|---|---|
| Vertical field of view | base **87.7°**; fisheye 100-113°; tight 74°; never < 70°. three.js `PerspectiveCamera.fov` is already vertical |
| Depth of field | none |
| Motion blur | none |
| Grain | none |
| Camera height | 0.6-0.75 × the character's height |

## 4. Light per place
**Every light comes from something visible** (sun, window, lamp, bonfire, screen, sign). Fixed exposure per place.

| Setting | Target |
|---|---|
| Light type of the place | day / interior / night / sunset / dawn / insert |
| Sun or window direction | consistent with the visible source |
| Light and shadow colours | warm against cool: lights − shadows b* +10..+15 indoors and at night, +2..+12 by day |
| Coloured shadows, never grey | night `#2c2d3e` · day `#4a293b` · warm `#3f221b` (shadow and contact/occlusion colour) |
| White face | L* 96-99 by day; calibrate the character's tint and shade gain by measuring a face crop |
| Bloom | short, only on emissive things; faces never bloom: threshold above the brightest lit surface |
| Grade | gentle S-curve, high saturation without burning the face |
| Vignette | very soft (corner/centre ≈ 0.95) |
| Background haze | lightens and cools what is far |
| Light shafts with motes | 1-3 shots, in the hook or a reveal, only where there is a window or an opening |

**Night:** slate blue, never purple or black. ≥ 2 sources in frame, one cool and one warm (≥ 3 at an exterior night): cool moon + a warm practical light at the characters' height. Lamps at a fixed intensity; only flames flicker (±4 %).

## 5. Ink
- Characters: thick plum ink; outline 1.3-2.0 px, the same near and far.
- World: the target style has almost no lines on the world. If you draw a thin world line, starting point (**untested**): 2.0-2.5 px near, 1.0 px far, far opacity 0.5. If the world looks "comic-book", lower it.

## 6. Set detail ("detailed drawing")
- Materials painted by code: clean base colour + simple texture (grain, joints, carpet pattern, shelves full of colourful products) + little relief; rounded edges; no dirt or fine noise; nothing photoreal.
- ~4-6 small dense corners per video, each one its own set module. Dress what the camera sees, not the whole place.
- One hero object per place, 2-4 × the character in its shot.
- 4-5 depth layers; foreground cut by the frame edge in ≥ 7 of every 10 shots.
- Floors never plain: pebbles, marks, joints or reflections.
- 4-8 readable signs per video, 1-4 words, in English, bold lettering, emissive (so the light does not wash them out).
- Living world: ≥ 2 moving things per shot (≥ 3 outdoors, 4-6 at night): flame, smoke, dust, screen, neon, extras.
- Repeated pieces with variation: ±5 % value, ±3° hue, rotation and scale from a fixed seed.
- Closed set: no cut wall and no sky inside an interior along the whole camera path.
- External `.glb` models are optional; the scene must still build without them.
