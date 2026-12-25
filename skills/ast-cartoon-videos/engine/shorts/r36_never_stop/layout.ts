// R36 "never stop working" · LAYOUT: where things are and when, as plain numbers and pure functions of the frame (no three.js).
// Metres: x = towards the right wall (desk), y = up, z = towards the camera side (the back wall with the window is at z = -2.2).
// Characters work in D (head width): 1 D = D_SCALE m. Timings come from his real voice (06_Edit/production_sheet.md).
import type { Hour } from "../../examples/pirate_ship/lights";
import { WORDS } from "./words";

export const FPS = 30, FRAMES = 2644, WIDTH = 1080, HEIGHT = 1920;   // 84.9 s of voice + ~3 s of the 100K dance
export const DANCE = { f0: 2520, spot: [1.0, -0.4] as [number, number] };
export const D_SCALE = 0.5;
export const m2D = (m: number) => m / D_SCALE;
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (x: number) => { const t = clamp(x); return t * t * (3 - 2 * t); };
export const rampF = (f: number, a: number, b: number) => sm((f - a) / (b - a));

// ---------- the room ----------
export const ROOM = { x0: -2.4, x1: 2.4, z0: -2.2, z1: 3.0, h: 2.8 };
export const WINDOW = { x0: 0.4, x1: 1.6, y0: 0.95, y1: 2.1 };            // in the back wall
export const DOOR = { z0: 0.8, z1: 1.7, h: 2.05 };                          // in the left wall
export const DESK = { x0: 1.6, x1: 2.35, z0: -1.8, z1: -0.3, top: 0.76 };   // against the right wall
export const LAPTOP = { x: 1.9, z: -1.05, w: 0.38, d: 0.26, sh: 0.25 };      // screen faces -x (the hero)
export const MIC = { x: 2.15, z: -0.45 };
export const DUMBBELL = { x: 1.82, z: -0.68 };
export const CHAIR = { x: 1.3, z: -1.05, seat: 0.47 };
export const BED = { x0: -2.35, x1: -1.35, z0: -2.15, z1: -0.25, top: 0.46 };
export const SIDE_TABLE = { x: -1.13, z: -1.72, h: 0.5 };   // by the pillow, so his hand can reach the clock
export const TOWER = { x: 0.15, z: -1.85, cupH: 0.105 };
export const FAN = { x: 0.35, z: -1.4, y: 2.6, R: 0.62 };
export const HERO_SEAT: [number, number] = [CHAIR.x, CHAIR.z];
export const HERO_BED: [number, number] = [-0.95, -0.8];
export const MUMMY_DOOR: [number, number] = [-2.28, 1.25];
export const MUMMY_DESK: [number, number] = [0.72, -0.45];

// ---------- the spoken lines (start frames, from words_hi.json) ----------
export const LINE_F = [2, 146, 323, 489, 564, 631, 793, 901, 1067, 1187, 1329, 1506, 1657, 1802, 1948, 2077, 2239, 2421, 2547];

// ---------- light: subah = dawn, dopahar = afternoon, raat = night ----------
export type HourMix = { a: Hour; b: Hour; k: number };
const H = (a: Hour, b: Hour, k: number): HourMix => ({ a, b, k: clamp(k) });
export function hourAt(F: number): HourMix {
  if (F >= 132 && F < 160) return H("dawn", "night", (F - 132) / 28);  // the light dims while the camera travels to the clock (no jump)
  if (F >= 160 && F < 240) return H("night", "night", 0);              // 5 a.m.: still dark outside
  if (F >= 240 && F < 300) return H("night", "dawn", (F - 240) / 60);   // the sky starts to light up
  if (F < 330) return H("dawn", "dawn", 0);
  if (F < 352) return H("dawn", "afternoon", (F - 330) / 22);         // "subah se dopahar"
  if (F < 388) return H("afternoon", "night", (F - 370) / 18);        // "dopahar se raat"
  if (F < 631) return H("night", "night", 0);
  if (F < 660) return H("night", "afternoon", (F - 631) / 20);        // "300 din": a new day
  if (F < 820) return H("afternoon", "afternoon", 0);
  if (F < 900) return H("afternoon", "night", (F - 820) / 70);
  if (F < 1180) return H("night", "night", 0);
  if (F < 1200) return H("night", "afternoon", (F - 1180) / 20);
  if (F < 1690) return H("afternoon", "afternoon", 0);
  if (F < 1795) { const p = Math.floor((F - 1690) / Math.max(4, 14 - (F - 1690) / 10)) % 2; return p ? H("night", "night", 0) : H("afternoon", "afternoon", 0); } // the window flips faster and faster
  if (F < 1990) return H("afternoon", "afternoon", 0);
  if (F < 2010) return H("afternoon", "night", (F - 1990) / 20);
  if (F < 2440) return H("night", "night", 0);
  if (F < 2532) return H("night", "dawn", (F - 2440) / 60);           // "kal subah"
  return H("dawn", "dawn", 0);
}
/** 0-1: the room goes dark (laptop shut at 2 a.m.) */
export const darkAt = (F: number) => Math.max(0.6 * rampF(F, 975, 990) * (1 - rampF(F, 1175, 1195)), F >= 132 && F < 270 ? 0.42 * rampF(F, 132, 160) * (1 - rampF(F, 245, 268)) : 0);
/** 0-1: the phone screen lights his face */
export const phoneAt = (F: number) => rampF(F, 1067, 1080) * (1 - rampF(F, 1180, 1190));

