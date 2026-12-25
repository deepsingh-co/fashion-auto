// Pirate ship example · THE ACTING: the pose of each character as a PURE function of the frame (no three.js scene, no browser).
// Same frame in → same pose out, so any frame renders on its own and the checkers can measure every frame without rendering.
// Everything here is in D (head widths), in the space of the characters' group, which hangs from the deck (x bow, y up, z starboard).
import { local, type Pose3, type V3, type Face } from "../../kit/character/skeleton";
import { stepWalk, talk, blinkAt, faceChange, ramp, mix, mix3, type StepPlan } from "../../kit/character/motion";
import { CAPTAIN, DECKHAND, DECKHAND_GRIN } from "./cast";
import { BARREL, barrelLid, CAPTAIN_AT, DECKHAND_FROM, DECKHAND_TO, BEATS, CAPTAIN_WORDS, DECKHAND_WORDS, shipCam, m2D, D_SCALE } from "./layout";

/** radius of the hand ball in metres (DIM.hand 0.08 D × D_SCALE) */
export const HAND_R = 0.08 * D_SCALE;
const D2 = (p: [number, number]): [number, number] => [m2D(p[0]), m2D(p[1])];
/** where the characters face: the camera in the middle of the shot (a fixed point, so bodies don't spin with the moving camera) */
const CAM_MID = shipCam(150).pos.map(m2D) as V3;
const towards = (p: [number, number], q: [number, number]) => Math.atan2(q[0] - p[0], q[1] - p[1]);
/** offset in the character's own frame (right, up, front) → group space, around the origin */
const dl = (turn: number, right: number, up: number, front: number): V3 => local([0, 0, 0], turn, right, up, front);

// ---------- a resting stance: weight on one leg, the free foot open and a little forward ----------
type Stance = { at: [number, number]; turn: number; weight?: 1 | -1; open?: number; lean?: [number, number]; bend?: [number, number]; head?: Pose3["head"];
  /** hands relative to the hips (right, up, front) … */ handR: V3; handL: V3;
  /** … or absolute (group space, D): a hand resting ON something */ handRAt?: V3; handLAt?: V3;
  elbowR?: V3; elbowL?: V3; face: Face };
export function stance(o: Stance): Pose3 {
  const g = o.turn, w = o.weight ?? 1, c = local([o.at[0], 1.21, o.at[1]], g, 0.1 * w, 0, 0), floor: V3 = [o.at[0], 0.034, o.at[1]];
  const support = { p: local(floor, g, 0.3 * w, 0, 0), heading: g - 0.6 * w }, free = { p: local(floor, g, -(0.36 + (o.open ?? 0)) * w, 0.12, 0.22), heading: g + 0.55 * w, toe: 0.45 };
  const kneeA = dl(g, 0.9 * w, 0, 0.45), kneeB = dl(g, -0.25 * w, 0, 1);
  return { hips: c, turn: g, lean: o.lean, bend: o.bend, head: o.head, footR: w > 0 ? support : free, footL: w > 0 ? free : support, kneePoleR: w > 0 ? kneeA : kneeB, kneePoleL: w > 0 ? kneeB : kneeA,
    handR: o.handRAt ?? local(c, g, ...o.handR), handL: o.handLAt ?? local(c, g, ...o.handL), elbowPoleR: o.elbowR, elbowPoleL: o.elbowL, face: o.face };
}

/** the face with the mouth of the word being said (one mouth shape per syllable) */
const speaking = (base: Face, f: number, words: { t: string; f0: number; f1: number }[]): Face => {
  const s = talk(f, words); return s.talking ? { ...base, mouth: "talk", talk: s.mouth } : base; };

// ---------- the captain: leans his left hand on the barrel, turns to the deckhand, points at the sea and gives the order ----------
const CAP = D2(CAPTAIN_AT), CAP_TURN = towards(CAP, [CAM_MID[0], CAM_MID[2]]) + 0.25;
/** where his left hand rests: on the barrel lid, 12 cm in from the centre towards him, the ball just touching the lid */
export const CAPTAIN_HAND_ON_LID: V3 = (() => { const b = BARREL.at, d = [CAPTAIN_AT[0] - b[0], CAPTAIN_AT[1] - b[1]], l = Math.hypot(d[0], d[1]);
  return [m2D(b[0] + (d[0] / l) * 0.12), m2D(barrelLid() + HAND_R + 0.001), m2D(b[1] + (d[1] / l) * 0.12)]; })();

