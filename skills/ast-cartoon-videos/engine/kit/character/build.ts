// character · build: redraws the whole character to fit the pose (the whole 2D drawing is redrawn on top every frame).
// Head = white ball with no neck; torso = narrow bean with a round section swept along the spine, with the clothes in a texture around it
// (the outline does not change when turning and the drawing slides); arms and legs = curved ink strokes through the IK joints;
// hands = small dark balls; feet = a hook of the same stroke; bandana and knot = volumes; face = a layer that slides inside the circle (k = 0.5).
import * as THREE from "three";
import { DIM, solvePose, type Joints, type Pose3, type V3 } from "./skeleton";
import { HAND_INK, applySiteLight, paintMat, inkMat, cigarTip, faceTex, bandanaTex, stripesTex, clothesTex, blobTex, INK, type Layer, type SiteLight, type Mark } from "./paint";
import { backness, edgeGeo, capGeo, makeHat, makeHair, type Hat, type Hair } from "./hats";
import { sword, hook } from "./props3";

/** 3D object attached to the torso, which turns with it: s = height (D), ang = angle around (rad, + = the character's left), out = gap, el = grip elevation, az = outward opening. */
export interface Hanging { t: "sword"; sheath: string; grip: string; s: number; ang: number; out: number; el: number; az?: number }

export interface Style3 {
  stripeA: string; stripeB: string;    // shirt (sheet §8)
  bandana: string; dots: string;
  skin: string; skinShade: [number, number, number];
  button?: string;                     // test mark for the turn strip
  width?: number;                      // bean width scale (1 = 0.73 D)
  clothes?: Layer[];                   // clothes in layers on the torso texture (when missing: striped shirt)
  hat?: Hat | null;                    // when missing: polka-dot bandana; null = no hat
  hair?: Hair;
  mark?: Mark;
  seed?: number;                       // "hand-drawn" shape of head and torso; when missing it comes from the style itself
                        // at most one mark on the face
  hangings?: Hanging[];
  // --- optional pieces; when missing, the character is the standard one ---
  furCollar?: { color: string; s?: number; thick?: number };              // fur collar with volume around the shoulders (fur coat)
  hook?: { color?: string };                                               // the left hand is a 3D hook (turns with pose.hook)
  hairs?: number;                                                          // bald with n loose hairs on the crown (they sway with head.swing)
  coatTail?: { color: string; lining?: string; length?: number };          // long coat open at the front: a tail that hangs from the waist, follows the legs and flies with pose.coat
  earring?: { side: 1 | -1; color?: string };                              // hoop earring (side −1 = left of the image with the face to camera)
  size?: number;                                                           // scale of the whole character from the feet (1.07 = 7 % taller)
  ponytail?: { color: string; band: string; az?: number; length?: number }; // braided ponytail coming out of the nape towards az (rad; 0 = the face), sways with head.swing
}
export const RED_PIRATE: Style3 = { stripeA: "#E54826", stripeB: "#F9F0E7", bandana: "#E13525", dots: "#FBEDE6", skin: "#FBF6F1", skinShade: [0.916, 0.89, 0.946] };
export const BLUE_PIRATE: Style3 = { stripeA: "#384786", stripeB: "#F5ECE8", bandana: "#2C8ADC", dots: "#F4F4FB", skin: "#FDF8F5", skinShade: [0.9, 0.885, 0.95], width: 1.04 };

export interface Env { cam: V3; light: V3; ground?: number; shadow?: string; shadowStrength?: number; shadowLength?: number; site?: SiteLight } // site: colour of the key light and point lights (neutral when missing) // shadowLength > 1: low evening light, the blob stretches away from the light

// ---------- bean profile: (s, r) by parameter q, with an analytic normal ----------
function beanProfile(q: number): { s: number; r: number } {
  const M = DIM;
  if (q < 0.3) { const a = (-Math.PI / 2) * (1 - q / 0.3); return { s: M.sb * (1 + Math.sin(a)), r: M.rmax * Math.pow(Math.cos(a), 0.72) }; }
  if (q < 0.75) { const t = (q - 0.3) / 0.45, e = (1 - Math.cos(Math.PI * t)) / 2; return { s: M.sb + (M.st - M.sb) * t, r: M.rmax + (M.rtop - M.rmax) * e }; }
  const a = ((q - 0.75) / 0.25) * (Math.PI / 2);
  return { s: M.st + (M.spineLen - M.st) * Math.sin(a), r: M.rtop * Math.cos(a) };
}
const QS: number[] = [];
for (let i = 0; i <= 8; i++) QS.push((0.3 * i) / 8);
for (let i = 1; i <= 14; i++) QS.push(0.3 + (0.45 * i) / 14);
for (let i = 1; i <= 6; i++) QS.push(0.75 + (0.25 * i) / 6);
const SEG_A = 32;