// ---------- the counter on the laptop ----------
export function counterAt(F: number): number {
  if (F >= 2095 && F < 2125) return 312;                             // the recap flash
  if (F < 1688) return 312;
  if (F < 1716) return Math.round(312 + (1000 - 312) * rampF(F, 1688, 1716));
  if (F < 1744) return Math.round(1000 + 9000 * rampF(F, 1716, 1744));
  if (F < 1780) return Math.round(10000 + 40000 * rampF(F, 1744, 1780));
  if (F < 2011) return Math.round(50000 + 49999 * rampF(F, 1780, 2011));
  if (F < 2513) return 99999;
  return 100000;
}
export type Screen = "counter" | "subscribe" | "off" | "upload" | "record" | "edit";
export const screenAt = (F: number): Screen => (F >= 975 && F < 1195 ? "off" : F >= 2300 && F < 2500 ? "subscribe" : F >= 409 && F < 446 ? "record" : F >= 446 && F < 461 ? "edit" : F >= 461 && F < 489 ? "upload" : "counter");
/** 0-1 upload bar on "upload" */
export const uploadAt = (F: number) => rampF(F, 463, 486);
/** 0 = open, 1 = shut */
export const lidShutAt = (F: number) => Math.max(0.6 * (1 - rampF(F, 0, 20)), rampF(F, 972, 984) * (1 - rampF(F, 1190, 1200)), F >= 146 && F < 314 ? 1 - rampF(F, 298, 314) : 0);   // the hook opens the lid; the loop closes it again
/** 0 = screen to the hero, 1 = turned to the camera (CTA) */
export const laptopTurnAt = (F: number) => rampF(F, 2250, 2275);

// ---------- props that change ----------
/** cups in the tower: 3 at the start, it grows to the ceiling on "300 din … chhat tak" */
/** 0:26 the top cup hits the fan blade and the whole tower comes down (f764 on): cup i starts falling top-first */
export const cupFallStart = (i: number, n: number) => 764 + (n - 1 - i) * 0.9;
export const towerCups = (F: number) => (Math.min(25, 3 + Math.floor(Math.max(0, F - 670) / 4.3)));
/** the newest cup drops onto the tower (m above its place) */
export const cupDrop = (F: number) => (F >= 670 && F < 766 ? 0.35 * Math.pow(1 - ((F - 670) % 4.3) / 4.3, 2) : 0);
export const fanAngle = (F: number) => F * 0.21;
/** dumbbell plates: one more with each upload */
export const dumbbellSize = (F: number) => (1 + 0.35 * Math.floor(clamp((F - 1506) / 30, 0, 4)));
export const betterNoteAt = (F: number) => F >= 1418;
/** pop when the note is slapped on: 0 → 1.15 → 1 */
export const betterPop = (F: number) => { const t = F - 1418; return t < 0 ? 0 : t < 5 ? 1.15 * (t / 5) : t < 10 ? 1.15 - 0.15 * ((t - 5) / 5) : 1; };
/** comment bubbles rising from the phone (0-1 life of bubble i) */
export const bubbleAt = (F: number, i: number) => clamp((F - (1095 + i * 18)) / 60);
export const thumbsCrossAt = (F: number) => rampF(F, 1262, 1280);
export const alarmRing = (F: number) => F >= 146 && F < 205;              // rings until his hand taps it (f205)
export const micLive = (F: number) => F < 146 || F >= 297;
/** the door: closed, then mummy opens it (f556-570) */
export const doorOpenAt = (F: number) => (F < 556 ? 0 : rampF(F, 556, 570));
/** the recording camera on its tripod: hidden (in his hands) during the wake-up, then he places it on the desk (f283-296) */
export const camPropAt = (F: number): { visible: boolean; k: number } => (F >= 146 && F < 283 ? { visible: false, k: 0 } : { visible: true, k: F >= 283 && F < 297 ? rampF(F, 283, 296) : 1 });
/** outside: the camera is out of the window (exterior props, sun and moon) */
export const outsideAt = (F: number) => F >= 342 && F < 428;
/** the sun's arc over the house: 0 = rising on the left, 1 = set on the right */
export const sunArcAt = (F: number) => clamp((F - 345) / 47);

