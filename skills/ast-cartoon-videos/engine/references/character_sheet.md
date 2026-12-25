# Character sheet (measured target style)

Purpose: the measured numbers for drawing a 2D card character in the target style; the character code cites it as "sheet §N".

- **D** = width of the head skin (the white disc without the ink). Every size is in D.
- Measured on 1080x1920 video at 30 fps (every frame is a distinct drawing). f = frame.

## 1. Head
- **Shape:** a near-round white ball, height/width 0.85-0.98 (median 0.93), the same for every character. The outline is slightly irregular (§14).
- **Head vs standing height:** 3.1 D from the top of the headwear to the sole with the knees slightly bent; in general **3.3-3.6 heads**.
- **Neck:** **none.** The head sits on the torso and its ink ring is closed.
- **The head tilts with the torso:** in a gesture it leans about 20° together with the body.
- **It never turns:** always seen from the front, with both eyes.

## 2. Body (bean)
- **Shape:** a narrow capsule or bean that widens a little toward the bottom, with a round bottom.
- **Width:** 0.65-0.85 D (typical ~0.7 D). The head is 1.2-1.5 times wider than the torso.
- **Height:** chin to shirt hem **1.08 D**.
- **Lean with the action:**
  - Reaching gesture: the head travels **0.49 D**; the torso pivots about 20° on the hip (the hip stays put when seated).
  - Walking: the torso leans forward about 15°.
  - In action the torso pivot reaches 45-70°.
- **Deformation:** no squash, no stretch, no bounce. The bean only curves a little when it leans.

## 3. Line (ink)
- **Head outline:** 0.060 D (0.04-0.075); 1.5 times thicker at the bottom (chin); scales with the object.
- **Legs:** **0.055-0.063 D** (about 0.06 D).
- **Arms:** the same stroke as the legs, 0.05-0.07 D. Constant thickness along the stick; only the face features taper at their tips.
- **Colour:** median **#321D26** (aubergine black; measured range #14000E-#321D26). Never #000.

## 4. Arms and legs
- **Legs:**
  - length 1.05-1.4 D (1.05 D with bent knees; 1.2-1.4 D typical);
  - **never straight or parallel:** soft curves, slightly apart; at rest one is usually more bent than the other;
  - they start at the bottom of the bean, close together, 0.1-0.2 D from the centre.
- **Knee:** really bends. Walking, the back leg rises with the knee almost at hip height; seated, the knees make an angle.
- **Arms:** start at the upper side of the bean, no marked shoulder; curved sticks; the elbow reads as a tighter curve, never a sharp point; length to the hand about 1.1-1.5 D (a stretched arm reaches the object).
- **Feet:** the leg stroke ends in a **short hook** bent forward, ~0.15-0.25 D, with no separate shoe. Flat ink shoes of ~0.3 D are the same hook, a little thicker.

## 5. Hands
- **Shape:** **a dark ball** at the end of the stick, no fingers. To point, a single ink finger comes out.
- **Size:** 0.13-0.20 D.
- **Colour:** **#2E1415**, the same dark ink.
- **Grip:** the ball **rests on top of the handle** (bucket handle, pot handle, bat grip, a cup on a table); it does not wrap the object. The object is 3D and attached to the ball; the arm stick bends toward it.
- **Hands always busy:** a hand at rest ≤ 30 % of the time.

## 6. Face
- **Eyes:** black half-moons 0.18-0.21 × 0.10-0.15 D, no white, no highlight; 0.27-0.29 D between centres. Variants: "O O" of 0.25 D with a 0.04-0.07 D pupil; ^ ^; > <; dots.
- **Brows:** 0.16-0.21 × 0.05-0.08 D; the angle carries the emotion.
- **Mouth:** at 0.63-0.70 of the head height; closed 0.08-0.16 D; open with interior #5C2027, tongue #E69A9C and skin-coloured teeth with small lines. Speech uses **9 mouth shapes**, one per syllable, changing in 1 frame.
- **Repertoire:** annoyed (half-lidded eyes), > < with a "~" mouth, smug with one brow up, evil grin with teeth, "O O" behind glasses, scared "O O" with a whistle mouth, sweat drop, cross-eyed nervous, side smile, laugh ^ ^.
- **Face change, frame by frame:** talking with low lids → side smile with a head tilt → teeth → laugh ^ ^ with open mouth: about **8 f** with one in-between drawing. Phased alternative over 10 f: brows f1-f4, eyes inside a blink f3-f6, mouth f6-f8.
- **Feature offset inside the head:** facing front, the features' centre sits within 0.01-0.02 D of the head centre; walking in 3/4 it slides **0.04-0.11 D** toward where the character looks.
- **No nose, ears or wrinkles.** A moustache works as the nose.

