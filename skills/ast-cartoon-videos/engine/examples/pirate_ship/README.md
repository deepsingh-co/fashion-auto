# Example: the pirate ship (one 10 s shot)

A sloop rides the waves in the afternoon. The captain leans on a barrel; the deckhand walks in from behind the mast.
The captain turns, points at the sea and gives the order; the deckhand grins, answers and salutes.
One continuous camera, mounted on the ship, pushes in slowly. Word-by-word captions on top.

| File | What it holds | Uses three.js / the browser? |
|---|---|---|
| `layout.ts` | every number: marks on the deck, barrel shape, timing, words, the camera path | no (pure) |
| `cast.ts` | the two characters: style and resting face | no (data) |
| `acting.ts` | the pose of each character as a function of the frame | no (pure) |
| `checks.ts` | camera and contact checks on all 300 frames | no (runs in node) |
| `ship.ts`, `props.ts` | the sloop (hull, deck, mast, sails, rigging, lanterns, flag) and the deck barrel | yes |
| `lights.ts` | afternoon, night and dawn presets and the blend between them | yes |
| `world.ts` | sea + lights + ship + deck props + ink; `float`, `update`, `siteLight` every frame | yes |
| `PirateShip.tsx`, `Root.tsx`, `index.ts` | the Remotion composition | yes |

Compositions: `PirateShip` (afternoon), `PirateShipNight`, `PirateShipNoCaptions` (for `checkers/flaw_scan.py`), `PirateShipSkeleton` (the skeleton drawn over the characters).

```
npm run fetch-assets     # once: CC0 skies and texture into public/
npm run check            # camera + contacts, PASS / FAIL
npm run still            # one frame at 540x960 → out/test.png
npm run render:test      # the whole shot at 540x960 → out/test.mp4
npm run studio           # preview in the browser
```
(On Windows PowerShell type `npm.cmd` instead of `npm`.)

Flicker and pop scan (needs Python with numpy, scipy, pillow and ffmpeg). Captions change on every word and would count
as pops, so scan the version without them. `flaw_meta.json` marks the two intended events (a step at f64-72 and a blink
at f225-229); the scan must end in `PASS`:
```
npm run render:clean     # the shot without captions → out/clean.mp4
python checkers/flaw_scan.py out/clean.mp4 out/flaws --meta examples/pirate_ship/flaw_meta.json
```

To make your own shot: copy this folder to `shorts/<name>/`, change `layout.ts` (where and when), `cast.ts` (who) and
`acting.ts` (what they do), run its checks until they pass, then one still. Replace the ship with your own set built the same way.