// ---------- who is where ----------
export type HeroMode = "shrug" | "dance" | "riseGym" | "walkGym" | "squat" | "walkBack" | "sitBack" | "type" | "sleep" | "wake" | "sitdown" | "placeCam" | "lookUs" | "standUp" | "walkBed" | "sitBed" | "phone" | "bedLook" | "proud" | "turnLaptop" | "confused";
/** 2 a.m.: laptop shut → he stands up, walks to the bed, sits on its edge, reads his comments on the phone, then looks up at his thumbnails */
export const WALK = { f0: 996, steps: 6, from: [1.15, -0.85] as [number, number], to: [-1.1, -0.85] as [number, number] };
export const BED_SEAT: [number, number] = [-1.5, -0.85];
/** "Bilkul gym jaisa": he walks to the open floor by the right wall, squats 10, 20, 30 kg, then wobbles back to the desk */
export const GYM = { spot: [0.85, 0.95] as [number, number], walk0: 1448, steps: 5, back0: 1601, reps: [[1512, 1538], [1541, 1568], [1571, 1599]] as [number, number][] };
export const kgAt = (F: number) => (F < GYM.reps[1][0] - 1 ? 10 : F < GYM.reps[2][0] - 1 ? 20 : 30);
/** squat depth 0-1 (the 30 kg rep is slow and shaky) */
export function squatAt(F: number) { for (const [a, b] of GYM.reps) if (F >= a && F < b) { const u = (F - a) / (b - a); return Math.pow(Math.sin(Math.PI * u), 2); } return 0; }
export function heroModeAt(F: number): HeroMode {
  if (F >= 146 && F < 212) return "sleep";
  if (F >= 212 && F < 240) return "wake";
  if (F >= 240 && F < 262) return "sitdown";
  if (F >= 280 && F < 300) return "placeCam";
  if (F >= 605 && F < 631) return "confused";
  if (F >= 862 && F < 975) return "shrug";
  if (F >= 975 && F < 996) return "standUp";
  if (F >= 996 && F < 1058) return "walkBed";
  if (F >= 1058 && F < 1067) return "sitBed";
  if (F >= 1067 && F < 1187) return "phone";
  if (F >= 1187 && F < 1312) return "bedLook";
  if (F >= 1400 && F < 1438) return "proud";
  if (F >= 1438 && F < GYM.walk0) return "riseGym";
  if (F >= GYM.walk0 && F < 1506) return "walkGym";
  if (F >= 1506 && F < GYM.back0) return "squat";
  if (F >= GYM.back0 && F < 1655) return "walkBack";
  if (F >= 1655 && F < 1665) return "sitBack";
  if (F >= 1802 && F < 1948) return "proud";
  if (F >= 2245 && F < DANCE.f0) return "turnLaptop";
  if (F >= DANCE.f0) return "dance";
  return "type";
}
export const mummyAt = (F: number): "door" | "desk" | null => (F >= 562 && F < 640 ? "door" : F >= 1800 && F < 1990 ? "desk" : null);