## 7. Clothes and accessories
- **Few big shapes:** 2-4 pieces per character. Examples: sailor = striped shirt + polka-dot bandana; police officer = blue jacket, yellow belt, badge and cap; cowboy = brown vest, turquoise shirt, buckled belt, holster and hat.
- **Stripes:** about 0.18-0.22 D tall (about 5 coloured stripes on a 1.08 D torso); horizontal and **curved**, like rings on a cylinder seen slightly from above.
- **Ornaments:** few and medium-sized (star on a cap, badge, buckle, polka dots of ~0.04 D); short stitch lines on coats.
- **Painting:** flat base colour with a **soft side-to-side gradient**, a highlight band on the edge facing the light and the shadow on the other edge (table in §8). Few folds, 2-3 strokes each.
- **Turning:** the **body outline always faces the camera**; the clothes are wrapped on an invisible cylinder that turns; stripes, buttons, tie and pockets slide to one side and **compress near the edge**.
- **Camera orbit (about 60° in 37 f):** the bean silhouette does not change; lapels and belt slide from the side to the centre; the head stays front-on with both eyes; the hat is redrawn with the new tilt.
- **Hats and hair:** geometry with volume, 2-3 tones and a highlight streak.

## 8. Colour
Tones by luminance percentile inside the mask of the dominant colour, picked at full resolution.

| Piece | Shadow p5 / p20 | Base p50 | Highlight p95 | Saturation p50 |
|---|---|---|---|---|
| Skin, daylight | #EDE2EE / #F9F1F4 | #FEF9F6 | #FFF9F8 | 0.03 |
| Skin, interior | #E6DBE4 / #F1E7EC | #FBF6F1 | #FFF6F5 | 0.04 |
| Skin, backlit under a hat brim | #D3D7F1 | #D7DEF4 | #FDF8F5 | 0.12 |
| Skin, sunset | #8D3928 (p20) | #C48B8D | #DB9588 | 0.36 |
| Ink, legs and outline | — | #321D26 | — | — |
| Hand ball | — | #2E1415 | — | — |
| Red stripe | #E24726 (p20) | #E54826 | #ED4D2E | 0.83 |
| White stripe (red-striped shirt) | #F6E9E1 | #F9F0E7 | #FFFDFC | 0.07 |
| Blue stripe | #303E7D (p20) | #384786 | #3F4C8B | 0.58 |
| White stripe (blue-striped shirt) | #CCC3D5 / #DCD3DE | #F5ECE8 | #FFFBFF | 0.06 |
| Police uniform | #082869 (p5) | #164BA8 | #4079E9 | 0.87 |
| Turquoise shirt | #08818A (p20) | #0A97A3 | #2FBDC9 | 0.94 |
| Brown vest | #9C5E36 (p20) | #A56941 | #B27959 | 0.60 |
| Teal shirt | #0E7D78 (p20) | #0E857F | #199891 | 0.89 |
| Dark red coat | #341E24 (p20, with ink) | #8B2338 | #C2546A | 0.67 |

