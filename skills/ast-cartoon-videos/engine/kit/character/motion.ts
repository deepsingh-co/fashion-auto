// character · motion: walking with planted feet, blinks and face changes. Everything is a pure function of the frame (sheet §11).
import type { Face, MouthShape, Foot, V3 } from "./skeleton";

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (x: number) => { const t = clamp(x); return t * t * (3 - 2 * t); };
export const ramp = (f: number, a: number, b: number) => smooth((f - a) / (b - a));
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const mix3 = (a: V3, b: V3, t: number): V3 => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

/** Step measured on the target style: 10.6 f (sheet §11). */
export const STEP_F = 10.6;
const ANKLE = 0.034;

type XZ = [number, number];
/** Three-stride plan: the R foot lands on R[0] → R[1] → R[2] and the L foot on L[0] → L[1]. Each station is a fixed point in the world. */
export interface WalkPlan { f0: number; R: [XZ, XZ, XZ]; L: [XZ, XZ]; headR: [number, number, number]; headL: [number, number]; height: number; drop: number }

/** Default stations: stride L between the feet at each double support (sheet: 1.07-1.25 D). */
export function stations(origin: XZ, heading: number, L: number, width: number): { R: [XZ, XZ, XZ]; L: [XZ, XZ] } {
  const u: XZ = [Math.sin(heading), Math.cos(heading)], r: XZ = [-Math.cos(heading), Math.sin(heading)];
  const p = (s: number, lat: number): XZ => [origin[0] + u[0] * s + r[0] * lat, origin[1] + u[1] * s + r[1] * lat];
  return { R: [p(-0.08, width), p(L, width), p(2 * L - 0.14, width)], L: [p(0.06, -width), p(2 * L + 0.06, -width)] };
}

export function swingFoot(q: number, a: XZ, b: XZ, ra: number, rb: number, lift: number): Foot {
  const e = smooth(q);
  const y = ANKLE + lift * Math.sin(Math.PI * Math.pow(clamp(q), 0.8));
  const toe = 1.0 * Math.sin(Math.PI * q) * (1 - q) - 0.45 * Math.sin(Math.PI * clamp((q - 0.62) / 0.38));
  return { p: [mix(a[0], b[0], e), y, mix(a[1], b[1], e)], heading: mix(ra, rb, e), toe };
}
const planted = (a: XZ, r: number): Foot => ({ p: [a[0], ANKLE, a[1]], heading: r, toe: 0 });

/** Returns hips and feet at frame f. While planted, each foot ALWAYS returns the same world point (planted feet). */
export function walk(pl: WalkPlan, f: number) {
  const T = STEP_F, tau = clamp(f - pl.f0, 0, 3 * T), k = Math.min(2, Math.floor(tau / T)), q = clamp(tau / T - k);
  const footR = k === 0 ? swingFoot(q, pl.R[0], pl.R[1], pl.headR[0], pl.headR[1], 0.34) : k === 1 ? planted(pl.R[1], pl.headR[1]) : swingFoot(q, pl.R[1], pl.R[2], pl.headR[1], pl.headR[2], 0.26);
  const footL = k === 1 ? swingFoot(q, pl.L[0], pl.L[1], pl.headL[0], pl.headL[1], 0.42) : planted(k === 0 ? pl.L[0] : pl.L[1], k === 0 ? pl.headL[0] : pl.headL[1]);
  const m = (a: XZ, b: XZ): XZ => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  const knots = [m(pl.R[0], pl.L[0]), m(pl.R[1], pl.L[0]), m(pl.R[1], pl.L[1]), m(pl.R[2], pl.L[1])];
  const x = mix(knots[k][0], knots[k + 1][0], q), z = mix(knots[k][1], knots[k + 1][1], q);
  const env = ramp(tau, 0, T / 2) * (1 - ramp(tau, 2.5 * T, 3 * T));
  const phi = (Math.PI * tau) / T;
  // the head drops when the foot lands and rises on the passing step: a bounce of `drop` peak to peak (sheet: 0.18 D)
  const y = pl.height - pl.drop * Math.pow(Math.cos(phi), 2) * env;
  return { hips: [x, y, z] as V3, footR, footL, env, phi, forwardR: -Math.cos(phi) * env };
}

/** 4 f blink that starts at each frame in `when`. */
export function blinkAt(f: number, when: number[]): number {
  for (const c of when) { const d = f - c; if (d >= 0 && d < 4) return [0.65, 1, 1, 0.5][Math.floor(d)]; }
  return 0;
}

/** Face change in ~10 f: the eyes change inside a blink (f3-f6) and the mouth afterwards (f6-f8), with an in-between drawing. */
export function faceChange(a: Face, b: Face, q: number): Face {
  if (q <= 0) return a; if (q >= 1) return b;
  const blink = q < 0.25 ? 0 : q < 0.42 ? (q - 0.25) / 0.17 : q < 0.6 ? 1 - (q - 0.42) / 0.18 : 0;
  const eyes = q < 0.42 ? a : b, mouth = q < 0.68 ? a : b;
  return {
    ...eyes, blink: Math.max(blink, eyes.blink ?? 0),
    mouth: mouth.mouth, mouthTilt: mouth.mouthTilt, mouthX: mouth.mouthX,
    mouthScale: q < 0.68 ? 1 - 0.4 * ramp(q, 0.5, 0.68) : 0.55 + 0.45 * ramp(q, 0.68, 0.9),
    mouthOpen: q < 0.68 ? mouth.mouthOpen : mix(0.35, mouth.mouthOpen ?? 1, ramp(q, 0.68, 0.95)),
  };
}