// ---------- the camera: a cut per shot, each shot drifting (never still) ----------
type V = [number, number, number];
export type Key = { f: number; pos: V; target: V; fov: number };
/** screen: a close shot of the laptop screen (his hands rest out of frame) · path: keyframed camera move (eased between keys) */
export type Shot = { f0: number; pos: V; target: V; fov: number; drift?: V; push?: number; tint?: string; screen?: boolean; path?: Key[] };
const HOOK: Omit<Shot, "f0"> = { pos: [1.75, 1.2, -0.15], target: [1.4, 1.1, -1.05], fov: 80, drift: [0.03, -0.01, 0.06] };
const OTS: Omit<Shot, "f0"> = { pos: [1.64, 1.06, -0.98], target: [1.99, 0.91, -1.05], fov: 72, drift: [0.012, -0.004, 0], screen: true };
export const SHOTS: Shot[] = [
  { f0: 0, ...HOOK },
  { f0: 28, ...OTS },                                                                                           // another scale before f40: the 312
  { f0: 72, pos: [2.08, 1.22, 0.5], target: [1.22, 1.02, -1.25], fov: 80, drift: [-0.05, -0.02, -0.08] },
  // 5 a.m.: the alarm clock rings in the dim room, the camera creeps in
  { f0: 146, pos: [-0.7, 0.78, -1.15], target: [-1.13, 0.62, -1.72], fov: 74, path: [{ f: 146, pos: [-0.75, 0.76, -1.25], target: [-1.13, 0.64, -1.72], fov: 70 }, { f: 200, pos: [-0.9, 0.7, -1.48], target: [-1.13, 0.64, -1.72], fov: 58 }] },
  // his hand taps the clock; the camera follows the arm up to his face as he wakes up
  { f0: 200, pos: [-0.9, 0.7, -1.48], target: [-1.13, 0.64, -1.72], fov: 58, path: [{ f: 200, pos: [-0.9, 0.7, -1.48], target: [-1.13, 0.64, -1.72], fov: 60 }, { f: 214, pos: [-0.86, 0.78, -1.3], target: [-1.35, 0.68, -1.62], fov: 74 }, { f: 240, pos: [-0.75, 1.05, -0.75], target: [-1.75, 0.95, -1.5], fov: 80 }] },
  // from behind: he sits down at the desk
  { f0: 240, pos: [-0.05, 1.6, -0.15], target: [1.45, 0.9, -1.15], fov: 82, drift: [0.06, -0.02, 0] },
  // the chai is still hot
  { f0: 262, pos: [1.98, 0.97, -1.2], target: [1.72, 0.82, -1.47], fov: 70, drift: [-0.01, 0, -0.01] },
  // he puts the camera on its tripod and opens the laptop
  { f0: 283, pos: [1.25, 1.08, 0.2], target: [1.85, 0.95, -0.7], fov: 84, drift: [0.02, 0, -0.03] },
  // he sets up, then the camera circles round him over the desk to his LEFT side (by the window)
  { f0: 300, pos: [1.25, 1.1, 0.2], target: [1.55, 1.0, -1.0], fov: 80, path: [
    { f: 300, pos: [1.25, 1.1, 0.2], target: [1.55, 1.0, -1.0], fov: 80 }, { f: 312, pos: [2.22, 1.42, -0.4], target: [1.3, 1.05, -1.05], fov: 80 },
    { f: 323, pos: [2.0, 1.36, -1.95], target: [1.3, 1.05, -1.0], fov: 80 }, { f: 335, pos: [1.25, 1.25, -1.98], target: [1.3, 1.1, -0.8], fov: 78 }] },
  // "subah se dopahar, dopahar se raat": the camera pulls straight back out through the window, still facing him, and keeps going:
  // the house, the lawn, the trees, the mountains, the sun rising and setting, the moon
  { f0: 335, pos: [1.25, 1.25, -1.98], target: [1.3, 1.1, -0.8], fov: 78, path: [
    { f: 335, pos: [1.25, 1.25, -1.98], target: [1.3, 1.1, -0.8], fov: 78 }, { f: 350, pos: [1.2, 1.45, -3.2], target: [1.1, 1.4, 0.0], fov: 80 },
    { f: 368, pos: [1.6, 2.0, -8.0], target: [0.6, 1.9, 1.0], fov: 80 }, { f: 392, pos: [2.4, 2.5, -11.5], target: [0.4, 2.4, 2.0], fov: 78 }, { f: 409, pos: [2.45, 2.55, -11.8], target: [0.4, 2.5, 2.0], fov: 78 }] },
  // "bas record, edit aur upload": pushed straight back in through the window and onto the laptop screen
  { f0: 409, pos: [2.45, 2.55, -11.8], target: [0.4, 2.5, 2.0], fov: 78, path: [
    { f: 409, pos: [2.45, 2.55, -11.8], target: [0.4, 2.5, 2.0], fov: 78 }, { f: 424, pos: [1.2, 1.5, -3.2], target: [1.2, 1.4, 0.0], fov: 82 },
    { f: 432, pos: [1.25, 1.4, -2.0], target: [1.6, 1.1, -1.0], fov: 80 }, { f: 440, pos: [1.56, 1.3, -1.6], target: [1.98, 0.92, -1.05], fov: 78 }, { f: 446, pos: [1.64, 1.06, -0.98], target: [1.99, 0.91, -1.05], fov: 72 }], screen: true },
  { f0: 446, ...OTS },                                                                                          // editor timeline → upload → 312
  { f0: 552, pos: [-0.65, 1.38, 0.55], target: [-2.2, 1.2, 1.25], fov: 80, drift: [-0.05, 0, 0.02] },      // the door opens: mummy
  { f0: 605, pos: [2.02, 1.27, -0.4], target: [1.3, 1.2, -1.08], fov: 78, drift: [0.02, 0, -0.02] },      // his sad, confused reaction
  // "par ye bas laga raha": he is back at work; the camera goes round behind him, then turns to the cups piling up
  { f0: 631, pos: [0.55, 1.35, -0.55], target: [1.5, 0.95, -1.1], fov: 80, path: [{ f: 631, pos: [0.55, 1.35, -0.55], target: [1.5, 0.95, -1.1], fov: 80 }, { f: 668, pos: [0.72, 1.4, -0.42], target: [1.42, 0.95, -1.1], fov: 80 }, { f: 700, pos: [0.62, 1.2, -0.55], target: [0.15, 1.4, -1.85], fov: 82 }] },
  { f0: 700, pos: [0.0, 0.25, -0.9], target: [0.15, 2.2, -1.85], fov: 100, drift: [0.02, 0.04, -0.02] },     // low angle up the tower, it hits the fan and falls
  { f0: 790, pos: [0.9, 2.5, -0.1], target: [0.2, 0.0, -1.1], fov: 88, drift: [-0.01, 0, -0.01] },            // top angle: every cup on the floor
  { f0: 830, pos: [0.5, 1.35, -0.6], target: [1.55, 0.95, -1.1], fov: 80, drift: [0.02, 0, 0.01] },            // him from behind, still at it     // low angle up the cup tower
  { f0: 862, pos: [2.13, 1.27, -0.42], target: [1.3, 1.2, -1.08], fov: 76, drift: [0.03, 0, -0.02] },     // close-up face
  // laptop shut, the room goes dark: the camera follows him from the desk to the bed
  { f0: 975, pos: [2.2, 2.0, 1.3], target: [0.8, 0.8, -1.3], fov: 88, path: [
    { f: 975, pos: [2.2, 2.0, 1.3], target: [0.8, 0.8, -1.3], fov: 88 }, { f: 1000, pos: [1.6, 1.85, 1.4], target: [0.3, 0.95, -0.9], fov: 86 },
    { f: 1040, pos: [0.4, 1.7, 1.3], target: [-0.9, 0.9, -0.9], fov: 84 }, { f: 1066, pos: [-0.35, 1.5, 0.55], target: [-1.45, 0.9, -0.9], fov: 82 }] },
  // behind him, over his right shoulder: the phone screen with his YouTube comments
  { f0: 1067, pos: [-2.25, 1.55, 0.2], target: [-1.4, 1.05, -0.85], fov: 70, path: [
    { f: 1067, pos: [-2.25, 1.55, 0.2], target: [-1.4, 1.05, -0.85], fov: 70 }, { f: 1095, pos: [-1.6, 1.62, -0.3], target: [-1.22, 1.0, -0.93], fov: 64 },
    { f: 1120, pos: [-1.12, 1.36, -0.52], target: [-1.19, 0.99, -0.93], fov: 58 }, { f: 1187, pos: [-1.1, 1.33, -0.56], target: [-1.19, 0.99, -0.93], fov: 56 }] },
  { f0: 1187, pos: [-1.05, 1.6, -0.7], target: [-1.12, 1.66, -2.2], fov: 82, drift: [0.06, 0, 0.02] },        // thumbnails on the wall
  { f0: 1329, pos: [2.1, 1.25, 0.35], target: [1.62, 1.1, -1.4], fov: 80, drift: [-0.04, 0, -0.05] },      // +1 BETTER, determined
  // he gets up and walks to the open floor; the camera swings round to the right wall with him
  { f0: 1446, pos: [2.05, 1.3, 0.2], target: [1.3, 1.0, -0.9], fov: 80, path: [{ f: 1446, pos: [2.05, 1.3, 0.2], target: [1.3, 1.0, -0.9], fov: 80 }, { f: 1500, pos: [2.25, 1.3, 2.35], target: [0.85, 0.95, 0.9], fov: 76 }] },
  // the squats by the right wall: 10, 20, 30 kg (the camera creeps in as it gets heavier)
  { f0: 1506, pos: [2.25, 1.3, 2.35], target: [0.85, 0.95, 0.9], fov: 76, path: [{ f: 1506, pos: [2.25, 1.3, 2.35], target: [0.85, 0.95, 0.9], fov: 76 }, { f: 1600, pos: [1.95, 1.15, 1.95], target: [0.85, 0.92, 0.88], fov: 70 }] },
  // wobbling back to the desk
  { f0: 1600, pos: [1.95, 1.15, 1.95], target: [0.85, 0.92, 0.88], fov: 70, path: [{ f: 1600, pos: [1.95, 1.15, 1.95], target: [0.85, 0.92, 0.88], fov: 70 }, { f: 1650, pos: [2.2, 1.35, 1.1], target: [1.2, 0.95, -0.7], fov: 78 }] },
  { f0: 1657, ...OTS },                                                                                         // counter rolls
  { f0: 1802, pos: [1.9, 1.32, 1.25], target: [0.9, 1.0, -0.8], fov: 80, drift: [-0.06, 0, -0.06] },       // two-shot with mummy
  { f0: 1948, pos: [1.62, 1.07, -1.14], target: [1.99, 0.91, -1.05], fov: 70, drift: [0.01, -0.003, 0], screen: true },              // 99,999 from his other side                                                                                // 99,999
  { f0: 2095, ...OTS, fov: 72, tint: "#ffcf7a" },                                                               // recap flash (old 312)
  { f0: 2125, pos: [2.0, 1.26, -0.2], target: [1.3, 1.15, -1.1], fov: 78, drift: [-0.03, 0, -0.04] },       // recap face
  { f0: 2239, pos: [1.72, 1.0, -0.3], target: [1.9, 0.92, -1.05], fov: 74, drift: [0.0, -0.005, -0.02] },  // CTA: laptop turned to us
  { f0: 2510, pos: [1.78, 0.98, -0.52], target: [1.9, 0.92, -1.05], fov: 66 },                              // 100K zoom hit
  // 100K: the camera pulls back and he jumps up and dances; a slow orbit to the end
  { f0: 2524, pos: [1.78, 0.98, -0.52], target: [1.9, 0.92, -1.05], fov: 66, path: [{ f: 2524, pos: [1.78, 0.98, -0.52], target: [1.9, 0.92, -1.05], fov: 66 }, { f: 2556, pos: [2.3, 1.5, 1.9], target: [0.95, 1.0, -0.4], fov: 80 }, { f: 2643, pos: [1.5, 1.45, 2.3], target: [0.95, 1.0, -0.4], fov: 80 }] },
];
export const shotAt = (F: number) => { let s = SHOTS[0]; for (const q of SHOTS) if (F >= q.f0) s = q; return s; };
// ---------- pushes on the key words: the fov dips 14-22 % in 4 f and eases back over ~16 f ----------
const KEY_WORDS: [number, string, number][] = [[1, "atak", 0.16], [2, "dekho", 0.14], [2, "camera", 0.16], [3, "raat", 0.14], [3, "upload", 0.14], [4, "312", 0.2], [5, "Beta", 0.16],
  [6, "300", 0.14], [6, "chhat", 0.2], [7, "kyun", 0.18], [8, "band", 0.2], [9, "comments", 0.16], [10, "galti", 0.18], [11, "better", 0.2], [12, "gym", 0.16],
  [13, "hila", 0.2], [13, "das", 0.14], [13, "pachaas", 0.16], [14, "garam", 0.16], [15, "99,999", 0.22], [16, "312", 0.16], [17, "aap", 0.16], [17, "subscribe", 0.18], [17, "bell", 0.14], [18, "100K", 0.24]];
