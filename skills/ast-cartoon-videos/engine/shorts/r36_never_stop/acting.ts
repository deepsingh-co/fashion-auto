// R36 · THE ACTING: each character's pose as a pure function of the frame. Group space in D (1 D = 0.5 m), x right wall, y up, z camera side.
import { local, type Pose3, type V3, type Face } from "../../kit/character/skeleton";
import { talk, blinkAt, faceChange, ramp, mix, mix3, stepWalk, type StepPlan } from "../../kit/character/motion";
import { HERO, MUMMY, F_HERO, F_MUMMY } from "./cast";
import { WORDS } from "./words";
import { CHAIR, LAPTOP, DESK, MIC, SIDE_TABLE, MUMMY_DOOR, MUMMY_DESK, WALK, BED_SEAT, GYM, DANCE, kgAt, squatAt, m2D, heroModeAt, mummyAt, laptopTurnAt, camAt, camPropAt } from "./layout";

const dl = (turn: number, r: number, u: number, f: number): V3 => local([0, 0, 0], turn, r, u, f);
const towards = (p: [number, number], q: [number, number]) => Math.atan2(q[0] - p[0], q[1] - p[1]);
const BLINKS = Array.from({ length: 90 }, (_, i) => 20 + i * 29 + ((i * 37) % 11));

function standing(at: [number, number], turn: number, o: { handR: V3; handL: V3; handRAt?: V3; handLAt?: V3; lift?: number; head?: Pose3["head"]; lean?: [number, number]; face: Face }): Pose3 {
  const g = turn, c = local([at[0], 1.21 + (o.lift ?? 0), at[1]], g, 0.08, 0, 0), floor: V3 = [at[0], 0.034, at[1]];
  const sup = { p: local(floor, g, 0.3, 0, 0), heading: g - 0.5 }, free = { p: local(floor, g, -0.38, 0.0, 0.2), heading: g + 0.5, toe: 0.35 };
  return { hips: c, turn: g, lean: o.lean, head: o.head, footR: sup, footL: free, kneePoleR: dl(g, 0.9, 0, 0.45), kneePoleL: dl(g, -0.25, 0, 1),
    handR: o.handRAt ?? local(c, g, ...o.handR), handL: o.handLAt ?? local(c, g, ...o.handL), elbowPoleR: dl(g, 1, -0.2, -0.3), elbowPoleL: dl(g, -1, -0.2, -0.3), face: o.face };
}

// ---------- the hero ----------
const SEAT: [number, number] = [m2D(CHAIR.x), m2D(CHAIR.z)], SEAT_Y = m2D(CHAIR.seat) + 0.02, DESK_TURN = Math.PI / 2;
const KEYS: V3 = [m2D(LAPTOP.x - 0.07), m2D(DESK.top + 0.04), m2D(LAPTOP.z)];
const BED_S: [number, number] = [m2D(BED_SEAT[0]), m2D(BED_SEAT[1])], BED_Y = m2D(0.46) + 0.02;
function seated(turn: number, o: { handR: V3; handL: V3; lean?: [number, number]; head?: Pose3["head"]; face: Face; dy?: number; at?: [number, number]; y?: number }): Pose3 {
  const at = o.at ?? SEAT, g = turn, hips: V3 = [at[0], (o.y ?? SEAT_Y) + (o.dy ?? 0), at[1]], floor: V3 = [at[0], 0.034, at[1]];
  return { hips, turn: g, lean: o.lean, head: o.head,
    footR: { p: local(floor, g, 0.22, 0, 0.78), heading: g }, footL: { p: local(floor, g, -0.22, 0, 0.72), heading: g },
    kneePoleR: dl(g, 0.15, 0.6, 1), kneePoleL: dl(g, -0.15, 0.6, 1), handR: o.handR, handL: o.handL, elbowPoleR: dl(g, 1, -0.6, -0.2), elbowPoleL: dl(g, -1, -0.6, -0.2), face: o.face };
}
const withBlink = (f: Face, F: number): Face => ({ ...f, blink: Math.max(f.blink ?? 0, blinkAt(F, BLINKS)) });

