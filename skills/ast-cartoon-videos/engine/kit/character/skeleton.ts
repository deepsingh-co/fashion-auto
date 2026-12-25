// character · skeleton: the animator's request (hips, lean, feet, hands, face) becomes the joints.
// Built from the measured character sheet (references/character_sheet.md). Unit: D = head width = 1.
// Everything is a pure function of the pose: no state between frames.
import * as THREE from "three";

export type V3 = [number, number, number];

/** Foot: p = ankle (end of the leg stroke), heading = where the hook points (rad, 0 = +z), toe = hook pitch (rad, + = toe down). */
export interface Foot { p: V3; heading: number; toe?: number }

export type Eyes = "moon" | "line" | "chevron" | "O" | "arc" | "blank" | "ring" | "big";   // big: huge shiny eyes (creature)   // blank / ring: the "power glare" gag
export type Mouth = "smirk" | "line" | "wavy" | "teeth" | "o" | "laugh" | "smile" | "talk";
/** Mouth shape while talking (sheet §6): width and height in D; teeth, tongue, round = flags. */
export interface MouthShape { w: number; h: number; teeth?: number; tongue?: number; round?: number }
export interface Face {
  eyes: Eyes;
  lid?: number;        // 0..1, height of the "moon" eye's half moon
  blink?: number;      // 0..1, blink (squashes the eye down to a line)
  mouth: Mouth;
  mouthScale?: number; // mouth width scale (in-between drawing of a change)
  mouthTilt?: number;  // rad
  mouthX?: number;     // D, the mouth's own sideways offset
  mouthOpen?: number;  // 0..1
  brows?: { ang: number; height: number } | null;
  eyesY?: number;      // D, + is down
  talk?: MouthShape;   // with mouth "talk"
  // --- optional face pieces; when missing the face is the standard one ---
  patch?: { p: number; raise?: number; tilt?: number };      // eye patch with strap: p = +1 over the character's left eye, −1 over the right one, in between = moving; raise (D) and tilt (rad)
  markEye?: { open: number; glow?: number; scale?: number; side?: 1 | -1 };   // side: the glowing eye goes on that HEALTHY eye (no slashV)
  locks?: string;      // colour: loose locks of hair over the forehead and temple
  // eye of the "slashV" mark: open 0-1, red glow 0-1, scale = size
  cigar?: { t: number; side?: 1 | -1; ang?: number; smoke?: number; ember?: number; nose?: number; kind?: "cigar" | "cigarette"; unlit?: boolean };   // ember 0-1 = glows (a puff); nose 0-1 = smoke out of the nose
  // cigar in the corner of the mouth: t = frame (moves the smoke), ang = pitch (rad), smoke = 0-1
  look?: [number, number];                                    // "big" eyes: pupil offset (−1..1)
}

export interface Pose3 {
  hips: V3;                   // bottom centre of the bean (shirt hem)
  turn: number;               // body turn (rad); 0 = faces +z
  lean?: [number, number];    // rad, torso lean towards world +x and towards world +z
  bend?: [number, number];    // D, spine bend (world x, z)
  head?: { turn?: number; tilt?: number; dx?: number; dy?: number; faceY?: number; hatY?: number; hatTilt?: number; swing?: number }; // hatY/hatTilt: the bandana is redrawn higher or pushed back
  footR: Foot; footL: Foot;   // R = the character's right, L = left
  handR: V3; handL: V3;
  coat?: number;              // −1..1: sideways swing of the coat tail and fur collar (what the motion drags)
  hook?: number;              // rad: spin of the hook around the forearm (style with `hook`)
  /** RUBBER arm: that side's arm leaves the shoulder and passes through these points (D); the last one is the hand. When missing = normal IK arm. */
  rubber?: { R?: V3[]; L?: V3[]; /** fist scale at the end of the rubber arm (1 if missing) */ fist?: number; /** rubber stroke thickness (× normal; 1.12 if missing) */ r?: number };
  elbowPoleR?: V3; elbowPoleL?: V3; kneePoleR?: V3; kneePoleL?: V3;
  face: Face;
}