export const PUSHES = KEY_WORDS.map(([ln, w, a]) => { const x = WORDS.find((q) => q.line === ln && q.t.replace(/[?,.]/g, "").toLowerCase() === w.replace(/[?,.]/g, "").toLowerCase()); return x ? { f: x.f0, a } : null; }).filter((p): p is { f: number; a: number } => !!p);
const pushAt = (F: number) => PUSHES.reduce((m, p) => { const d = F - p.f + 2; const e = d < 0 ? 0 : d < 4 ? d / 4 : Math.max(0, 1 - (d - 4) / 16); return Math.max(m, p.a * e * e * (3 - 2 * e)); }, 0);
/** impacts: laptop slam (f982), top cup hits the fan (f764) */
const SHAKES = [{ f: 982, a: 0.012 }, { f: 764, a: 0.008 }, { f: 2513, a: 0.006 }];
const shakeAt = (F: number) => SHAKES.reduce((m, s) => { const d = F - s.f; return d >= 0 && d < 9 ? m + s.a * (1 - d / 9) * Math.sin(d * 2.6) : m; }, 0);
/** white dip on the time jumps ("300 din", the day after 2 a.m.) */
/** soft light bloom on the time jumps (no hard white flash): rises and falls over ~20 frames, never above 0.3 */
export const dipAt = (F: number) => [631, 1187].reduce((m, f) => Math.max(m, 0.3 * Math.max(0, Math.cos(Math.min(1, Math.abs(F - f) / 10) * Math.PI / 2)) ** 2), 0);
/** 0-1: how much of the frame is night (for the blue grade) */
export const nightAt = (F: number) => { const h = hourAt(F); return (h.a === "night" ? 1 - h.k : 0) + (h.b === "night" ? h.k : 0); };
const lerpV = (a: V, b: V, t: number): V => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
/** keyframed move: eased between neighbouring keys, so the camera speeds up and settles at each key */
function onPath(path: Key[], F: number) {
  if (F <= path[0].f) return path[0]; const last = path[path.length - 1]; if (F >= last.f) return last;
  for (let i = 0; i < path.length - 1; i++) { const a = path[i], b = path[i + 1]; if (F >= a.f && F <= b.f) { const t = sm((F - a.f) / (b.f - a.f)); return { f: F, pos: lerpV(a.pos, b.pos, t), target: lerpV(a.target, b.target, t), fov: a.fov + (b.fov - a.fov) * t }; } }
  return last;
}
/** where a shot's own camera is at frame F (its keyed path, or its base pose plus drift) */
function shotState(s: Shot, F: number) {
  if (s.path) { const p = onPath(s.path, F); return { pos: p.pos, target: p.target, fov: p.fov }; }
  const t = (F - s.f0) / FPS, d = s.drift ?? [0, 0, 0];
  return { pos: [s.pos[0] + d[0] * t, s.pos[1] + d[1] * t, s.pos[2] + d[2] * t] as V, target: s.target, fov: s.fov };
}
/** whip curve: a quart in-out (fast middle, soft ends) — expo strobed without motion blur */
const expoInOut = (x: number) => { const t = clamp(x); return t < 0.5 ? 8 * t ** 4 : 1 - Math.pow(-2 * t + 2, 4) / 2; };
const sineInOut = (x: number) => -(Math.cos(Math.PI * clamp(x)) - 1) / 2;
/** ONE TAKE (onetake skill): no bare cut. Each old cut frame becomes the centre of a camera move from the outgoing shot to the incoming one.
 *  Near framings ease (sineInOut); far ones whip (expoInOut) along an arc that lifts over furniture and heads, then land with a small shake. */
