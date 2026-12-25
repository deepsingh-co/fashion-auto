// R36 · THE CAST (data only). Invented designs: the hero (black hoodie, black hair) and his mummy (magenta saree with a gold border, bun).
import type { Style3 } from "../../kit/character/build";
import type { Face } from "../../kit/character/skeleton";

const SKIN = "#FFF1E2";
const BASE = { stripeA: "#2c2f38", stripeB: "#2c2f38", bandana: "#2c2f38", dots: "#2c2f38", skin: SKIN, skinShade: [0.84, 0.79, 0.93] as [number, number, number] };

export const HERO: Style3 = { ...BASE, width: 1.02, hat: null,
  clothes: [{ t: "plain", color: "#262932" }, { t: "panel", s0: 0.1, s1: 0.42, a: 0.32, color: "#30343f" }, { t: "band", s0: 0.0, s1: 0.07, color: "#1b1d24" },
    { t: "buttons", ang: 0.12, s0: 0.86, s1: 1.0, n: 2, r: 0.025, color: "#e9e4da" }, { t: "buttons", ang: -0.12, s0: 0.86, s1: 1.0, n: 2, r: 0.025, color: "#e9e4da" }],
  hair: { color: "#191314", theta: 0.85, spikes: 5, amp: 0.05, vol: 0.035 } };   // vol lifts the cap off the head (no white patches from above)

export const MUMMY: Style3 = { ...BASE, width: 1.12, hat: null,
  clothes: [{ t: "plain", color: "#c2185b" }, { t: "band", s0: 0.02, s1: 0.1, color: "#f2b92e" }, { t: "tail", ang: 0.55, s0: 0.25, s1: 1.15, width: 0.2, color: "#a3124a" },
    { t: "band", s0: 0.62, s1: 0.67, color: "#f2b92e" }],
  hair: { color: "#241a1c", theta: 0.95, vol: 0.035 } };

export const F_HERO: Record<string, Face> = {
  type: { eyes: "O", mouth: "smile", eyesY: 0.03, mouthScale: 0.8 },
  focus: { eyes: "moon", lid: 0.35, mouth: "line", brows: { ang: -0.1, height: 0 }, eyesY: 0.04 },
  shock: { eyes: "O", mouth: "o", mouthOpen: 0.8, brows: { ang: 0.15, height: 0.07 }, eyesY: 0.0 },
  worried: { eyes: "O", mouth: "wavy", brows: { ang: 0.2, height: 0.05 }, eyesY: 0.02 },
  tired: { eyes: "line", mouth: "line", mouthTilt: -0.15, brows: { ang: 0.18, height: -0.02 }, eyesY: 0.06 },
  reading: { eyes: "O", mouth: "o", mouthOpen: 0.4, brows: { ang: 0.1, height: 0.03 }, eyesY: 0.05 },
  proud: { eyes: "arc", mouth: "laugh", mouthOpen: 0.7, brows: { ang: 0.12, height: 0.04 }, eyesY: 0.02 },
  sad: { eyes: "O", mouth: "wavy", mouthTilt: -0.14, brows: { ang: 0.3, height: 0.07 }, eyesY: 0.04 },
  lift1: { eyes: "moon", lid: 0.5, mouth: "line", brows: { ang: -0.12, height: 0 }, eyesY: 0.04 },
  lift2: { eyes: "moon", lid: 0.75, mouth: "teeth", mouthScale: 1.15, brows: { ang: -0.22, height: -0.02 }, eyesY: 0.05 },
  lift3: { eyes: "chevron", mouth: "wavy", mouthOpen: 0.9, mouthScale: 1.35, mouthTilt: 0.1, brows: { ang: 0.3, height: 0.08 }, eyesY: 0.03 },
  dizzy: { eyes: "moon", lid: 0.7, mouth: "wavy", mouthTilt: -0.1, brows: { ang: 0.25, height: 0.05 }, eyesY: 0.03 },
  relief: { eyes: "line", mouth: "o", mouthOpen: 0.7, brows: { ang: 0.2, height: 0.04 }, eyesY: 0.04 },
  shrug: { eyes: "O", mouth: "wavy", mouthTilt: -0.06, brows: { ang: 0.32, height: 0.09 }, eyesY: 0.02 },
  grin: { eyes: "moon", lid: 0.45, mouth: "teeth", brows: { ang: -0.06, height: 0.02 }, eyesY: 0.03 },
};
export const F_MUMMY: Record<string, Face> = {
  doubt: { eyes: "moon", lid: 0.5, mouth: "smirk", mouthTilt: 0.12, brows: { ang: -0.16, height: 0.03 }, eyesY: 0.03 },
  happy: { eyes: "arc", mouth: "smile", brows: { ang: 0.08, height: 0.03 }, eyesY: 0.03 },
};