/** Bean swept along the spine. extra > 0 = ink shell (painted on the inside). Round sections: the outline does not depend on the turn. */
function beanGeo(jt: Joints, extra: number, width = 1, toCam?: THREE.Vector3, seed = 0): THREE.BufferGeometry {
  // Shape and line measured on the target style: seen from the camera the bean is not symmetric (the right side of the image more curved, the left one straighter)
  // and the outline is 0.066 D on the right, 0.023 D on the left and 0.072 D at the bottom. Computed relative to the camera: it does not turn with the body and the clothes slide inside.
  const lat = new THREE.Vector3(), rad = new THREE.Vector3(), shapeAmp = toCam ? 0.04 + 0.02 * randS(seed, 4) : 0;
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], idx: number[] = [];
  const e1 = new THREE.Vector3(), e2 = new THREE.Vector3(), n = new THREE.Vector3(), p = new THREE.Vector3();
  QS.forEach((q) => {
    const pf = (t: number) => { const o = beanProfile(t); return { s: o.s, r: o.r * width }; };
    const a0 = pf(Math.max(0, q - 1e-3)), a1 = pf(Math.min(1, q + 1e-3)), a = pf(q);
    let ds = a1.s - a0.s, dr = a1.r - a0.r; const l = Math.hypot(ds, dr) || 1; ds /= l; dr /= l;
    const nr = ds, nt = -dr; // profile normal in (radial, tangent)
    const { p: c, tan } = jt.spine(a.s / DIM.spineLen);
    e1.copy(jt.front).addScaledVector(tan, -jt.front.dot(tan)).normalize();
    e2.crossVectors(tan, e1);
    if (toCam) lat.crossVectors(tan, toCam).normalize();
    const curve = shapeAmp * Math.sin(Math.PI * Math.min(1, Math.max(0, (q - 0.08) / 0.62))), bottom = q < 0.3 ? Math.pow(1 - q / 0.3, 1.5) : 0;
    for (let j = 0; j <= SEG_A; j++) {
      const ang = (j / SEG_A - 0.5) * Math.PI * 2, co = Math.cos(ang), si = Math.sin(ang);
      n.set(0, 0, 0).addScaledVector(e1, co * nr).addScaledVector(e2, si * nr).addScaledVector(tan, nt);
      const side = toCam ? rad.set(0, 0, 0).addScaledVector(e1, co).addScaledVector(e2, si).dot(lat) : 0; // +1 = right edge of the image
      const r = a.r * (1 + side * curve), thick = toCam ? (1 + 0.48 * side) * (1 - bottom) + 1.62 * bottom : 1;
      p.copy(c).addScaledVector(e1, co * r).addScaledVector(e2, si * r).addScaledVector(n, extra * thick * (1 + (toCam ? 0.08 : 0.2) * Math.sin(q * 13 + 1)));
      pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z); uv.push(j / SEG_A, a.s / DIM.spineLen);
    }
  });
  const W = SEG_A + 1;
  for (let i = 0; i < QS.length - 1; i++) for (let j = 0; j < SEG_A; j++) {
    const a = i * W + j, b = a + 1, c = a + W, d = c + 1;
    idx.push(a, b, c, b, d, c);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

// ---------- fixed pieces (created once) ----------
const cache = new Map<string, unknown>();
function once<T>(key: string, f: () => T): T { if (!cache.has(key)) cache.set(key, f()); return cache.get(key) as T; }
const sphere = (r: number, sy = 1) => { const g = new THREE.SphereGeometry(r, 48, 32); if (sy !== 1) { g.scale(1, sy, 1); g.computeVertexNormals(); } return g; };

const CAP_R = 0.508, CAP_RY = 0.462, CAP_THETA = 1.47, CAP_Y = 0.012, CAP_TILT = -0.1;
/** Edge of the bandana: at the front and the sides as always (CAP_THETA); at the back it drops to the nape (CAP_NAPE). */
const CAP_NAPE = 2.5, limBandana = (phi: number) => CAP_THETA + (CAP_NAPE - CAP_THETA) * backness(phi), limBandanaU = (u: number) => limBandana(u * 2 * Math.PI - Math.PI / 2);
function bandanaCapGeo(extra: number): THREE.BufferGeometry {
  return capGeo(CAP_R, CAP_RY, limBandana, { extra, more: extra > 0 ? 0.05 : 0, seg: 96, rows: 28, phi0: -Math.PI / 2, vTot: 2 * CAP_THETA, low: extra > 0 ? [1.55, 1.8, 0.008] : undefined });
}

/** Torso frame at height s. */
function frame(jt: Joints, s: number) {
  const { p, tan } = jt.spine(s / DIM.spineLen), e1 = jt.front.clone().addScaledVector(tan, -jt.front.dot(tan)).normalize();
  return { p, tan, e1, e2: new THREE.Vector3().crossVectors(tan, e1) };
}
function hangingAxis(jt: Joints, c: Hanging, width: number) {
  const m = frame(jt, c.s), rad = m.e1.clone().multiplyScalar(Math.cos(c.ang)).addScaledVector(m.e2, Math.sin(c.ang)), az = c.az ?? 0;
  const base = m.p.clone().addScaledVector(rad, DIM.rmax * width + c.out);
  const dir = m.e1.clone().multiplyScalar(Math.cos(c.el) * Math.cos(az)).addScaledVector(rad, Math.cos(c.el) * Math.sin(az)).addScaledVector(m.tan, Math.sin(c.el)).normalize();
  return { base, dir };
}
/** Point on the grip of a hanging object where the ball hand rests. */
export function gripOf(jt: Joints, c: Hanging, width = 1): THREE.Vector3 { const { base, dir } = hangingAxis(jt, c, width); return base.addScaledVector(dir, 0.42); }

/** Fixed seed per character: the "hand-drawn" shape does not tremble between frames. */
function seedOf(sty: Style3): number {
  if (sty.seed !== undefined) return sty.seed;
  const t = JSON.stringify([sty.bandana, sty.stripeA, sty.clothes ?? 0, sty.hat ?? 0, sty.hair ?? 0]); let h = 7;
  for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) % 9973;
  return h;
}
function randS(s: number, i: number): number { const v = Math.sin(s * 12.9898 + i * 78.233) * 43758.5453; return v - Math.floor(v); }
/** Head shape seen from the camera (does not turn with the body): a slightly irregular oval, 0.973 to 1.007 of the radius. */
const headShape = (a: number, s: number) => 0.99 + 0.01 * Math.cos(2 * a - 6.283 * randS(s, 1)) + 0.007 * Math.cos(3 * a - 6.283 * randS(s, 2));
/** Head outline thickness as measured on the target style (in D): 0.055 on the right, 0.023 on the left and 0.075 at the chin. */
const headInkWidth = (a: number, s: number) => {
  const below = Math.pow(Math.max(0, -Math.sin(a)), 1.3);
  return 0.039 + 0.016 * Math.cos(a - 0.3 * (randS(s, 3) - 0.5)) + 0.036 * below * (1 + 0.45 * Math.cos(a)) + 0.003 * Math.sin(3 * a + 0.7) + 0.002 * Math.sin(5 * a + 2.1);
};
/** Head skin: a ball with the irregular shape, facing the camera. */
function skinGeo(s: number): THREE.BufferGeometry {
  const g = new THREE.SphereGeometry(1, 48, 32), q = g.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < q.count; i++) { const x = q.getX(i), y = q.getY(i), m = headShape(Math.atan2(y, x), s); q.setXYZ(i, x * m * DIM.headR, y * m * DIM.headR * DIM.headH, q.getZ(i) * DIM.headR); }
  g.computeVertexNormals(); return g;
}
/** Ink ring of the head: follows the irregular shape and its thickness is asymmetric (fatter on the right of the image and at the bottom). */
function ringGeo(s = 0): THREE.BufferGeometry {
  const N = 96, pos: number[] = [0, 0, 0], idx: number[] = [];
  for (let i = 0; i <= N; i++) {
    const a = (i / N) * Math.PI * 2, t = headInkWidth(a, s), f = headShape(a, s);
    pos.push((DIM.headR * f + t) * Math.cos(a), (DIM.headR * DIM.headH * f + t) * Math.sin(a), 0);
    if (i > 0) idx.push(0, i, i + 1);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); return g;
}
/** J-shaped arm (sheet §4): almost straight from the shoulder to the elbow and a tight curve, with no corner, towards the hand. */
function curveJ(h: THREE.Vector3, c: THREE.Vector3, m: THREE.Vector3): THREE.Vector3[] {
  const p1 = h.clone().lerp(c, 0.7), p2 = c.clone().lerp(m, 0.5), out: THREE.Vector3[] = [];
  for (let i = 0; i <= 12; i++) { const t = i / 12, u = 1 - t; out.push(h.clone().multiplyScalar(u * u * u).addScaledVector(p1, 3 * u * u * t).addScaledVector(p2, 3 * u * t * t).addScaledVector(m, t * t * t)); }
  return out;
}