/** Measurements in D (sheet §1-§5). */
export const DIM = {
  spineLen: 1.28,  // length of the bean's spine (the top part stays inside the head)
  chin: 1.08,      // from the shirt hem to the chin (sheet §2)
  rmax: 0.365, rtop: 0.31, sb: 0.3, st: 1.06, // bean profile: 0.73 D at the bottom (round seat) and 0.57 D under the chin
  headR: 0.5, headH: 0.93,
  thigh: 0.65, shin: 0.65,        // leg 1.30 D (sheet §4: 1.05-1.4)
  upperArm: 0.66, forearm: 0.46,  // arm 1.12 D (sheet §4: 1.1-1.5); short forearm: the arm bends in a J
  stroke: 0.031,   // stroke radius: thickness 0.062 D (sheet §3: 0.055-0.065)
  hand: 0.08,      // hand-ball radius: 0.16 D (sheet §5: 0.13-0.2)
  foot: 0.22,      // hook (sheet §4: 0.15-0.25)
  inkHead: 0.055, inkTorso: 0.045,
  shoulderS: 0.97, shoulderX: 0.235, hipS: 0.07, hipX: 0.13,
};

const v = (a: V3) => new THREE.Vector3(a[0], a[1], a[2]);

/** Analytic two-bone IK (law of cosines) with a pole vector. Constant lengths; never fully straight (capped at 98.5 %). */
export function ik2(root: THREE.Vector3, target: THREE.Vector3, l1: number, l2: number, pole: THREE.Vector3) {
  const d = target.clone().sub(root);
  let L = d.length();
  const dir = L > 1e-5 ? d.clone().divideScalar(L) : new THREE.Vector3(0, -1, 0);
  L = Math.min(Math.max(L, Math.abs(l1 - l2) + 0.02), (l1 + l2) * 0.985);
  const tip = root.clone().addScaledVector(dir, L);
  const cosA = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L);
  const m = l1 * cosA, h = l1 * Math.sqrt(Math.max(0, 1 - cosA * cosA));
  const perp = pole.clone().addScaledVector(dir, -pole.dot(dir));
  if (perp.lengthSq() < 1e-8) perp.set(dir.y, -dir.x, 0.3);
  perp.normalize();
  const joint = root.clone().addScaledVector(dir, m).addScaledVector(perp, h);
  return { joint, tip };
}

export interface Joints {
  spine: (t: number) => { p: THREE.Vector3; tan: THREE.Vector3 };
  front: THREE.Vector3; right: THREE.Vector3;
  chin: THREE.Vector3; head: THREE.Vector3; headAxis: THREE.Vector3;
  shoulderR: THREE.Vector3; shoulderL: THREE.Vector3; elbowR: THREE.Vector3; elbowL: THREE.Vector3; handR: THREE.Vector3; handL: THREE.Vector3;
  hipR: THREE.Vector3; hipL: THREE.Vector3; kneeR: THREE.Vector3; kneeL: THREE.Vector3; ankleR: THREE.Vector3; ankleL: THREE.Vector3;
  toeR: THREE.Vector3; toeL: THREE.Vector3;
}