- **Skin:** almost pure white; the shadow is a **cool lilac** (#EDE2EE, #E6DBE4), never grey; the light of the place tints the whole skin (sunset #C48B8D).
- **Clothes vs background:** clothes have median saturation **0.58-0.94** and value 0.5-0.97; whole backgrounds measure saturation 0.16-0.62 and value 0.60-0.91. Clothes are **more saturated than the background** and use clean primaries (red, blue, turquoise).
- **Clothes range:** +10-40 levels from base to highlight; a blue uniform has the most volume (#082869 → #4079E9).
- p5 of the stripes touches the ink of the edge, hence p20 is given.

## 9. Shading
- **Face:**
  - continuous gradient of 3-8 levels, no cel bands; the shadow sits opposite the light and is lilac; no rim light on the face;
  - daylight skin goes from #FEF9F6 to #EDE2EE: only ~4 % of lightness at the shadow edge;
  - sunset: a side-to-side gradient from rgb(220,142,119) to rgb(253,162,131).
- **Body:** the same side gradient on the clothes plus a highlight band (table in §8). Light shafts and the shadows of the place pass over the character.
- **Contact shadow:** a real cast shadow on the ground; under the feet the shadow/ground brightness ratio is ≤ 0.75.

## 10. Rest pose
- **Never symmetric:** legs apart and curved, one more bent; torso slightly leaning; one hand holding an object (mug, bucket, bat) or on the hip. A hand at rest ≤ 30 % of the time.
- **"Doing nothing":** the picture never freezes. The character's crop is still in only 14-15 % of frames, and the smallest frame-to-frame change is 4.2 levels. Holds of 20-30 f only in reactions. The character who acts changes face every 12-25 f.

## 11. Movement
- **Walk** (3/4 side view, camera following):
  - **10.6 f per step**, so a 2-step cycle ≈ 21 f = 0.71 s;
  - **head bob ~0.18 D peak to peak**; the head drops when the foot lands and rises on the passing step;
  - **stride 1.07-1.25 D** between toe tips;
  - the back leg lifts with a high knee and the front leg falls almost straight;
  - arm swing: no data (§13).
- **Turn:** seen as a camera orbit, 37 f for about 60°; the clothes slide over the bean and the head stays front-on (§7).
- **Gesture with anticipation and return** (reaching for a table):
  - anticipation: the head drops 0.05 D in 3 f; the arm stretches over 3 f;
  - **lean of 0.49 D (~20°) in only 2 f**; hold 6 f;
  - **return in 3-4 f, overshooting ~0.14 D** past the rest pose, then settle.
  - Same shape as a hit: 7-10 f up, down in 2 f, ≥ 14 f still; a shake of ~6 % of the height in 4 f.
- **No stretching:** the character only leans and bends at knees and hips. Torso pivot: 20° in a gesture, 45-70° in action.
- **3D skeleton under the drawing:**
  - joints: hip (centre and both sides), chest, head, shoulders, elbows, hands, knees and feet; about 15 points, the head as a ring;
  - the skeleton moves in 3D;
  - **the feet stay planted where they step (no sliding)**;
  - knees and elbows bend like real joints;
  - the hands reach the real object;
  - the whole 2D drawing (bean, sticks, clothes, face, hat) is redrawn on top every frame.

## 12. Common mistakes against the target
Ordered by how much they show.

| # | What | Target | Typical first attempt | Effect |
|---|---|---|---|---|
| 1 | Arms and legs | curved, bent, asymmetric; back leg with a high knee | straight, rigid, parallel; symmetric A-pose | reads as a coat hanger from far away |
| 2 | Chin to sole | 2.15-2.6 D | 3.5 D | body and legs 40-60 % too long |
| 3 | Hands | dark ball #2E1415 of 0.13-0.2 D resting on the object | white circle of ~0.38 D, empty and hanging | 2-3 times too big and the opposite colour |
| 4 | Torso | bean of 0.65-0.85 D, narrow and curved, narrower than the head | block of ~1.1 D, as wide as the head | +30-60 % width; box shape |
| 5 | Rest pose | asymmetric and leaning, something in the hand | frontal, straight, arms hanging | no attitude |
| 6 | Clothes | 2-4 big saturated shapes (S 0.6-0.94), curved stripes of 0.2 D | many small pieces (sash, cross, buttons, seams, sandals); flat fill | small detail with no volume |
| 7 | Leg thickness | 0.055-0.065 D | 0.086 D | ~40 % too thick |
| 8 | Clothes shading | gradient and edge highlight (+10-40 levels) | flat fill; shadow only on the ground | looks like a sticker |
| 9 | Skin | white with lilac shadow, tinted by the place | neutral white with a grey crescent | not inside the light |
| 10 | Feet | short hook of the same stroke, or a flat ink shoe | separately drawn coloured sandals or boots | noise at the bottom |
| 11 | Face | clean: at most one mark; the archetype comes from hat and moustache; half-moon eyes | scars, stitches, monocle; other eye shapes | more detail, less expression |
| 12 | Head vs torso | head 1.2-1.5 times the torso | ≈ 1.0 times | loses the big-head bean look |
| 13 | Head line | 0.06 D | usually right (~0.057 D) | keep it |
| 14 | Movement | step of 10.6 f, bob of 0.18 D, lean in 2 f | cannot be judged on stills | check on video |

## 13. Not measured
- Arm swing while walking (the arms are hidden behind the body).
- A character turning on itself in consecutive frames (only camera orbits were found).
- The exact hand-ball size (it merges with the arm stick; hence the 0.13-0.20 D range).
- The vertical offset of the face features (the hat merges with the head disc).

## 14. Head outline
- The head is **not a perfect circle and not symmetric**: a slightly irregular, hand-drawn shape.
- Its outline has uneven thickness: **thicker on one side and at the chin, thinner on the other side.**
