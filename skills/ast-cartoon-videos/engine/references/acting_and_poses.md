# Acting and poses

Purpose: the measured timing rules for poses, faces, emotions and contact with the world. f = frame at 30 fps; D = head width. If an older rule disagrees, this one wins.

## 1. The character
- A 2D card inside the 3D world; **never a volumetric 3D puppet**. Shapes and proportions: `character_sheet.md`.
- White bean head with plum ink; small black eyes with lids; thick brows that act; minimal mouth; no nose, iris or ears. Who is who comes from hat, hair, moustache or colour.
- **Face always to camera** with both eyes. Back view only for an instant while turning.
- Scale: character 1.5 m tall; door 1.1-1.2 × the character; table 0.45 ×; seat 0.30 ×.
- In wide shots the figure fills 25-50 % of the frame height; head centre at 45 % of the height (40 % in close-up); head width ~21 % of the frame width.

## 2. Poses (the rule that shows most)
- **In over 2-6 f, hold 7-14 f, back over 5-12 f.** No bounce, no overshoot on poses, no squash or stretch, no filler breathing.
- Tool hit: wind-up 3-6 f → hold at the top 7-10 f → down in 2 f → effect on contact ±1 f → ≥ 12 f still.
- Normal hit: 5-7 f of stillness, 2-3 f of action; the object moves before the body.
- The torso pivots 45-70°; the head turns 40-50 % of what the torso turns.
- Never two big gestures at once on one character (≥ 6 f between them). Whoever is not acting moves < 1 px/f.
- Hands always busy (object, hip, chest). Head tilt of 3-6° on the stressed word.
- Front ↔ back turn by substitution in ≤ 2 f, no profile. A 3/4 view is faked by sliding the features 20-25 % of D.
- Fall: the whole card rotates 17-30° per frame. Lying down = a drawn pose with the card still upright.
- **They rarely walk:** 2-4 walks per video, ≤ 36 f each, toward the camera or diagonal; 8-10 f cycle when in a hurry; feet planted (0 px of sliding).
- Every gesture illustrates or reacts to a word of the voice. 0 filler gestures.

## 3. Face and speech
- **The face changes in 1 f on the word** (±1 f of its start), no blending. Lead character: a new face every 12-25 f. Secondary characters: the same face for 60-110 f.
- Passing face: 2 f of closed eyes just before a big change (in half of the changes).
- Loose blink: about one every 15 s of face time, 2-4 f long. No frequent blinking.
- Looking around: the features slide ≤ 0.2 D and the head tilts 10-20°.
- Mouth moves only on quoted lines (0-5 per video): ~12 changes/s, open ≥ 55 % of the time, at 0..+1 f from the audio. Listeners keep the mouth closed.
- Minimum catalogue: ≥ 13 faces; a smug rest face; "O O" eyes 1-3 times; an optional ~10 f wink to camera by the lead.

## 4. Emotions and chain reactions
- 4-7 emotion hits per video (one every 8-12 s); 80 % of them with only face + pose + neighbours, no effect.
- **Chain reaction:** neighbours react +2-3 f after one another and +3-6 f after the one who shouts; a sweat drop at +8 f; one of them does not react (the joke).
- Anger in 3 steps: contempt 40 f → ring eyes 18 f → red mark (appears 3 f before the brows, lasts 35 f) + V brows + head pop of +8 % in 3-4 f. The face stays white.
- **The camera never shakes for emotions** (a push at most).
- Laugh: 3 poses of ~6 f; in a group, in different phases; escalation = one of them falls over.
- Back to normal in ≤ 9 f, or hidden by a cut.
- The world answers with a physical cause at +3..+15 f: something flies, an alarm rings, a hat goes up for 10-18 f and then rolls for ≥ 16 f.

## 5. The big exaggeration (one per video)
- It comes from a word of the script; its peak lands 0-3 f before that word.
- Shape: stillness 6-15 f → ignition 1-2 f → hold 20-54 f with no blink → back in 1 f with an anticlimax. Total 30-60 f.
- The ground reacts at 0-2 f (cracks into plates and sinks) and the sky at +8..+24 f. What breaks stays broken in the following shots.
- Character centred, low camera with a push. It never covers the face or the subtitle band.
- ≥ 4 s between two big exaggerations.

## 6. Integration in the world
- A real shadow with the card's silhouette and the colour of the place (shadow/ground ratio: interior spot 0.24-0.48; sun 0.64-0.70).
- The set covers the character in 3-6 shots per video (bars, furniture, glass).
- **Grip:** the hand on top of the 3D object, 0 px gap, thumb in front; the object casts a shadow. 4-9 hand-held objects per video.
- What is touched moves within ≤ 2 f. A hit = 1-2 f flash + a mark within ≤ 6 f + debris until the end of the shot.
- Nothing floats or passes through (hands, props, chairs). Seated: bottom on the seat, back on the backrest, feet on the floor. ≥ 0.3 m clearance from furniture.
- Extras: 2-6 per group shot, all facing front, changing every 9-18 f, reacting in 4-8 f; one pass per scene, never reappearing; ≤ 1.3 m/s.
- Dust only for big events, never on every step.

## 7. Where it goes in the kit
- Character shape, poses, faces and skeleton: `kit/character/`. Anchor every pose and face change to a word of `words_<lang>.json`.
- Before asking for a new face or gesture, search `kit/character/` for an existing one. Anything missing goes in the production sheet as "new" and is explained to the user; the character core is not rewritten.

## 8. Acting review (once, on the test render)
A strip of 8-12 consecutive frames of the key gesture, scaled to ~800 px wide. Look for: jumps, things popping in, linear moves, the whole body moving at once, sliding feet, hands passing through things.