export function solvePose(pose: Pose3, toCam: THREE.Vector3): Joints {
  const M = DIM;
  const P0 = v(pose.hips);
  const [ax, az] = pose.lean ?? [0, 0];
  const dir = new THREE.Vector3(Math.sin(ax), Math.cos(ax) * Math.cos(az), Math.sin(az) * Math.cos(ax)).normalize();
  const [cx, cz] = pose.bend ?? [0, 0];
  const P2 = P0.clone().addScaledVector(dir, M.spineLen);
  const P1 = P0.clone().addScaledVector(dir, M.spineLen / 2).add(new THREE.Vector3(cx, 0, cz));
  const spine = (t: number) => {
    const u = 1 - t;
    const p = P0.clone().multiplyScalar(u * u).addScaledVector(P1, 2 * u * t).addScaledVector(P2, t * t);
    const tan = P1.clone().sub(P0).multiplyScalar(2 * u).addScaledVector(P2.clone().sub(P1), 2 * t).normalize();
    return { p, tan };
  };
  const g = pose.turn;
  const front = new THREE.Vector3(Math.sin(g), 0, Math.cos(g));
  const right = new THREE.Vector3(-Math.cos(g), 0, Math.sin(g));
  const chin = spine(M.chin / M.spineLen).p;
  const c = pose.head ?? {};
  // the head tilts with the torso (sheet §1) plus its own tilt, seen from the camera (+ = towards screen left)
  const headAxis = spine(1).tan.clone().multiplyScalar(0.8).add(new THREE.Vector3(0, 0.2, 0)).normalize().applyAxisAngle(toCam, c.tilt ?? 0);
  // the bottom edge of the ink ring sits 1.08-1.10 D above the shirt hem (sheet §2)
  const head = chin.clone().addScaledVector(headAxis, 0.455).add(new THREE.Vector3(c.dx ?? 0, c.dy ?? 0, 0));
  const es = spine(M.shoulderS / M.spineLen), eh = spine(M.hipS / M.spineLen);
  const shoulderR = es.p.clone().addScaledVector(right, M.shoulderX), shoulderL = es.p.clone().addScaledVector(right, -M.shoulderX);
  const hipR = eh.p.clone().addScaledVector(right, M.hipX), hipL = eh.p.clone().addScaledVector(right, -M.hipX);
  const down = new THREE.Vector3(0, -0.4, 0);
  const poleER = pose.elbowPoleR ? v(pose.elbowPoleR) : front.clone().multiplyScalar(-0.7).addScaledVector(right, 0.6).add(down);
  const poleEL = pose.elbowPoleL ? v(pose.elbowPoleL) : front.clone().multiplyScalar(-0.7).addScaledVector(right, -0.6).add(down);
  const poleKR = pose.kneePoleR ? v(pose.kneePoleR) : front.clone().addScaledVector(right, 0.3);
  const poleKL = pose.kneePoleL ? v(pose.kneePoleL) : front.clone().addScaledVector(right, -0.3);
  const aR = ik2(shoulderR, v(pose.handR), M.upperArm, M.forearm, poleER), aL = ik2(shoulderL, v(pose.handL), M.upperArm, M.forearm, poleEL);
  const lR = ik2(hipR, v(pose.footR.p), M.thigh, M.shin, poleKR), lL = ik2(hipL, v(pose.footL.p), M.thigh, M.shin, poleKL);
  const toe = (t: THREE.Vector3, foot: Foot) => {
    const k = foot.toe ?? 0;
    return t.clone().add(new THREE.Vector3(Math.sin(foot.heading) * Math.cos(k), -Math.sin(k), Math.cos(foot.heading) * Math.cos(k)).multiplyScalar(M.foot));
  };
  return {
    spine, front, right, chin, head, headAxis,
    shoulderR, shoulderL, elbowR: aR.joint, elbowL: aL.joint, handR: aR.tip, handL: aL.tip,
    hipR, hipL, kneeR: lR.joint, kneeL: lL.joint, ankleR: lR.tip, ankleL: lL.tip,
    toeR: toe(lR.tip, pose.footR), toeL: toe(lL.tip, pose.footL),
  };
}

/** Point relative to the body: to the character's right, up and forward, measured from the shirt hem. */
export function local(hips: V3, turn: number, right: number, up: number, front: number): V3 {
  return [hips[0] - Math.cos(turn) * right + Math.sin(turn) * front, hips[1] + up, hips[2] + Math.sin(turn) * right + Math.cos(turn) * front];
}