/** Curved ink stroke through root → joint → tip (a smooth curve, never a corner), with round ends. */
function stroke(g: THREE.Group, trash: THREE.BufferGeometry[], pts: THREE.Vector3[], radius: number, mat: THREE.Material) {
  const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
  const geo = new THREE.TubeGeometry(curve, pts.length > 2 ? 28 : 6, radius, 8, false);
  trash.push(geo); g.add(new THREE.Mesh(geo, mat));
  const ball = once("ball", () => new THREE.SphereGeometry(1, 12, 8));
  for (const p of [pts[0], pts[pts.length - 1]]) { const m = new THREE.Mesh(ball, mat); m.position.copy(p); m.scale.setScalar(radius); g.add(m); }
}

void sphere;
export function buildCharacter(pose: Pose3, sty: Style3, env: Env): THREE.Group {
  const M = DIM, g = new THREE.Group(), trash: (THREE.BufferGeometry | THREE.Texture | THREE.Material)[] = [];
  const cam = new THREE.Vector3(...env.cam);
  const toCam0 = cam.clone().sub(new THREE.Vector3(pose.hips[0], pose.hips[1] + 1.5, pose.hips[2])).normalize();
  const jt = solvePose(pose, toCam0);
  const kl = env.light.join(","), seed = seedOf(sty);
  const ink = once("ink", () => inkMat(INK)), inkInner = once("inkB", () => inkMat(INK, THREE.BackSide)), handMat = once("hand", () => inkMat(HAND_INK));

  // --- torso: bean with the shirt around it ---
  const clothesMat = sty.clothes
    ? once(`clothes3|${JSON.stringify(sty.clothes)}|${kl}`, () => paintMat({ map: clothesTex(sty.clothes!, M.spineLen), shade: [0.64, 0.56, 0.76], bright: 0.06, rim: 0.14, paint: 0.6, light: env.light }))
    : once(`clothes|${sty.stripeA}|${sty.stripeB}|${sty.button}|${kl}`, () => paintMat({ map: stripesTex(sty.stripeA, sty.stripeB, M.spineLen, sty.button), shade: [0.84, 0.78, 0.88], bright: 0.04, rim: 0.1, paint: 0.5, light: env.light }));
  const gT = beanGeo(jt, 0, sty.width ?? 1, toCam0, seed), gTh = beanGeo(jt, M.inkTorso, sty.width ?? 1, toCam0, seed); trash.push(gT, gTh);
  g.add(new THREE.Mesh(gT, clothesMat), new THREE.Mesh(gTh, inkInner));

  // --- arms and legs: 0.06 D stroke through the joints; ball hands; hook feet ---
  const gt = g as THREE.Group, bg = trash as THREE.BufferGeometry[];
  // rubber arm: a slightly thicker stroke from the shoulder through the given points; the ball hand goes on the last one
  const rR = pose.rubber?.R?.length ? [jt.shoulderR, ...pose.rubber.R.map((q) => new THREE.Vector3(...q))] : null, rL = pose.rubber?.L?.length ? [jt.shoulderL, ...pose.rubber.L.map((q) => new THREE.Vector3(...q))] : null;
  if (rR) jt.handR = rR[rR.length - 1].clone(); if (rL) jt.handL = rL[rL.length - 1].clone();
  stroke(gt, bg, rR ?? curveJ(jt.shoulderR, jt.elbowR, jt.handR), rR ? M.stroke * (pose.rubber?.r ?? 1.12) : M.stroke, ink);
  stroke(gt, bg, rL ?? curveJ(jt.shoulderL, jt.elbowL, jt.handL), rL ? M.stroke * (pose.rubber?.r ?? 1.12) : M.stroke, ink);
  // hangings: 3D objects attached to the torso (they turn with it)
  for (const c of sty.hangings ?? []) {
    const { base, dir } = hangingAxis(jt, c, sty.width ?? 1), o = sword(c.sheath, c.grip, env.light);
    o.position.copy(base); o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir); g.add(o);
  }
  stroke(gt, bg, [jt.hipR, jt.kneeR, jt.ankleR], M.stroke, ink);
  stroke(gt, bg, [jt.hipL, jt.kneeL, jt.ankleL], M.stroke, ink);
  stroke(gt, bg, [jt.ankleR, jt.toeR], M.stroke * 1.1, ink);
  stroke(gt, bg, [jt.ankleL, jt.toeL], M.stroke * 1.1, ink);
  const ball = once("ball", () => new THREE.SphereGeometry(1, 12, 8)), ballFine = once("ballF", () => new THREE.SphereGeometry(1, 24, 16));
  for (const p of sty.hook ? [jt.handR] : [jt.handR, jt.handL]) { const m = new THREE.Mesh(ballFine, handMat); m.position.copy(p); m.scale.setScalar(M.hand * ((p === jt.handR && rR) || (p === jt.handL && rL) ? pose.rubber?.fist ?? 1 : 1)); g.add(m); }   // bigger rubber fist if asked for
  if (sty.hook) {   // hook: comes out of the forearm and its curve lies flat to the camera
    const o = hook(env.light, sty.hook.color), ey = jt.handL.clone().sub(jt.elbowL).normalize(), ez = toCam0.clone().addScaledVector(ey, -toCam0.dot(ey)).normalize(), ex = new THREE.Vector3().crossVectors(ey, ez);
    o.position.copy(jt.handL); o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(ex, ey, ez)); o.rotateY(pose.hook ?? 0); g.add(o);
  }
  const flap = pose.coat ?? 0;
  if (sty.coatTail) {   // coat tail: half a bell open at the front, from the waist to mid-leg; the hem follows the knees and flies
    const fa = sty.coatTail, m0 = frame(jt, 0.34), L = fa.length ?? 0.78, R0 = M.rmax * (sty.width ?? 1) + 0.012, A0 = 0.62, NA = 26, NR = 5;
    const knee = jt.kneeR.clone().add(jt.kneeL).multiplyScalar(0.5), hem = m0.p.clone(); hem.y -= L; hem.x += (knee.x - m0.p.x) * 0.55; hem.z += (knee.z - m0.p.z) * 0.55; hem.addScaledVector(m0.e2, 0.16 * flap).addScaledVector(m0.e1, -0.05 - 0.05 * Math.abs(flap));
    const make = (extra: number) => { const pos: number[] = [], idx: number[] = [];
      for (let j = 0; j <= NR; j++) { const t = j / NR, c = m0.p.clone().lerp(hem, t), bulge = 0.06 * Math.sin(Math.PI * t);
        for (let i = 0; i <= NA; i++) { const a = A0 + ((2 * Math.PI - 2 * A0) * i) / NA, r = R0 * (1 + 0.42 * t + 0.035 * t * Math.sin(a * 5 + seed)) + bulge + extra, p = c.clone().addScaledVector(m0.e1, Math.cos(a) * r).addScaledVector(m0.e2, Math.sin(a) * r); if (j === NR) p.y -= extra + 0.02 * Math.sin(a * 3 + 1); if (j === 0) p.y += extra; pos.push(p.x, p.y, p.z); } }
      for (let j = 0; j < NR; j++) for (let i = 0; i < NA; i++) { const a = j * (NA + 1) + i, b = a + NA + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
      const ge = new THREE.BufferGeometry(); ge.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); ge.setIndex(idx); ge.computeVertexNormals(); trash.push(ge); return ge; };
    const tailMat = once(`tail|${fa.color}|${kl}`, () => paintMat({ color: fa.color, shade: [0.6, 0.56, 0.74], bright: 0.07, rim: 0.2, paint: 0.8, light: env.light }));
    const liningMat = once(`tailL|${fa.lining ?? fa.color}|${kl}`, () => paintMat({ color: fa.lining ?? fa.color, shade: [0.6, 0.54, 0.7], bright: 0.03, rim: 0.05, paint: 0.8, light: env.light, side: THREE.BackSide }));
    const gf = make(0); g.add(new THREE.Mesh(gf, tailMat), new THREE.Mesh(gf, liningMat), new THREE.Mesh(make(0.03), inkInner));
  }
  if (sty.furCollar) {   // fur collar: big, over the shoulders, made of POINTED TUFTS (cones with an ink shell) in two rows; lower at the front
    const cp = sty.furCollar, mc = frame(jt, cp.s ?? 1.0), R = M.rtop * (sty.width ?? 1) + 0.04, gr = cp.thick ?? 0.17;
    const furMat = once(`fur3|${cp.color}|${kl}`, () => paintMat({ color: cp.color, shade: [0.8, 0.66, 0.62], bright: 0.05, rim: 0.14, paint: 1, light: env.light }));
    const cone = once("furCone", () => new THREE.ConeGeometry(1, 1, 9, 1).translate(0, 0.5, 0)), Yv = new THREE.Vector3(0, 1, 0);
    for (let row = 0; row < 2; row++) { const n = row ? 15 : 12;
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2 + 0.28 + row * 0.21, fr = Math.max(0, Math.cos(a)), r = gr * (0.84 + 0.3 * randS(seed, 20 + i + row * 17)) * (row ? 0.82 : 1);
        const rad = mc.e1.clone().multiplyScalar(Math.cos(a)).addScaledVector(mc.e2, Math.sin(a));
        const p = mc.p.clone().addScaledVector(rad, R + row * 0.1).addScaledVector(mc.tan, 0.03 * Math.sin(i * 2.3) - 0.1 * fr - row * 0.13);
        const b = new THREE.Mesh(ballFine, furMat); b.position.copy(p); b.scale.setScalar(r); const h = new THREE.Mesh(ballFine, inkInner); h.position.copy(p); h.scale.setScalar(r + 0.03); g.add(b, h);
        const dir = rad.clone().multiplyScalar(0.9).addScaledVector(mc.tan, (row ? -0.75 : 0.1) + 0.35 * (randS(seed, 60 + i + row * 31) - 0.5)).addScaledVector(mc.e2, 0.3 * Math.sin(i * 1.9 + row) - 0.22 * flap).normalize(), q = new THREE.Quaternion().setFromUnitVectors(Yv, dir), ln = r * (1.75 + 0.7 * randS(seed, 90 + i + row * 13));
        const c1 = new THREE.Mesh(cone, furMat); c1.position.copy(p).addScaledVector(dir, r * 0.35); c1.quaternion.copy(q); c1.scale.set(r * 0.74, ln, r * 0.74);
        const c2 = new THREE.Mesh(cone, inkInner); c2.position.copy(p).addScaledVector(dir, r * 0.35 - 0.012); c2.quaternion.copy(q); c2.scale.set(r * 0.74 + 0.028, ln + 0.07, r * 0.74 + 0.028); g.add(c1, c2);
      } }
  }
  void ball;

  // --- head: white ball, pushed towards the camera so it covers the top of the torso (closed ink ring, no neck) ---
  const toCam = cam.clone().sub(jt.head); const dist = toCam.length(); toCam.normalize();
  const BIAS = 0.42, kc = 1 - BIAS / dist;
  const head = new THREE.Group();
  head.position.copy(jt.head).addScaledVector(toCam, BIAS); head.scale.setScalar(kc);
  const headTurn = pose.head?.turn ?? pose.turn;
  head.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), jt.headAxis).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), headTurn));
  const skinMat = once(`skin|${sty.skin}|${kl}`, () => paintMat({ color: sty.skin, shade: sty.skinShade, bright: 0.012, rim: 0.0, paint: 0.3, light: env.light }));
  // ink ring: a disc facing the camera in the plane of the head centre, in front of the torso (closed ring, sheet §1);
  // it sits 0.013 D lower: the line is 1.5 times thicker at the chin (sheet §3)
  const yf0 = jt.headAxis.clone().addScaledVector(toCam, -jt.headAxis.dot(toCam)).normalize(), xf0 = new THREE.Vector3().crossVectors(yf0, toCam);
  const ring = new THREE.Mesh(once(`gRing3|${seed}`, () => ringGeo(seed)), ink);
  ring.position.copy(head.position); ring.scale.setScalar(kc);
  ring.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(xf0, yf0, toCam)); g.add(ring);
  // skin: irregular ball facing the camera (the head outline does not turn with the body)
  const skin = new THREE.Mesh(once(`gSkin|${seed}`, () => skinGeo(seed)), skinMat); skin.position.copy(head.position); skin.scale.setScalar(kc); skin.quaternion.copy(ring.quaternion); g.add(skin);
  // bandana: cap with polka dots, gradient and a sheen patch; ink edge; knot at the back
  if (sty.hair) head.add(makeHair(sty.hair, env.light));
  if (sty.hat) { const o = makeHat(sty.hat, env.light); o.position.y += pose.head?.hatY ?? 0; o.rotation.x += pose.head?.hatTilt ?? 0; head.add(o); }
  if (sty.hat === undefined) {
    const bandanaMat = once(`band|${sty.bandana}|${kl}`, () => paintMat({ map: bandanaTex(sty.bandana, sty.dots, CAP_R, CAP_THETA, limBandanaU), shade: [0.72, 0.56, 0.62], bright: 0.04, rim: 0.1, sheen: 0.5, paint: 1, light: env.light }));
    const bandanaPlainMat = once(`bandP|${sty.bandana}|${kl}`, () => paintMat({ color: sty.bandana, shade: [0.72, 0.56, 0.62], bright: 0.04, rim: 0.1, paint: 1, light: env.light }));
    const bandana = new THREE.Group(); bandana.position.y = CAP_Y + (pose.head?.hatY ?? 0); bandana.rotation.x = CAP_TILT + (pose.head?.hatTilt ?? 0); head.add(bandana);
    bandana.add(new THREE.Mesh(once("gCap3", () => bandanaCapGeo(0)), bandanaMat), new THREE.Mesh(once("gCapH3", () => bandanaCapGeo(0.042)), inkInner));
    const yb = CAP_RY * Math.cos(CAP_THETA), rb = CAP_R * Math.sin(CAP_THETA);
    bandana.add(new THREE.Mesh(once("gEdge3", () => edgeGeo(CAP_R, CAP_RY, limBandana, { extra: 0.004, radius: 0.027, n: 192 })), ink)); // ink edge: follows the bandana down to the nape
    const az = 2.3, nx = Math.sin(az) * (rb + 0.07), nz = Math.cos(az) * (rb + 0.07);
    const piece = (x: number, y: number, z: number, sx: number, sy: number, sz: number, rz: number) => {
      const grp = new THREE.Group(); grp.position.set(x, y, z); grp.rotation.set(0.25, 0, rz);
      const a = new THREE.Mesh(ballFine, bandanaPlainMat); a.scale.set(sx, sy, sz);
      const b = new THREE.Mesh(ballFine, inkInner); b.scale.set(sx + 0.03, sy + 0.03, sz + 0.03);
      grp.add(a, b); bandana.add(grp);
    };
    piece(nx, yb + 0.0, nz, 0.062, 0.062, 0.06, 0);
    piece(nx + 0.09, yb - 0.12, nz - 0.05, 0.05, 0.14, 0.022, 0.65); // flat loops of the knot
    piece(nx - 0.03, yb - 0.15, nz - 0.08, 0.046, 0.13, 0.022, -0.2);
  }
  // --- loose hairs, ponytail and the eye-patch strap: they hang from the head and turn with it ---
  const swing = pose.head?.swing ?? 0;
  if (sty.hairs) for (let i = 0; i < sty.hairs; i++) {
    const a = (i - (sty.hairs - 1) / 2) * 0.34, d = i % 2 ? 1 : -1, x0 = Math.sin(a) * 0.2, y0 = 0.455 * Math.cos(a * 0.9), L = 0.2 + 0.1 * randS(seed, 30 + i);
    stroke(head, bg, [new THREE.Vector3(x0, y0 - 0.03, 0.05), new THREE.Vector3(x0 + d * 0.02, y0 + L * 0.7, 0.05), new THREE.Vector3(x0 + d * (0.1 + 0.25 * L) + swing * 0.1, y0 + L, 0.05), new THREE.Vector3(x0 + d * (0.2 + 0.5 * L) + swing * 0.2, y0 + L * 0.55 - Math.abs(swing) * 0.03, 0.05)], 0.0125, ink);
  }
  if (sty.earring) {   // earring: small gold hoop hanging from the side of the head
    const ar = sty.earring, gA = once("hoopG", () => new THREE.TorusGeometry(0.052, 0.015, 8, 20)), gAh = once("hoopGh", () => new THREE.TorusGeometry(0.052, 0.027, 8, 20));
    const mA = once(`hoop|${ar.color ?? "#F2B92E"}|${kl}`, () => paintMat({ color: ar.color ?? "#F2B92E", shade: [0.8, 0.6, 0.46], bright: 0.12, rim: 0.16, paint: 1, light: env.light }));
    const p = new THREE.Vector3(ar.side * 0.468, -0.2 - 0.008 * Math.abs(swing), 0.1), a1 = new THREE.Mesh(gA, mA), a2 = new THREE.Mesh(gAh, inkInner);
    for (const o of [a1, a2]) { o.position.copy(p); o.rotation.set(0, ar.side * 0.5, 0.25 * swing); head.add(o); }
  }
  if (sty.ponytail) {   // tarred braid: black, THIN, with a bow; it falls close to the nape and sways with the head
    const co = sty.ponytail, az = co.az ?? -2.3, L = co.length ?? 0.44, h = new THREE.Vector3(Math.sin(az), 0, Math.cos(az)), lat = new THREE.Vector3(Math.cos(az), 0, -Math.sin(az));
    const p0 = new THREE.Vector3(0.455 * Math.sin(az), -0.2, 0.455 * Math.cos(az)), N = 9; let end = p0;
    const braidMat = once(`braid|${co.color}|${kl}`, () => paintMat({ color: co.color, shade: [0.6, 0.6, 0.78], bright: 0.14, rim: 0.22, paint: 1, light: env.light }));
    const bowMat = once(`braidB|${co.band}|${kl}`, () => paintMat({ color: co.band, shade: [0.7, 0.58, 0.64], bright: 0.04, rim: 0.1, paint: 1, light: env.light }));
    const pt = (t: number) => p0.clone().addScaledVector(h, 0.035 + 0.03 * Math.sin(Math.PI * Math.min(1, t * 1.6))).addScaledVector(lat, swing * 0.26 * t * t).add(new THREE.Vector3(0, -0.03 - L * t + 0.05 * Math.abs(swing) * t * t, 0));
    for (let i = 0; i < N; i++) {   // links of the braid, alternating from one side to the other
      const t = i / (N - 1), r = 0.036 - 0.014 * t, p = pt(t).addScaledVector(lat, (i % 2 ? 1 : -1) * 0.011 * (1 - t));
      const b = new THREE.Mesh(ballFine, braidMat); b.position.copy(p); b.scale.set(r, r * 1.5, r); const hh = new THREE.Mesh(ballFine, inkInner); hh.position.copy(p); hh.scale.set(r + 0.02, r * 1.5 + 0.02, r + 0.02); head.add(b, hh); end = p;
    }
    const knot = pt(0.04);   // bow: knot and two loops, with two ends hanging down
    for (const [dx2, dy2, sx, sy] of [[0, 0, 0.03, 0.03], [-0.06, 0.012, 0.045, 0.028], [0.06, 0.012, 0.045, 0.028], [-0.028, -0.06, 0.016, 0.04], [0.028, -0.06, 0.016, 0.04]] as const) {
      const p = knot.clone().addScaledVector(lat, dx2).addScaledVector(h, 0.012).add(new THREE.Vector3(0, dy2, 0));
      const b = new THREE.Mesh(ballFine, bowMat); b.position.copy(p); b.scale.set(sx, sy, 0.022); b.lookAt(p.clone().add(h)); const hh = new THREE.Mesh(ballFine, inkInner); hh.position.copy(p); hh.scale.set(sx + 0.018, sy + 0.018, 0.04); hh.quaternion.copy(b.quaternion); head.add(b, hh);
    }
    g.userData.ponytail = end.clone().multiplyScalar(kc).applyQuaternion(head.quaternion).add(head.position);   // tip of the ponytail in the world (to tie it)
  }
  if (pose.face.patch) {   // the eye-patch strap at the back: an arc over the hair that continues the line of the face canvas
    const q = pose.face.patch, px = (q.p * 0.285) / 2, py = (pose.face.eyesY ?? 0) - (q.raise ?? 0) + 0.004, k = 0.64 * Math.max(-1, Math.min(1, q.p)), pts: THREE.Vector3[] = [];
    for (let i = 0; i <= 16; i++) {
      const phi = 2.05 + ((2 * Math.PI - 4.1) * i) / 16; let R = 0.55, y = 0;
      for (let j = 0; j < 3; j++) { y = -(py + k * (R * Math.sin(phi) - px)); R = 0.56 * Math.sqrt(Math.max(0.06, 1 - (y / 0.53) * (y / 0.53))); }
      pts.push(new THREE.Vector3(R * Math.sin(phi), y, R * Math.cos(phi)));
    }
    const geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 32, 0.014, 6, false); trash.push(geo); head.add(new THREE.Mesh(geo, once("strap", () => inkMat("#1F1A22"))));
  }
  g.add(head);

  // --- face: a layer facing the camera; the features slide k·t and compress 1 − k·|t| (k = 0.5); from behind there is no face ---
  const camAz = Math.atan2(toCam.x, toCam.z);
  let rel = headTurn - camAz; rel = Math.atan2(Math.sin(rel), Math.cos(rel));
  const a = Math.abs(rel), sg = Math.sign(rel);
  if (a < 2.6) {
    const K = 0.5;
    const G60 = Math.PI / 3, G90 = Math.PI / 2;
    const slide = a <= G60 ? K * Math.sin(a) : a <= G90 ? 0.433 + 0.42 * ((a - G60) / (G90 - G60)) : 0.853 + 0.17 * ((a - G90) / (Math.PI / 4)); // in R: k·sin up to 60°, then to the edge
    const comp = Math.max(0.3, 1 - K * Math.min(1, a <= Math.PI / 2 ? Math.sin(a) : 1 + (a - Math.PI / 2)));
    const tex = faceTex(pose.face, (sg * slide) / 2, pose.head?.faceY ?? 0, comp, sty.skin, sty.mark); trash.push(tex);
    const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false, depthWrite: false }); trash.push(mat);
    // with the camera closer than ~1.2 D to the head the face layer sat <0.05 m from the lens and the near plane clipped it:
    //  the face vanished. Now the layer never comes closer than 0.2 D (0.1 m) to the camera, without going behind the front of the head (≈ kc·(dist − 0.52)); the size on screen does not change.
    const AHEAD = 0.57, dCam = Math.max(dist - (BIAS + AHEAD), Math.min(0.2, 0.6 * kc * (dist - 0.52))), kf = dCam / dist;
    const face = new THREE.Mesh(once("gFace", () => new THREE.PlaneGeometry(1.05, 1.05)), mat);
    face.position.copy(jt.head).addScaledVector(toCam, dist - dCam); face.scale.setScalar(kf);
    const yf = jt.headAxis.clone().addScaledVector(toCam, -jt.headAxis.dot(toCam)).normalize(), xf = new THREE.Vector3().crossVectors(yf, toCam);
    face.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(xf, yf, toCam));
    face.renderOrder = 5; g.add(face);
    if (pose.face.cigar && (pose.face.cigar.nose ?? 0) > 0.01) {   // smoke out of the nose: two jets that drop and open out
      const pu = pose.face.cigar, nz = pu.nose!, th = once("blobTex", () => blobTex()), b0 = face.position.clone().addScaledVector(xf, ((sg * slide) / 2) * kf).addScaledVector(yf, -((pose.face.eyesY ?? 0) + (pose.head?.faceY ?? 0) + 0.125) * kf);
      for (const l of [-1, 1]) for (let i = 0; i < 4; i++) {
        const e = (((pu.t / 16 + i / 4) % 1) + 1) % 1, mh = new THREE.MeshBasicMaterial({ map: th, color: "#F4F0EA", transparent: true, opacity: 0.62 * Math.min(1, e * 6) * (1 - e) * nz, depthWrite: false, toneMapped: false }); trash.push(mh);
        const m = new THREE.Mesh(once("gSmoke", () => new THREE.PlaneGeometry(1, 1)), mh);
        m.position.copy(b0).addScaledVector(xf, l * (0.025 + 0.2 * e) * kf).addScaledVector(yf, -(0.02 + 0.2 * e - 0.16 * e * e) * kf); m.scale.setScalar((0.05 + 0.17 * e) * kf); m.quaternion.copy(face.quaternion); m.renderOrder = 7; g.add(m);
        const mo = new THREE.MeshBasicMaterial({ map: th, color: "#7A7390", transparent: true, opacity: 0.5 * mh.opacity, depthWrite: false, toneMapped: false }); trash.push(mo);
        const m2 = new THREE.Mesh(m.geometry, mo); m2.position.copy(m.position); m2.scale.copy(m.scale).multiplyScalar(1.22); m2.quaternion.copy(m.quaternion); m2.renderOrder = 6; g.add(m2);
      }
    }
    if (pose.face.cigar) {   // cigar smoke: soft puffs rising from the tip, in the plane of the face
      const pu = pose.face.cigar, pp = cigarTip(pose.face, (sg * slide) / 2, pose.head?.faceY ?? 0, comp), up = new THREE.Vector3(0, 1, 0).addScaledVector(toCam, -toCam.y).normalize();
      const base = face.position.clone().addScaledVector(xf, pp[0] * kf).addScaledVector(yf, -pp[1] * kf), th = once("blobTex", () => blobTex());
      for (let i = 0; i < 5; i++) {
        const e = (((pu.t / 34 + i / 5) % 1) + 1) % 1, mh = new THREE.MeshBasicMaterial({ map: th, color: "#F4F0EA", transparent: true, opacity: 0.6 * Math.min(1, e * 7) * (1 - e) * (pu.smoke ?? 1), depthWrite: false, toneMapped: false }); trash.push(mh);
        const m = new THREE.Mesh(once("gSmoke", () => new THREE.PlaneGeometry(1, 1)), mh);
        m.position.copy(base).addScaledVector(up, (0.05 + 0.75 * e) * kf).addScaledVector(xf, (0.07 * Math.sin(e * 6 + i * 2.1) + 0.12 * e) * kf);
        m.scale.setScalar((0.08 + 0.22 * e) * kf); m.quaternion.copy(face.quaternion); m.renderOrder = 7; g.add(m);
        const mo = new THREE.MeshBasicMaterial({ map: th, color: "#7A7390", transparent: true, opacity: 0.55 * mh.opacity, depthWrite: false, toneMapped: false }); trash.push(mo);   // mauve rim: the smoke also reads over a light sky
        const m2 = new THREE.Mesh(m.geometry, mo); m2.position.copy(m.position); m2.scale.copy(m.scale).multiplyScalar(1.22); m2.quaternion.copy(m.quaternion); m2.renderOrder = 6; g.add(m2);
      }
    }
  }

  // --- contact shadow: a blob under the body, shifted away from the light, and a tighter one under each planted foot ---
  const y0 = env.ground ?? 0, ts = once("blobTex", () => blobTex());
  const shadowMat = once(`shadow|${env.shadow}|${env.shadowStrength}`, () => new THREE.MeshBasicMaterial({ map: ts, color: env.shadow ?? "#3A2018", transparent: true, opacity: env.shadowStrength ?? 0.42, depthWrite: false, toneMapped: false }));
  const plane = once("gPlane", () => new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2));
  const blob = (x: number, z: number, sx: number, sz: number, order: number) => { const m = new THREE.Mesh(plane, shadowMat); m.position.set(x, y0 + 0.004 * order, z); m.scale.set(sx, 1, sz); m.renderOrder = -2 + order; g.add(m); };
  const lx = -env.light[0], lz = -env.light[2], ll = Math.hypot(lx, lz) || 1, height = Math.max(0, pose.hips[1] - y0);
  const mx = (jt.ankleR.x + jt.ankleL.x) / 2 * 0.5 + pose.hips[0] * 0.5, mz = (jt.ankleR.z + jt.ankleL.z) / 2 * 0.5 + pose.hips[2] * 0.5, stretch = env.shadowLength ?? 1;
  if (stretch > 1) { // low light: a long blob turned away from the light
    const m = new THREE.Mesh(plane, shadowMat); m.position.set(mx + (lx / ll) * 0.36 * stretch, y0 + 0.004, mz + (lz / ll) * 0.36 * stretch); m.scale.set(1.05, 1, 1.1 * stretch); m.rotation.y = Math.atan2(lx, lz); m.renderOrder = -1; g.add(m);
  } else blob(mx + (lx / ll) * 0.22, mz + (lz / ll) * 0.22, 1.5 - height * 0.15, 0.8, 1);
  for (const [t, p] of [[jt.ankleR, jt.toeR], [jt.ankleL, jt.toeL]] as const) {
    const h = t.y - y0; if (h > 0.3) continue;
    blob((t.x + p.x) / 2, (t.z + p.z) / 2, 0.5 * (1 - h), 0.3 * (1 - h), 2);
  }
  if (sty.size && sty.size !== 1) {   // taller from the feet: the ground does not move
    const ys = Math.min(jt.ankleR.y, jt.ankleL.y, jt.toeR.y, jt.toeL.y) - M.stroke * 1.1, k = sty.size;
    g.scale.setScalar(k); g.position.set(pose.hips[0] * (1 - k), ys * (1 - k), pose.hips[2] * (1 - k)); g.userData.size = { k, pivot: [pose.hips[0], ys, pose.hips[2]] };
  }
  applySiteLight(g, env.site); // also with no site: it resets the shared cached materials to neutral
  g.userData.trash = trash; g.userData.joints = jt;
  return g;
}

export function disposeCharacter(g: THREE.Object3D) {
  for (const b of (g.userData.trash ?? []) as { dispose: () => void }[]) b.dispose();
}