export const MOVES = SHOTS.slice(1).map((s, i) => {
  const prev = SHOTS[i], a = shotState(prev, s.f0), b = shotState(s, s.f0), dist = Math.hypot(b.pos[0] - a.pos[0], b.pos[1] - a.pos[1], b.pos[2] - a.pos[2]);
  const len = Math.round(clamp(10 + 6 * dist, 10, 34)), whip = dist > 1.2;
  return { f0: s.f0 - Math.floor(len / 2), f1: s.f0 + Math.ceil(len / 2), from: prev, to: s, dist, whip };
});
const moveAt = (F: number) => MOVES.find((m) => F >= m.f0 && F < m.f1);
/** where the characters stand on the floor plan (m) at frame F — the camera keeps CLEAR of them */
const CLEAR = 0.55;
export function obstaclesAt(F: number): [number, number][] {
  const mode = heroModeAt(F), w = clamp((F - WALK.f0) / (WALK.steps * 10.6));
  const o: [number, number][] = [mode === "sleep" || mode === "wake" ? [-1.6, -1.5] : mode === "walkBed" ? [WALK.from[0] + (WALK.to[0] - WALK.from[0]) * w, WALK.from[1]] : mode === "sitBed" || mode === "phone" || mode === "bedLook" ? BED_SEAT : mode === "squat" ? GYM.spot : mode === "dance" ? DANCE.spot : mode === "walkGym" || mode === "walkBack" ? [(GYM.spot[0] + CHAIR.x) / 2, (GYM.spot[1] + CHAIR.z) / 2] : [CHAIR.x + 0.1, CHAIR.z]];
  const mu = mummyAt(F); if (mu === "door") o.push([MUMMY_DOOR[0], MUMMY_DOOR[1]]); if (mu === "desk") o.push([MUMMY_DESK[0], MUMMY_DESK[1]]); return o;
}
/** a hand on the camera: a slow two-sine float, quieter on the close screen shots */
const handAt = (F: number, k: number): V => [k * (0.006 * Math.sin(F * 0.071) + 0.003 * Math.sin(F * 0.193 + 1)), k * (0.005 * Math.sin(F * 0.083 + 2) + 0.002 * Math.sin(F * 0.211)), k * 0.004 * Math.sin(F * 0.061 + 4)];
export function camAt(F: number) {
  const k = shakeAt(F), m = moveAt(F);
  let st: { pos: V; target: V; fov: number }, s = shotAt(F), screen: boolean;
  if (m) {
    const u = (F - m.f0) / (m.f1 - m.f0), e = m.whip ? expoInOut(u) : sineInOut(u), a = shotState(m.from, F), b = shotState(m.to, Math.max(F, m.to.f0));
    const pos = lerpV(a.pos, b.pos, e); pos[1] += (m.whip ? Math.min(0.5, 0.12 * m.dist) : 0.03) * Math.sin(Math.PI * e);   // the arc
    // never through a character: bend the path round anyone it would pass through (closest approach on the floor plan < CLEAR)
    // short moves between neighbouring framings go straight (bending them pushed the lens into the desk)
    if (m.dist > 0.6) for (const o of obstaclesAt(F)) { const ax = a.pos[0], az = a.pos[2], dx = b.pos[0] - ax, dz = b.pos[2] - az, L2 = dx * dx + dz * dz || 1e-6;
      const s2 = clamp(((o[0] - ax) * dx + (o[1] - az) * dz) / L2), cx = ax + s2 * dx, cz = az + s2 * dz; let nx = cx - o[0], nz = cz - o[1]; const d = Math.hypot(nx, nz);
      if (d < CLEAR) { if (d < 1e-4) { nx = -dz; nz = dx; } const nl = Math.hypot(nx, nz); const push = (CLEAR - d) * Math.sin(Math.PI * e) * 1.15; pos[0] += (nx / nl) * push; pos[2] += (nz / nl) * push; } }
    st = { pos, target: lerpV(a.target, b.target, e), fov: a.fov + (b.fov - a.fov) * e }; s = e < 0.5 ? m.from : m.to; screen = e < 0.5 ? !!m.from.screen : !!m.to.screen;
  } else { st = shotState(s, F); screen = !!s.screen && (!s.path || F >= 440); }
  // landing: a small shake just after each whip arrives
  const land = MOVES.reduce((acc, q) => { const d = F - q.f1; return q.whip && d >= 0 && d < 7 ? acc + 0.006 * (1 - d / 7) * Math.sin(d * 2.8) : acc; }, 0);
  const h = handAt(F, screen ? 0.35 : 1);
  return { pos: [st.pos[0] + k + land + h[0], st.pos[1] + 0.6 * (k + land) + h[1], st.pos[2] + h[2]] as V, target: st.target, fov: st.fov * (1 - pushAt(F)), tint: s.tint, screen };
}