export function heroPose(F: number): Pose3 {
  const mode = heroModeAt(F);
  const typing = (k: number): V3 => [KEYS[0] + 0.03 * Math.sin(F * 1.7 + k), KEYS[1] + 0.05 * Math.max(0, Math.sin(F * 1.3 + k * 2)), KEYS[2] + k * 0.32];
  if (mode === "sleep" || mode === "wake") {   // lying in bed, head on the pillow; the hand taps the alarm clock (f200-206), then he sits up (f214-240)
    const hips: V3 = [m2D(-1.6), m2D(0.48), m2D(-1.2)], up = ramp(F, 214, 240), lean: [number, number] = [0, mix(-1.3, -0.12, up)], cam = camAt(F).pos, turn = towards([hips[0], hips[2]], [m2D(cam[0]), m2D(cam[2])]);
    const clockTop: V3 = [m2D(SIDE_TABLE.x), m2D(SIDE_TABLE.h + 0.2), m2D(SIDE_TABLE.z)], chest: V3 = [hips[0] + 0.25, hips[1] + 0.35 + 0.6 * up, hips[2] - 0.5 + 0.4 * up];
    const reach = ramp(F, 196, 202) * (1 - ramp(F, 207, 214)), handR = mix3(chest, clockTop, reach), handL: V3 = [hips[0] - 0.3, hips[1] + 0.3 + 0.5 * up, hips[2] - 0.3 + 0.3 * up];
    const feet: V3 = [hips[0] + 0.1, hips[1] + 0.06, hips[2] + 1.25 - 0.2 * up];
    const face = F < 206 ? { ...F_HERO.tired, mouthTilt: 0 } : withBlink(faceChange(F_HERO.tired, F_HERO.shock, ramp(F, 214, 224)), F);
    return { hips, turn, lean, head: { tilt: 0.05 }, footR: { p: [feet[0] + 0.18, feet[1], feet[2]], heading: Math.PI }, footL: { p: [feet[0] - 0.18, feet[1], feet[2] - 0.05], heading: Math.PI },
      kneePoleR: [0, 1, 0.3], kneePoleL: [0, 1, 0.3], handR, handL, elbowPoleR: dl(turn, 1, -0.3, -0.3), elbowPoleL: dl(turn, -1, -0.3, -0.3), face };
  }
  if (mode === "sitdown") { const d = 1 - ramp(F, 240, 258); return seated(DESK_TURN - 0.3, { handR: [SEAT[0] + 0.5, SEAT_Y + 0.9 + 0.4 * d, SEAT[1] - 0.45], handL: [SEAT[0] + 0.5, SEAT_Y + 0.9 + 0.4 * d, SEAT[1] + 0.45], lean: [0.12 * (1 - d), 0], dy: 0.62 * d, head: { tilt: 0.04 }, face: withBlink(F_HERO.focus, F) }); }
  if (mode === "placeCam") { const k = camPropAt(F).k, cam: V3 = [m2D(MIC.x - 0.45 * (1 - k)), m2D(DESK.top + 0.32 * (1 - k) + 0.25), m2D(MIC.z - 0.2 * (1 - k))], rel = ramp(F, 294, 300);
    return seated(DESK_TURN - 0.35, { handR: mix3([cam[0] - 0.12, cam[1], cam[2] + 0.06], typing(-0.16), rel), handL: typing(0.16), lean: [0.3, 0], head: { tilt: 0.05 }, face: withBlink(F_HERO.focus, F) }); }
  if (mode === "confused") { const s = ramp(F, 606, 616), bob = 0.06 * Math.sin(Math.max(0, F - 616) * 0.5) * (F > 616 ? 1 : 0);   // he stops typing: palms up, head tilted
    return seated(DESK_TURN - 0.75, { handR: mix3(typing(-0.16), [SEAT[0] + 0.55, SEAT_Y + 1.3 + bob, SEAT[1] - 0.62], s), handL: mix3(typing(0.16), [SEAT[0] + 0.55, SEAT_Y + 1.3 + bob, SEAT[1] + 0.62], s), lean: [0.05, 0], head: { tilt: 0.14 * s }, face: withBlink(F_HERO.sad, F) }); }
  if (mode === "shrug") { const s = ramp(F, 864, 876), bob = F > 876 ? 0.05 * Math.sin((F - 876) * 0.35) : 0;   // "kyun nahi badh rahe the?": the open-palms shrug, arms wide, palms up
    return seated(DESK_TURN - 1.0, { handR: mix3(typing(-0.16), [SEAT[0] + 0.35, SEAT_Y + 1.15 + bob, SEAT[1] - 0.95], s), handL: mix3(typing(0.16), [SEAT[0] + 0.35, SEAT_Y + 1.15 + bob, SEAT[1] + 0.95], s), lean: [0.02, 0], head: { tilt: 0.1 * s, dy: 0.04 * s }, face: withBlink(F_HERO.shrug, F) }); }
  if (mode === "lookUs") return seated(DESK_TURN - 1.1, { handR: [SEAT[0] + 0.55, SEAT_Y + 0.55, SEAT[1] - 0.25], handL: [SEAT[0] + 0.5, SEAT_Y + 0.5, SEAT[1] + 0.3], lean: [0.05, 0.05], head: { tilt: 0.06, dy: 0.01 * Math.sin(F * 0.2) }, face: withBlink(F_HERO.worried, F) });
  if (mode === "riseGym") { const r = ramp(F, 1438, 1448), from: [number, number] = [m2D(1.15), m2D(-0.85)], at: [number, number] = [mix(SEAT[0], from[0], r), mix(SEAT[1], from[1], r)];
    return seated(mix(DESK_TURN - 0.35, GYM_HEAD, r), { at, dy: 0.27 * r, handR: [at[0] + 0.45, SEAT_Y + 0.7 + 0.3 * r, at[1] - 0.35], handL: [at[0] + 0.4, SEAT_Y + 0.7 + 0.3 * r, at[1] + 0.35], lean: [0.1 * (1 - r), 0], face: withBlink(F_HERO.grin, F) }); }
  if (mode === "walkGym" || mode === "walkBack") { const back = mode === "walkBack", a: [number, number] = back ? GYM.spot : [1.15, -0.85], b: [number, number] = back ? [1.15, -0.85] : GYM.spot, heading = towards([a[0], a[1]], [b[0], b[1]]);
    const plan: StepPlan = { f0: back ? GYM.back0 : GYM.walk0, origin: [m2D(a[0]), m2D(a[1])], heading, L: (m2D(Math.hypot(b[0] - a[0], b[1] - a[1])) - 0.14) / (GYM.steps - 1), width: back ? 0.24 : 0.17, steps: GYM.steps, height: 1.21, drop: back ? 0.2 : 0.12 };
    const w = stepWalk(plan, F), sw = 0.25 * w.forwardR, wob = back ? Math.sin(F * 0.55) * w.env : 0;   // jelly legs: hips sway, knees knock in and out
    const hips: V3 = back ? local(w.hips, heading, 0.09 * wob, -0.04 * Math.abs(wob), 0) : w.hips;
    return { hips, turn: heading, lean: back ? [0.12 * wob, 0.05] : [0, 0], footR: w.footR, footL: w.footL, handR: local(hips, heading, 0.55 + (back ? 0.15 : 0), 0.3 + (back ? 0.25 * Math.abs(wob) : 0), 0.1 - sw), handL: local(hips, heading, -0.55 - (back ? 0.15 : 0), 0.3 + (back ? 0.25 * Math.abs(wob) : 0), 0.1 + sw),
      elbowPoleR: dl(heading, 1, -0.3, -0.4), elbowPoleL: dl(heading, -1, -0.3, -0.4), kneePoleR: dl(heading, back ? -0.8 * wob : 0.2, 0, 1), kneePoleL: dl(heading, back ? -0.8 * wob : -0.2, 0, 1), head: { tilt: back ? 0.1 * wob : 0.05, swing: back ? wob : 0 }, face: withBlink(back ? F_HERO.dizzy : F_HERO.grin, F) }; }
  if (mode === "squat") { const p = squatPose(F); return p; }
  if (mode === "dance") {   // 100K: he jumps up from the chair and dances (bounce, arms pumping in turn, hips swing, side steps)
    const spot = [m2D(DANCE.spot[0]), m2D(DANCE.spot[1])] as [number, number], cam = camAt(F).pos, facing = towards(spot, [m2D(cam[0]), m2D(cam[2])]);
    if (F < DANCE.f0 + 12) { const r = ramp(F, DANCE.f0, DANCE.f0 + 12), at: [number, number] = [mix(SEAT[0], spot[0], r), mix(SEAT[1], spot[1], r)];
      return seated(mix(DESK_TURN - 0.6, facing, r), { at, dy: 0.27 * r, handR: [at[0] + 0.3, SEAT_Y + 1.0 + 1.0 * r, at[1] - 0.45], handL: [at[0] + 0.3, SEAT_Y + 1.0 + 1.0 * r, at[1] + 0.45], face: F_HERO.proud }); }
    const t = (F - DANCE.f0 - 12) * 0.42, beat = Math.abs(Math.sin(t)), side = Math.sin(t / 2), g = facing + 0.35 * side;
    const p = standing([spot[0] + 0.12 * side, spot[1]], g, { lift: 0.14 * beat, handR: [0.5 + 0.1 * side, 1.3 + 0.6 * Math.max(0, Math.sin(t)), 0.3], handL: [-0.5 + 0.1 * side, 1.3 + 0.6 * Math.max(0, -Math.sin(t)), 0.3],
      lean: [0.08 * side, 0], head: { tilt: 0.1 * Math.sin(t), swing: side }, face: withBlink(Math.sin(t / 2) > 0 ? F_HERO.proud : F_HERO.grin, F) });
    const up = (s: number) => 0.18 * Math.max(0, s * Math.sin(t));   // the feet take turns stepping
    p.footR = { ...p.footR, p: [p.footR.p[0], p.footR.p[1] + up(1), p.footR.p[2]] }; p.footL = { ...p.footL, p: [p.footL.p[0], p.footL.p[1] + up(-1), p.footL.p[2]] };
    return p;
  }
  if (mode === "sitBack") { const r = ramp(F, 1655, 1664), from: [number, number] = [m2D(1.15), m2D(-0.85)], at: [number, number] = [mix(from[0], SEAT[0], r), mix(from[1], SEAT[1], r)];
    return seated(mix(GYM_HEAD + Math.PI, DESK_TURN - 0.35, r), { at, dy: 0.27 * (1 - r), handR: [at[0] + 0.5, SEAT_Y + 0.8, at[1] - 0.35], handL: [at[0] + 0.5, SEAT_Y + 0.8, at[1] + 0.35], lean: [0.1 * r, 0], face: F_HERO.dizzy }); }
  if (mode === "standUp") { const r = ramp(F, 984, 996), from: [number, number] = [m2D(WALK.from[0]), m2D(WALK.from[1])], at: [number, number] = [mix(SEAT[0], from[0], r), mix(SEAT[1], from[1], r)];
    return seated(mix(DESK_TURN - 0.4, -Math.PI / 2, ramp(F, 988, 996)), { at, dy: (m2D(1.21) * 0.5 - SEAT_Y + 0.27) * 0 + 0.27 * r, handR: [at[0] + 0.45, SEAT_Y + 0.55 + 0.4 * r, at[1] - 0.35], handL: [at[0] + 0.4, SEAT_Y + 0.55 + 0.4 * r, at[1] + 0.35], lean: [0.12 * (1 - r), 0], head: { tilt: 0.2 * (1 - r) }, face: F_HERO.tired }); }
  if (mode === "walkBed") { const plan: StepPlan = { f0: WALK.f0, origin: [m2D(WALK.from[0]), m2D(WALK.from[1])], heading: -Math.PI / 2, L: (m2D(WALK.from[0] - WALK.to[0]) - 0.14) / (WALK.steps - 1), width: 0.17, steps: WALK.steps, height: 1.21, drop: 0.12 };
    const w = stepWalk(plan, F), turn = -Math.PI / 2, sw = 0.25 * w.forwardR;
    return { hips: w.hips, turn, lean: [0, 0], footR: w.footR, footL: w.footL, handR: local(w.hips, turn, 0.5, 0.3, 0.1 - sw), handL: local(w.hips, turn, -0.5, 0.3, 0.1 + sw), elbowPoleR: dl(turn, 1, -0.3, -0.4), elbowPoleL: dl(turn, -1, -0.3, -0.4), kneePoleR: dl(turn, 0.2, 0, 1), kneePoleL: dl(turn, -0.2, 0, 1), head: { tilt: 0.12 }, face: withBlink(F_HERO.tired, F) }; }
  if (mode === "sitBed") { const r = ramp(F, 1058, 1066), end: [number, number] = [m2D(WALK.to[0]), m2D(WALK.to[1])], at: [number, number] = [mix(end[0], BED_S[0], r), mix(end[1], BED_S[1], r)];
    return seated(-Math.PI / 2 - Math.PI * r, { at, y: BED_Y, dy: 0.27 * (1 - r), handR: [at[0] + 0.4, BED_Y + 0.6, at[1] - 0.35], handL: [at[0] + 0.4, BED_Y + 0.6, at[1] + 0.35], face: F_HERO.tired }); }
  if (mode === "bedLook") return seated(Math.PI - 0.55, { at: BED_S, y: BED_Y, handR: [BED_S[0] + 0.45, BED_Y + 0.55, BED_S[1] - 0.3], handL: [BED_S[0] + 0.3, BED_Y + 0.55, BED_S[1] + 0.3], head: { tilt: -0.12 }, face: withBlink(F_HERO.worried, F) });
  if (false) return seated(DESK_TURN - 0.4, { handR: [SEAT[0] + 0.6, SEAT_Y + 0.45, SEAT[1] - 0.25], handL: [SEAT[0] + 0.55, SEAT_Y + 0.45, SEAT[1] + 0.3], lean: [0.12, 0], dy: -0.04, head: { tilt: 0.22 }, face: F_HERO.tired });
  if (mode === "phone") { const ph = phoneAtHero(F); return seated(DESK_TURN, { at: BED_S, y: BED_Y, handR: [ph[0] + 0.02, ph[1] - 0.14, ph[2] - 0.16], handL: [ph[0] + 0.02, ph[1] - 0.14, ph[2] + 0.16], lean: [0.12, 0], head: { tilt: 0.16 }, face: withBlink(F_HERO.reading, F) }); }
  if (mode === "proud") return seated(DESK_TURN - 0.7, { handR: [SEAT[0] + 0.55, SEAT_Y + 1.85, SEAT[1] - 0.45], handL: typing(0.4), lean: [0.05, 0], head: { tilt: -0.08 }, face: withBlink(F < 1802 ? F_HERO.grin : F_HERO.proud, F) });
  if (mode === "turnLaptop") { const t = laptopTurnAt(F), sides: V3[] = [[-0.03, 0.06, -0.2], [-0.03, 0.06, 0.2]].map(([x, y, z]) => { const a = 1.32 * t, c = Math.cos(a), s = Math.sin(a); return [m2D(LAPTOP.x + x * c + z * s), m2D(DESK.top + y), m2D(LAPTOP.z - x * s + z * c)] as V3; });
    const off = ramp(F, 2282, 2296), lapR: V3 = [SEAT[0] + 0.55, SEAT_Y + 0.55, SEAT[1] - 0.25], lapL: V3 = [SEAT[0] + 0.5, SEAT_Y + 1.9, SEAT[1] + 0.35];   // after the turn: one hand down, one fist up
    return seated(DESK_TURN - 0.6 * t, { handR: mix3(sides[0], lapR, off), handL: mix3(sides[1], lapL, off), lean: [0.25, 0.02], head: { tilt: -0.04 }, face: withBlink(faceChange(F_HERO.focus, F_HERO.proud, ramp(F, 2275, 2290)), F) }); }
  // default: typing at the desk
  let eager = F < 146 || F >= 2532 ? F_HERO.worried : F_HERO.focus;
  if (F >= 420 && F < 448) { const s = talk(F, [{ t: "hello dosto", f0: 420, f1: 446 }]); if (s.talking) eager = { ...F_HERO.type, mouth: "talk", talk: s.mouth }; }
  // on a close shot of the screen his hands rest on the desk edge, out of frame (never across the lens)
  if (camAt(F).screen) return seated(DESK_TURN - 0.35, { handR: [m2D(1.56), m2D(0.8), m2D(-1.42)], handL: [m2D(1.56), m2D(0.8), m2D(-0.68)], lean: [0.2, 0], head: { tilt: 0.1 }, face: withBlink(eager, F) });
  const side = ramp(F, 312, 330) * (1 - ramp(F, 345, 360));   // the camera circles to his left: he turns that way so his face stays readable
  return seated(DESK_TURN - 0.35 + 0.8 * side, { handR: typing(-0.16), handL: typing(0.16), lean: [0.28, 0], head: { tilt: 0.1, dy: 0.01 * Math.sin(F * 0.6) }, face: withBlink(eager, F) });
}
/** where the phone is (D): in front of his chest */
const GYM_HEAD = towards([1.15, -0.85], GYM.spot);
/** the barbell on his shoulders (D): centre, his turn, the weight */
export function barAt(F: number): { c: V3; turn: number; kg: number; drop: number } {
  const s = [m2D(GYM.spot[0]), m2D(GYM.spot[1])] as [number, number], cam = camAt(F).pos, turn = towards(s, [m2D(cam[0]), m2D(cam[2])]) + 0.25;
  const d = squatAt(F), kg = kgAt(F), shake = kg === 30 && d > 0.4 ? 0.03 * Math.sin(F * 2.3) : 0, drop = ramp(F, GYM.back0 - 4, GYM.back0 + 3);
  const hipsY = 1.21 - 0.55 * d, c = local([s[0], hipsY, s[1]], turn, shake, 1.22, -0.12);
  return { c: [c[0], mix(c[1], 0.32, drop), c[2]], turn, kg, drop };
}
function squatPose(F: number): Pose3 {
  const s = [m2D(GYM.spot[0]), m2D(GYM.spot[1])] as [number, number], b = barAt(F), g = b.turn, d = squatAt(F), kg = b.kg, shake = kg === 30 && d > 0.3 ? Math.sin(F * 2.3) : 0;
  const hips: V3 = local([s[0], 1.21 - 0.55 * d, s[1]], g, 0.02 * shake, 0, -0.1 * d), floor: V3 = [s[0], 0.034, s[1]];
  const face = b.drop > 0.5 ? F_HERO.relief : kg === 10 ? F_HERO.lift1 : kg === 20 ? (d > 0.3 ? F_HERO.lift2 : F_HERO.lift1) : d > 0.15 ? F_HERO.lift3 : F_HERO.lift2;
  const hand = (side: number): V3 => b.drop > 0.5 ? local(hips, g, side * 0.5, 0.3, 0.15) : local(b.c, g, side * 0.42, 0, 0);
  return { hips, turn: g, lean: [0, 0], bend: [0, 0], head: { tilt: kg === 30 ? 0.1 * shake : -0.05, dx: kg === 30 ? 0.03 * shake : 0 },
    footR: { p: local(floor, g, 0.36, 0, 0.05), heading: g - 0.4 }, footL: { p: local(floor, g, -0.36, 0, 0.05), heading: g + 0.4 },
    kneePoleR: dl(g, 0.6, 0, 1), kneePoleL: dl(g, -0.6, 0, 1), handR: hand(1), handL: hand(-1), elbowPoleR: dl(g, 1, -0.6, -0.2), elbowPoleL: dl(g, -1, -0.6, -0.2), face: withBlink(face, F) };
}
/** where the phone is (D): in front of his chest, sitting on the bed */
export const phoneAtHero = (_F = 0): V3 => [BED_S[0] + 0.62, BED_Y + 1.12, BED_S[1] - 0.04];

