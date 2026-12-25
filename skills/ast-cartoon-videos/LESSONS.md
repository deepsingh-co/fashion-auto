# LESSONS — every fix from the first film (R36 "Never Stop Working"), as rules for the next one

Each rule comes from a real note on a real cut. **Read this before building and again before handing over.** Where a rule can be measured, the check is named (`tools/…`).

## A · Voice and timing
1. **Follow the voice that was recorded, not the script.** People change words when they record. Captions, timings and gags come from the voice (`make_words.py`), never from the script file.
2. **Removing a stray word** ("maa" at 0:19): cut only inside silence on both sides, keep a natural ~0.25 s pause, 10 ms crossfade (`cut_word.py --near`, then `--cut`). Then re-time every word.
3. **Whisper in short pieces (≤ ~17 s) split at pauses.** A 60 s piece skipped whole sentences. Words that all share one time stamp = a collapsed stretch: re-run just that stretch.
4. **Captions are the spoken words in Roman Hinglish**, max 3 words on screen, the word being said in brand yellow `#FFDD00`.
5. The film is as long as the voice. If the user wants a beat **after** the last word (the 100K dance), extend the film (+3 s), let the music fade out, and drop the loop back to frame 0.

## B · Engine setup (Remotion + three.js)
6. **Node 18+** (22 tested). A broken system Node: point PATH at a working one.
7. **Timeouts 240 s** (`--timeout=240000`): a cold start failed at 120 s.
8. **The first frame of every render tab must wait for the skies/textures** (`setReady` after `W.load()`, then `continueRender`). Without it the first frame of each tab came out bright — a visible flash where two render parts met.
9. `scene.fog` can never be `null` (the kit's light blend writes to it): push it far away instead (indoors near 45 m, far 420 m).
10. No graphics card: `--gl=swangle` works everywhere (≈ 1.2 s a frame on an M1 CPU). With a GPU `--gl=angle` (≈ 0.05 s a frame).

## C · The card characters (kit)
11. **`head.turn` is an absolute direction** (0 = facing +z), not relative to the body. Leave it out and the head follows the body. (A fixed `turn: 0` showed the back of mummy's head.)
12. **Indoors, give characters their own key light from the camera side.** A sky sun/moon from behind blacks out the face shade.
13. **Hair needs `vol: 0.035`.** Without it the hair cap z-fights the head: white patches seen from above or behind. Larger values (1.15) blow the hair up. Ponytail/bun can sit in front of the face from some angles: test or leave it out.
14. **The card head always faces the lens.** A camera straight behind a character sees only a big black disc. For "from behind, looking at his phone": start wide behind him, then slide past his shoulder until the head is at the frame edge.
15. **Never let the lens pass through a character** (the frame goes black): camera moves bend round people (`obstaclesAt`), but only for moves over 0.6 m — bending short screen-to-screen moves pushed the lens into the desk. Check: `node tools/check_camera.mjs <film>` → 0.
16. A character that **sits on a bed** needs its own seat height; lying down = `lean` ≈ −1.3 rad towards the pillow.
17. **Walks use the kit's `stepWalk`** (planted feet). No spiral/ring eyes on walks (they read as a "circle on the face"). A jelly-leg walk = hip sway + knees knocking + heavy half-closed eyes.
18. Expressions climb with the effort (squats 10 → 20 → 30 kg): focused → gritted teeth → `chevron` (><) eyes + wobbly mouth + shaking.
19. The "confused" gesture = **open-palms shrug**: arms wide at chest height, palms up, raised brows.

## D · Set and props
20. **Round things are round geometry** (`CircleGeometry`), never a square canvas on a plane: the alarm clock showed black corners.
21. **Everything that should cast a shadow casts one**: the fan's hub and rod were missing from its shadow.
22. **Text always fits its box**: measure it and shrink the font (thumbnail titles, the SUBSCRIBE button). Pictures inside thumbnail circles; red crosses on the picture, not on the title.
23. **Notes/posters never sit behind curtains**: move them clear when the drapes change.
24. **Close every wall before you add a new camera angle**: a new left-side view looked out of the room's open front.
25. Real props look real: the tripod = two-section legs with lock rings, rubber feet, spreader, centre column, fluid head, pan handle, camera on top. Curtains = pleated drapes + sheers + tie-backs + pelmet (his reference photo).
26. **Hands rest out of frame on screen close-ups** (the hands crossed the lens).
27. A screen that shows numbers = a **creator dashboard** with the number **highlighted** (marker box + arrow), not a bare number.
28. Physics (cups falling) is **seeded and worked out from the frame number**, so every render and every computer gives the same frame.

## E · Real-world logic
29. **5 a.m. is dark**: dim blue room, lamp low, alarm close-up, his hand taps it, he wakes and sits up, the light fades up — and the light change happens **during** a camera move, never in one frame.
30. Time passing = the window sky (dawn → afternoon → night) or the camera flying **out of the window** to the house, trees, mountains, sun arc and moon, then back in.
31. A door is **closed** until someone opens it; mummy stands in the doorway, not inside the room.
32. Things that fall stay where they landed (until the story says otherwise).

## F · Camera and transitions — ONE TAKE (the `onetake` method)
33. **No hard cuts at all.** Every old cut is a camera move centred on it (10–34 frames by distance): short ones ease, long ones whip on an arc that lifts over furniture, then land with a small shake; a slow hand-held float all the time. Check: `check_film.py` → 0 hard cuts.
34. **Screens change by sliding** (the new screen pushes the old one off), never a jump.
35. **No white flashes**: a soft warm bloom (≤ 0.3, screen blend) for a time jump. Tints fade in and out.
36. The camera follows the action the user describes, shot by shot (orbit to his left side; pull straight back out of the window; push back in) — write it as keyed paths, eased between keys.
37. The biggest camera step per frame stays under ~0.9 m (`check_camera.mjs`).

## G · Sound
38. **Search Epidemic Sound first** for a specific sound (alarm, door creak, metal-sheet wobble); the user's library second. Never ship the files in the repo — the cue sheet keeps names + search words.
39. **One sound under a walk, not one per step.** The "elastic rubber creak" sounded weird everywhere: never use it.
40. Music bed ducks under the voice, **drops out** on the story beats (the stuck number, 2 a.m., before the climax) and **lifts** on the payoff.
41. Some library entries are **folders** with the file inside (`mix_audio.py` handles it).
42. **Only the sound changed? Don't re-render**: lay the new mix on the old picture (`ffmpeg … -c:v copy`).

## H · Delivery
43. Render drafts small, the final once; split long renders across two computers by frame range and join without re-encoding (`tools/join_parts.sh`). Check every seam.
44. Before handing over: `check_film.py` (frames, 0 cuts, brightness jumps, seams, loudness ≈ −14 LUFS) + `check_camera.mjs`.
45. Every note from the user becomes a rule here.

## I · From R37 (first jet from the ship)
46. **Nobody stands in a moving thing's path.** Before a launch / drive / swing, keep every character outside the space it sweeps (R37: the crew stood inside the jet's wingspan on the take-off run). Scan it in code: positions per frame vs the swept box, people vs people, people vs props.
47. **A prop that goes "to the mouth" goes in FRONT of the face, never into the head.** The card face hides anything at its depth: bring the mug between the face and the lens and draw it over the card (depthTest off, high renderOrder) only while it is there. Same for glasses on a face.
48. **Head props follow the real head joint, scaled by Style3.size** (`g.userData.joints` + `size.pivot`): a 6% taller uncle put his cap and glasses inside his head.
49. **Show speed with air**: pressure rings that peel off the nose and slide back, a vapour cone at top speed, streaks rushing past — all scaled by one `airAt(F)`.
50. **Never paste a `// comment` into the middle of a one-line statement**: it comments out the rest of the line (broke the build twice). Bundle-check (`esbuild index.ts`) before every render.
51. **A hand-held prop stays IN the hand**: offset the prop from the hand toward the screen-side of its handle (camera right vector) — never pull the prop away from the hand to dodge the face; move the hand target instead (in front of the face card).
52. **Seated in bed = feet on the mattress** (floor = bed top), or the legs go through the bed.
53. **Glasses on a card face go at the head-centre plane** (forward 0, drawn on top): any forward offset shifts them up or down with the camera height (forehead in a low shot, mouth in a top-down one).
54. **A white bird on a white head needs a grey back, black tail and ink outline**; fold the wings FLAT when it sits (upright wings read as a slab).
55. **Show where a character comes from**: an exit gets a shot from outside the door — door closed → opens → he steps through — never only a corridor shot.
56. **Sweep the whole film every 10 frames (offset by 5 on the next pass) at small scale before the final render**, and re-check the sweep after every batch of fixes.
57. **Following a card character from behind: drop the head turn to the camera** for that walk, so the back of the head (hair) shows; otherwise he looks like he walks backwards.
58. **Check every interior wall for a doorway it covers** (R37: an inner lining wall sealed the room's door). Give a room door its own colour and frame so it reads at a glance.
59. **A morning routine is beats on the words**: lying flat (lean −1.5 rad, head on the pillow) → alarm → sit up at the bed's edge → reach (lean toward it) → pick up → use → put back → next prop. Props live somewhere visible in the room before and after (never hidden), and attach to the SOLVED hand joint, not the hand target.
60. **Put what he reaches for within arm's length** (≈0.4 m from the shoulder): move the table to the character, not the hand to the table.
61. **Model sheets from him (character / helmet / jet / uncle PNGs) set colours and parts**; what the kit can't build (boots, coloured limbs, side-only hair) is listed for him, never hacked into engine/kit.
62. **Never teleport a character between two shots that show him**: chain walks (door → his spot) and let the next shot pick him up mid-walk.
63. **Presses come from ABOVE and the button goes DOWN** (target over the button → straight down → button y −0.03); lean the body in so the hand truly reaches. Show every press the script names (red AND launch).
64. **Grabbing a rod: add curled fingers** (partial tori round the rod) — a ball hand on a bar reads as a blob.
65. **After a launch, show consequences**: the blast throws the nearby crew (they get blown back and land on their bottoms when the tail passes them).
66. **A mode that hides meshes must restore their OWN visibility** (save it, put it back), never force them all visible: R37's hologram restore switched on every big mesh each frame (the new cloud ceiling showed in every shot).
67. **Speed like the reference video**: a soft white vapour shell round the jet, a longer afterburner, rays rushing past the screen edges — not hard white rings. **Clouds**: one soft lavender overcast ceiling, and the punch-through as a round hole (blue sky, light rays, scalloped white rim), not low-poly balls.
68. **Real speeds, honest distances**: 1200 km/h = 11.1 m/frame at 30 fps. When the voice is shorter than the real flight, keep the physics on screen (speed-up by thrust, a readout from the actual path) and show the gap as a labelled time-jump (▶▶ 10 KM · 30 sec @ 1200 km/h) — never fake numbers. The sky/sea follow the camera, so the jet can really fly 10 km; raise fog near/far for km-scale shots.
69. **Canvas radial gradients must fade to the same colour at alpha 0**, not rgba(0,0,0,0): fading to black darkens a whole texture of overlapping blobs.
70. **Catapult = 45 m in ~1.2 s to 270 km/h (≈6 g)**; when the voice is longer, HOLD the jet on the catapult at full afterburner (the holdback) and fire it so it leaves the bow on the "runway khatam" word.
71. **A sonic boom needs a supersonic jet and travels at 343 m/s**: place the supersonic part so the front's distance ÷ 343 m/s lands on the reaction beat (R37: the jet goes 10 km out, U-turns, climbs 1.3 km from the ship → boom reaches the deck 4 s later, on "hawa aayi"). 1200 km/h is subsonic — no boom there.
72. **Flat 2D characters without touching the kit**: after the site light, set every paint material's uShade = 1, uBright/uRim/uSheen/uPaint = 0, uAmbient = uLightColor, lamps off; lit props → MeshBasicMaterial.