// ---------- the storyboard: one frame per row of the production sheet ----------
export const BOARD = [
  { row: "01", f: 15 }, { row: "01b", f: 50 },
  { row: "02a", f: 180 }, { row: "02b", f: 206 }, { row: "02c", f: 234 }, { row: "02d", f: 254 }, { row: "02e", f: 274 }, { row: "02f", f: 291 }, { row: "02g", f: 318 },
  { row: "03a", f: 333 }, { row: "03b", f: 352 }, { row: "03c", f: 372 }, { row: "03d", f: 395 }, { row: "03e", f: 428 }, { row: "03f", f: 452 }, { row: "03g", f: 476 }, { row: "04", f: 530 },
  { row: "05", f: 566 }, { row: "05b", f: 592 }, { row: "05c", f: 622 }, { row: "06", f: 770 }, { row: "07", f: 875 }, { row: "08", f: 1010 }, { row: "09", f: 1155 }, { row: "10", f: 1275 },
  { row: "11", f: 1432 }, { row: "12", f: 1530 }, { row: "13", f: 1750 }, { row: "14", f: 1905 }, { row: "15", f: 2030 }, { row: "16", f: 2110 },
  { row: "17", f: 2360 }, { row: "18", f: 2520 }, { row: "18b", f: 2545 },
];
