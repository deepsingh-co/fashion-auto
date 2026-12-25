# Character techniques

Purpose: the techniques that make a flat 2D card character sit inside a lit 3D world, with numbers; they apply to the character code in `kit/character/`. Sizes in D = head width (see `character_sheet.md`).

## 1. Face and head: shading that follows the light
| Technique | Number | Rule |
|---|---|---|
| Pure white face | L* 100 by day | by day the face white never drops below L* 97 |
| Shadow on one side | measured: a crescent of 6-7 % of the face area, L* 81-84 (16-19 below the face), almost neutral, slightly blue (b* -2 to -7), width ≤ 6 % of D, hard edge | recommended softer version: crescent opposite the key light, 8-15 % of the area, 12-18 L* below, tinted by the sky, soft edge of 3-5 % of D |
| Thin bright edge on the lit side | 1-2 % of D | optional and subtle; the measured faces show none (`character_sheet.md` §9 wins on faces) |
| The shadow follows the light | moves when the character or the light turns | test: the same character under two light directions must shade differently |
| Clean face at night | "white and clean, never muddy grey" | at night L* ≥ 80, tinted by the colour of the nearest light |
| Ink | 4.1-5.4 % of D on the measured close-ups; sheet: 0.06 D | keep one constant outline |

## 2. Clothes and body: clothes on an invisible cylinder
| Technique | Number | Rule |
|---|---|---|
| Clothes wrapped on an invisible cylinder | stripes, buttons, tie and pockets slide and compress when the body turns; vest bands come out curved | a mark at angle φ on a body of radius R turned by θ: x = R·sin(φ + θ), width × cos(φ + θ), hidden when cos(φ + θ) < 0 |
| Same light as the scene | one side a little lighter, the other darker | tie the gradient to the real key-light direction of the shot |
| Soft highlight, edge light, folds | 2-3 strokes per fold | add the edge light on the lit side only |
| Received shadows | trees and roofs shade the character | the card receives the shadows of the set |
| Ground shadow | silhouette projected on the ground + contact shadow | always both |

## 3. 3D skeleton with planted feet
| Technique | Number | Rule |
|---|---|---|
| 3D skeleton under the drawing | hips, chest, head, knees, elbows, hands, feet | 3D points per joint; two-bone IK for knee and elbow |
| 2D redrawn every frame on the skeleton | — | limbs are drawn from the skeleton points every frame |
| Planted feet | 0 px of foot sliding | measure that the supporting foot does not move while it carries the weight |
| Knees and elbows that bend | walking legs are curved strokes, never straight | bend from the IK, never draw a straight leg |
| Pose catalogue | kneel, sit with bent knees, crouch, pick up, jump, fall, hammer | build poses on the skeleton, reuse them |
| Hands on real 3D objects | the hand reaches the 3D point of the object | solve the arm to the object's grip point, never fake it in 2D |

## 4. Hats, hair and expressions
| Technique | Number | Rule |
|---|---|---|
| Hats and hair follow the head tilt, with their own highlight | gradient, 2-3 white highlight strokes, seams | highlight strokes on the sun side |
| Expressions without a jump (big emotional changes) | several frames: brows first, then mouth; the eye change hidden inside a blink; a small head bob | transition(a, b, f0): brows f0-f3, mouth f2-f6, eyes inside a 4 f blink, head +0.03 D for 6 f |
| Quick change on a word | 1 f, on the word (see `acting_and_poses.md` §3) | use for ordinary beats |
| Mixed emotions | — | blend the brows; eyes and mouth come from the dominant expression |

## 5. Camera, transitions and sound around the character
- The camera follows the voice: when the narration names an object or an action, the camera moves slowly toward it and then comes back; no abrupt jumps.
- Angles that work: at ground level next to the object, top-down, through a window, the character's point of view.
- About 9 hard cuts in a 56 s short; time jumps (night to day) use a ~6-8 f cross-fade.
- Everything in the centre stays sharp; if anything softens, only the far background near the edges.
- Sound: every effect is a real recording placed on its exact frame; music sits under the voice (`audio/sound.py`).
- Plan every voice line before building: camera, angle and what each character does. That is the production sheet (`production_sheet.md`).

## Priority
1. Face shading that follows the light, clothes on the cylinder, edge light on the clothes (§1-§2).
2. The 3D skeleton with bending knees and elbows, planted feet and the pose catalogue (§3).
3. Expression transitions and brow blending (§4), cross-fades on time jumps and the push toward what the voice names (§5).