/** Walk of n steps in a straight line with planted feet (generalises `walk`): the right foot takes the even steps. The last step closes next to the other foot and opens the toes. */
export interface StepPlan { f0: number; origin: XZ; heading: number; L: number; width: number; steps: number; height: number; drop: number; splay?: number; close?: number }
export function stepWalk(pl: StepPlan, f: number) {
  const T = STEP_F, n = pl.steps, tau = clamp(f - pl.f0, 0, n * T), k = Math.min(n - 1, Math.floor(tau / T)), q = clamp(tau / T - k);
  const u: XZ = [Math.sin(pl.heading), Math.cos(pl.heading)], r: XZ = [-Math.cos(pl.heading), Math.sin(pl.heading)];
  const splay = pl.splay ?? 0.4, end = (n - 1) * pl.L + (pl.close ?? 0.14);
  const st = (side: number, j: number): { p: XZ; hd: number } => {
    const mine = side > 0 ? Math.ceil(j / 2) : Math.floor(j / 2), total = side > 0 ? Math.ceil(n / 2) : Math.floor(n / 2);
    const lastIsMine = side > 0 ? (n - 1) % 2 === 0 : (n - 1) % 2 === 1, done = mine >= total;
    let s = mine === 0 ? (side > 0 ? -0.08 : 0.06) : side > 0 ? (2 * mine - 1) * pl.L : 2 * mine * pl.L;
    if (done && lastIsMine) s = end;
    const lat = side * pl.width * (done ? 1.5 : 1);
    return { p: [pl.origin[0] + u[0] * s + r[0] * lat, pl.origin[1] + u[1] * s + r[1] * lat], hd: pl.heading - (done ? side * splay : 0) };
  };
  const foot = (side: number): Foot => {
    const a = st(side, k), b = st(side, k + 1), moves = side > 0 ? k % 2 === 0 : k % 2 === 1;
    return moves ? swingFoot(q, a.p, b.p, a.hd, b.hd, k === n - 1 ? 0.26 : k % 2 ? 0.42 : 0.34) : planted(a.p, a.hd);
  };
  const knot = (j: number): XZ => { const a = st(1, j).p, b = st(-1, j).p; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; };
  const n0 = knot(k), n1 = knot(k + 1);
  const env = ramp(tau, 0, T / 2) * (1 - ramp(tau, (n - 0.5) * T, n * T)), phi = (Math.PI * tau) / T;
  return { hips: [mix(n0[0], n1[0], q), pl.height - pl.drop * Math.pow(Math.cos(phi), 2) * env, mix(n0[1], n1[1], q)] as V3, footR: foot(1), footL: foot(-1), env, phi, forwardR: -Math.cos(phi) * env };
}

// ---------- mouth while talking (sheet §6): 9 shapes, one per syllable, changing in 1 frame ----------
export interface Word { t: string; f0: number; f1: number }
export const MOUTHS: Record<string, MouthShape> = {
  closed: { w: 0.12, h: 0 }, M: { w: 0.085, h: 0 },
  A: { w: 0.2, h: 0.17, teeth: 1, tongue: 1 }, E: { w: 0.24, h: 0.09, teeth: 1 }, I: { w: 0.2, h: 0.055, teeth: 1 },
  O: { w: 0.12, h: 0.14, round: 1 }, U: { w: 0.075, h: 0.08, round: 1 }, L: { w: 0.16, h: 0.12, tongue: 1 }, F: { w: 0.15, h: 0.04, teeth: 1 },
};
function syllables(t: string): { vowel: string; close?: string }[] {
  const out: { vowel: string; close?: string }[] = [], re = /([^aeiouy]*)([aeiouy]+)/g, w = t.toLowerCase();
  let m: RegExpExecArray | null;
  while ((m = re.exec(w))) {
    const c = m[1], v = m[2][0];
    out.push({ vowel: v === "a" ? "A" : v === "e" ? "E" : v === "i" || v === "y" ? "I" : v === "o" ? "O" : "U", close: /[mbp]/.test(c) ? "M" : /[fv]/.test(c) ? "F" : /[lntd]/.test(c) ? "L" : undefined });
  }
  return out.length ? out : [{ vowel: "E" }];
}
/** Pure function: mouth shape at frame f. Inside each word there is one shape per syllable that snaps in (1 f) on its first frame; the closing consonant (m/b/p, f/v, l/n/t/d) takes that first frame if the syllable lasts ≥ 2 f. Between words, closed. */
export function talk(f: number, words: Word[]): { shape: string; mouth: MouthShape; talking: boolean } {
  for (const p of words) {
    if (f < p.f0 || f >= p.f1) continue;
    const syl = syllables(p.t), n = syl.length, dur = (p.f1 - p.f0) / n, i = Math.min(n - 1, Math.floor((f - p.f0) / dur)), s = syl[i];
    const shape = s.close && dur >= 2 && f - (p.f0 + i * dur) < 1 ? s.close : s.vowel;
    return { shape, mouth: MOUTHS[shape], talking: true };
  }
  return { shape: "closed", mouth: MOUTHS.closed, talking: false };
}