export function captainPose(f: number): Pose3 {
  const B = BEATS, look = ramp(f, B.captainTurns, B.captainTurns + 8);
  // point: anticipation (the hand dips and pulls back), the strike out, a hold, then back to rest
  const rest: V3 = [0.55, 0.4, 0.15], back: V3 = [0.5, 0.22, -0.08], out: V3 = [0.95, 1.35, 0.55];
  const a = ramp(f, B.point[0] - 8, B.point[0]), s = ramp(f, B.point[0], B.point[1]), r = ramp(f, B.captainTalks[1] - 6, B.captainTalks[1] + 10);
  const handR = mix3(mix3(mix3(rest, back, a), out, s), rest, r);
  const talking = f >= B.captainTalks[0] && f < B.captainTalks[1];
  const face = speaking({ ...CAPTAIN.face, blink: blinkAt(f, [40, 86, 178, 262]) }, f, CAPTAIN_WORDS);
  return stance({ at: CAP, turn: CAP_TURN, weight: 1, open: 0.1, lean: [-0.03, -0.04 + 0.03 * s * (1 - r)], bend: [0.03, -0.02],
    head: { turn: mix(0.2, -0.35, look), tilt: -0.05 + 0.06 * look, dy: talking ? 0.015 * Math.sin(f * 0.9) : 0 },
    handR, handL: [-0.52, 0.36, 0.1], handLAt: CAPTAIN_HAND_ON_LID,
    elbowR: dl(CAP_TURN, 1, -0.2, -0.3), elbowL: dl(CAP_TURN, -1, -0.2, -0.3), face });
}

// ---------- the deckhand: walks in from aft, stops, grins at the order, answers and salutes ----------
const FROM = D2(DECKHAND_FROM), TO = D2(DECKHAND_TO), HEADING = towards(FROM, TO), STEPS = 6;
/** stride so that the last step lands on TO (the walk ends ~5.07 strides after the start: see stepWalk) */
const STRIDE = (Math.hypot(TO[0] - FROM[0], TO[1] - FROM[1]) - 0.07) / (STEPS - 1);
export const DECKHAND_WALK: StepPlan = { f0: BEATS.walkStart, origin: FROM, heading: HEADING, L: STRIDE, width: 0.17, steps: STEPS, height: 1.21, drop: 0.12 };
export const WALK_END = BEATS.walkStart + Math.ceil(STEPS * 10.6);
const DH_FACE_TURN = mix(towards(TO, CAP), towards(TO, [CAM_MID[0], CAM_MID[2]]), 0.6);

export function deckhandPose(f: number): Pose3 {
  const B = BEATS, w = stepWalk(DECKHAND_WALK, f), turn = mix(HEADING, DH_FACE_TURN, ramp(f, WALK_END - 4, WALK_END + 10));
  // arms swing against the legs while walking; at rest they hang loose a little forward
  const sw = 0.28 * w.forwardR;
  let handR: V3 = local(w.hips, turn, 0.5, 0.3, 0.12 - sw), handL = local(w.hips, turn, -0.5, 0.3, 0.12 + sw);
  // salute: right hand up to the brow, hold, and down
  const up = ramp(f, B.salute[0], B.salute[1]), down = ramp(f, B.salute[1] + 22, B.salute[1] + 36), sal = up * (1 - down);
  handR = mix3(handR, local(w.hips, turn, 0.32, 1.78, 0.34), sal);
  // face: smile → grin (face change inside a blink) → talks with the grin; a nod when the order lands
  const q = ramp(f, B.deckhandGrins, B.deckhandGrins + 10);
  let face = faceChange(DECKHAND.face, DECKHAND_GRIN, q);
  face = { ...face, blink: Math.max(face.blink ?? 0, blinkAt(f, [8, 128, 268])) };
  face = speaking(face, f, DECKHAND_WORDS);
  const nod = Math.sin(Math.PI * ramp(f, B.deckhandGrins + 4, B.deckhandGrins + 18));
  return { hips: w.hips, turn, lean: [0, 0.04 * w.env], footR: w.footR, footL: w.footL, handR, handL,
    elbowPoleR: dl(turn, 1, -0.3, -0.4), elbowPoleL: dl(turn, -1, -0.3, -0.4), kneePoleR: dl(turn, 0.2, 0, 1), kneePoleL: dl(turn, -0.2, 0, 1),
    head: { turn: mix(0.1, 0.3, ramp(f, WALK_END, WALK_END + 12)), tilt: 0.05 * nod, dy: -0.06 * nod }, face };
}

export const POSES = [{ id: "captain", pose: captainPose, style: CAPTAIN.style }, { id: "deckhand", pose: deckhandPose, style: DECKHAND.style }];