// ---------- mummy ----------
const MUMMY_WORDS = WORDS.filter((w) => w.line === 5);
export function mummyPose(F: number): Pose3 | null {
  const where = mummyAt(F); if (!where) return null;
  if (where === "door") { const at: [number, number] = [m2D(MUMMY_DOOR[0]), m2D(MUMMY_DOOR[1])], cpd = camAt(F).pos, turn = towards(at, [m2D(cpd[0]), m2D(cpd[2])]) + 0.2, lean = 0.12 * ramp(F, 560, 572);
    const s = talk(F, MUMMY_WORDS), face = withBlink(s.talking ? { ...F_MUMMY.doubt, mouth: "talk", talk: s.mouth } : F_MUMMY.doubt, F);
    return standing(at, turn, { handR: [0.5, 0.45, 0.25], handL: [-0.55, 0.45, 0.1], handLAt: [m2D(-2.32), m2D(1.35), m2D(0.82)], lean: [0, -0.5 * lean], head: { tilt: 0.04 }, face }); }
  const at: [number, number] = [m2D(MUMMY_DESK[0]), m2D(MUMMY_DESK[1])], cp = camAt(F).pos, turn = towards(at, [m2D(cp[0]), m2D(cp[2])]) + 0.55, tray = trayAt(F);
  return standing(at, turn, { handR: [0, 0, 0], handL: [0, 0, 0], handRAt: [tray[0] + 0.32, tray[1] - 0.05, tray[2]], handLAt: [tray[0] - 0.32, tray[1] - 0.05, tray[2]], head: { tilt: -0.04 }, face: withBlink(F_MUMMY.happy, F) });
}
/** the tray in her hands (D) */
export const trayAt = (F: number): V3 => mix3([m2D(MUMMY_DESK[0]) + 0.15, 1.72, m2D(MUMMY_DESK[1]) + 0.55], [m2D(MUMMY_DESK[0]) + 0.55, 1.62, m2D(MUMMY_DESK[1]) - 0.2], ramp(F, 1830, 1880));

export const CAST = [{ id: "hero", pose: heroPose, style: HERO }, { id: "mummy", pose: mummyPose, style: MUMMY }];
export { mix };
