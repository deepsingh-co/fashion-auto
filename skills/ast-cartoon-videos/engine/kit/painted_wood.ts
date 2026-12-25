// KIT · PAINTED WOOD. The target style's wood is not a photo: each plank is a clean, almost flat colour with a soft variation between planks,
// a few long soft darker grain lines, a marked dark seam, a lighter top edge (painted light), nails as dots and the odd
// simple knot. No dirt or fine noise. Everything is drawn on a canvas by code (deterministic by `seed`).
//   const m = paintedWood({ base: "#d9a768", width: 0.22, metres: 1.8 });             // honey deck (box projection)
//   const m = paintedWood({ base: "#a8703c", width: 0.1, vertical: true, box: false }); // barrel staves (UV in repeats)
//   const h = paintedMetal("#6b7686");                                                   // plain blue-grey iron, soft sheen
// Relief: only the seam (bumpMap of the same drawing), no photo normals.
import * as THREE from "three";

export type WoodOpts = {
  /** plank base colour (sRGB) */ base: string;
  /** plank width in m */ width?: number;
  /** length of each plank (between butt joints) in m; 0 = no butt joints */ len?: number;
  /** side of one repeat in m (adjusted so a whole number of planks fits) */ metres?: number;
  /** grain lines per plank (0 = plain; 1 ≈ 3 strokes) */ grain?: number;
  /** tone variation between planks (0-0.2) */ variation?: number;
  /** seam colour (default: base, much darker) */ seam?: string;
  /** seam width in m */ seamWidth?: number;
  /** light on the top edge (0-0.4) */ edge?: number;
  /** nails at the butt joints */ nails?: boolean;
  /** knots per repeat */ knots?: number;
  /** planks along v (instead of u) */ vertical?: boolean;
  /** false: use the mesh UVs (in repeats) instead of the box projection */ box?: boolean;
  rough?: number; /** strength of the seam relief */ relief?: number; seed?: number; px?: number;
};

const rnd = (s: number) => () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
const hex = (c: THREE.Color) => `#${c.getHexString()}`;
const cache = new Map<string, { col: THREE.CanvasTexture; bump: THREE.CanvasTexture; metres: number }>();

/** draws one repeat: planks along x. Returns colour and relief (white = plank, black = seam) */
export const woodTex = (o: WoodOpts) => {
  const key = JSON.stringify({ ...o, box: 0, rough: 0, relief: 0 }); const hit = cache.get(key); if (hit) return hit;
  const W = o.px ?? 1024, M0 = o.metres ?? 2, n = Math.max(1, Math.round(M0 / (o.width ?? 0.2))), M = M0, a = W / n, ppm = W / M;
  const R = rnd(((o.seed ?? 7) * 7919) % 2147483646 || 1);
  const c = document.createElement("canvas"); c.width = c.height = W; const g = c.getContext("2d")!;
  const b = document.createElement("canvas"); b.width = b.height = W; const gb = b.getContext("2d")!;
  gb.fillStyle = "#fff"; gb.fillRect(0, 0, W, W);
  const base = new THREE.Color(o.base), sea = o.seam ? new THREE.Color(o.seam) : base.clone().multiplyScalar(0.26);
  const var_ = o.variation ?? 0.07, jA = Math.max(2, (o.seamWidth ?? 0.012) * ppm), edge = o.edge ?? 0.18, grain = o.grain ?? 1;
  const hsl = { h: 0, s: 0, l: 0 }; base.getHSL(hsl);
  // across (y) the planks; along (x) the butt joints, shifted per row; everything wraps (drawn at x, x±W)
  const plankLen = (o.len ?? 2.4) * ppm;
  const span = (x0: number, x1: number, y0: number, f: (x0: number, x1: number) => void) => { void y0; f(x0, x1); f(x0 - W, x1 - W); f(x0 + W, x1 + W); };
  for (let i = 0; i < n; i++) {
    const y0 = i * a, cuts: number[] = [];
    // butt joints: a whole number per repeat (so it wraps with no seam), with some jitter
    const m = plankLen > 0 ? Math.max(1, Math.round(W / plankLen)) : 0, off = R() * (W / Math.max(1, m));
    if (m) { for (let j = 0; j < m; j++) cuts.push(off + (j + (R() - 0.5) * 0.3) * (W / m)); cuts.push(cuts[0] + W); }
    else cuts.push(0, W);
    for (let k = 0; k < cuts.length - 1; k++) {
      const x0 = cuts[k], x1 = cuts[k + 1];
      const cl = base.clone().setHSL(hsl.h + (R() - 0.5) * 0.015, hsl.s * (0.92 + 0.12 * R()), Math.min(0.92, hsl.l * (1 + (R() - 0.5) * 2 * var_)));
      span(x0, x1, y0, (u0, u1) => {
        // almost flat plank with a very soft painted light along it
        const gr = g.createLinearGradient(u0, 0, u1, 0); gr.addColorStop(0, hex(cl.clone().multiplyScalar(0.97))); gr.addColorStop(0.5, hex(cl)); gr.addColorStop(1, hex(cl.clone().multiplyScalar(1.02)));
        g.fillStyle = gr; g.fillRect(u0, y0, u1 - u0, a);
        // lighter top edge and a thin painted shadow at the bottom
        g.fillStyle = `rgba(255,240,215,${edge})`; g.fillRect(u0, y0 + jA * 0.5, u1 - u0, Math.max(2, a * 0.07));
        g.fillStyle = `rgba(60,30,10,${edge * 0.45})`; g.fillRect(u0, y0 + a - jA * 0.5 - Math.max(2, a * 0.06), u1 - u0, Math.max(2, a * 0.06));
      });
      // grain: few long, soft, dark strokes following the plank with a slow wave
      const nv = Math.round(grain * (2 + R() * 2.5));
      for (let v = 0; v < nv; v++) {
        const yv = y0 + a * (0.18 + 0.64 * R()), amp = a * (0.04 + 0.08 * R()), phase = R() * 6.28, lam = (0.4 + 0.6 * R()) * W;
        const s0 = x0 + (x1 - x0) * R() * 0.4, s1 = x1 - (x1 - x0) * R() * 0.3, al = 0.26 + 0.2 * R();
        span(s0, s1, y0, (u0, u1) => {
          g.strokeStyle = `rgba(${Math.round(sea.r * 255 * 0.9)},${Math.round(sea.g * 255 * 0.9)},${Math.round(sea.b * 255 * 0.9)},${al})`;
          g.lineWidth = Math.max(1.5, W / 400) * (0.8 + 0.6 * R()); g.lineCap = "round"; g.beginPath();
          for (let x = u0; x <= u1; x += 8) { const y = yv + amp * Math.sin(((x - u0) / lam) * 6.28 + phase); if (x === u0) g.moveTo(x, y); else g.lineTo(x, y); }
          g.stroke();
        });
      }
      // butt joint + nails (two per end)
      if (m) span(x0, x1, y0, (u0) => {
        g.fillStyle = hex(sea); g.fillRect(u0 - jA * 0.5, y0, jA, a); gb.fillStyle = "#000"; gb.fillRect(u0 - jA * 0.5, y0, jA, a);
        g.fillStyle = `rgba(255,240,215,${edge * 0.8})`; g.fillRect(u0 + jA * 0.5, y0, Math.max(2, jA * 0.6), a);
        if (o.nails !== false) for (const f of [0.28, 0.72]) for (const dx of [-1, 1]) {
          const cx = u0 + dx * Math.max(jA * 2.2, a * 0.14), cy = y0 + a * f, r = Math.max(2, a * 0.035);
          g.fillStyle = hex(sea.clone().multiplyScalar(0.8)); g.beginPath(); g.arc(cx, cy, r, 0, 6.29); g.fill();
          g.fillStyle = "rgba(255,245,225,0.35)"; g.beginPath(); g.arc(cx - r * 0.3, cy - r * 0.3, r * 0.35, 0, 6.29); g.fill();
        }
      });
    }
    // long seam between planks (on top of each row; the one at y = W is closed by the next repeat)
    g.fillStyle = hex(sea); g.fillRect(0, y0 - jA * 0.5, W, jA); if (i === 0) g.fillRect(0, W - jA * 0.5, W, jA);
    gb.fillStyle = "#000"; gb.fillRect(0, y0 - jA * 0.5, W, jA); if (i === 0) gb.fillRect(0, W - jA * 0.5, W, jA);
  }
  // knots: simple elongated rings with a dark heart
  for (let k = 0; k < (o.knots ?? Math.round(n * 0.25)); k++) {
    const i = Math.floor(R() * n), cx = R() * W, cy = i * a + a * (0.3 + 0.4 * R()), rx = a * (0.25 + 0.2 * R()), ry = a * (0.12 + 0.06 * R());
    for (const dx of [0, -W, W]) {
      g.fillStyle = hex(sea.clone().lerp(base, 0.35)); g.beginPath(); g.ellipse(cx + dx, cy, ry * 0.45, ry * 0.35, 0, 0, 6.29); g.fill();
      for (let r = 1; r <= 2; r++) { g.strokeStyle = `rgba(${Math.round(sea.r * 230)},${Math.round(sea.g * 230)},${Math.round(sea.b * 230)},${0.3 - r * 0.07})`; g.lineWidth = Math.max(1.5, W / 600);
        g.beginPath(); g.ellipse(cx + dx, cy, rx * r * 0.7, ry * r * 0.7, 0, 0, 6.29); g.stroke(); }
    }
  }
  // the relief seam, softened (bevel)
  const bb = document.createElement("canvas"); bb.width = bb.height = W; const gbb = bb.getContext("2d")!; gbb.filter = `blur(${Math.max(1, jA * 0.6)}px)`; gbb.drawImage(b, 0, 0);
  const mk = (cv: HTMLCanvasElement, srgb: boolean) => { const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  let col = mk(c, true), bump = mk(bb, false);
  if (o.vertical) { for (const t of [col, bump]) { t.center.set(0.5, 0.5); t.rotation = Math.PI / 2; t.matrixAutoUpdate = true; } }
  const r = { col, bump, metres: M }; cache.set(key, r); return r;
};

/** painted wood material; box projection by default (metres = side of one repeat), or the mesh UVs in repeats with box: false */
export const paintedWood = (o: WoodOpts) => {
  const T = woodTex(o);
  const m = new THREE.MeshStandardMaterial({ map: T.col, bumpMap: T.bump, bumpScale: o.relief ?? 1.2, roughness: o.rough ?? 0.78, metalness: 0 });
  const box = o.box !== false, U = { uScale: { value: 1 / T.metres } };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U);
    if (box) sh.vertexShader = "uniform float uScale;\n" + sh.vertexShader.replace("#include <uv_vertex>", `#include <uv_vertex>
      { vec3 an = abs(normal); vec2 q = an.x > an.y && an.x > an.z ? position.zy : (an.y > an.z ? position.xz : position.xy);
        q *= uScale; vMapUv = (mapTransform * vec3(q, 1.0)).xy; vBumpMapUv = (bumpMapTransform * vec3(q, 1.0)).xy; }`);
  };
  m.customProgramCacheKey = () => "woodp" + (box ? "c" : "u");
  return m;
};

/** painted iron: plain blue-grey with a soft sheen (cannons, hoops, fittings) */
export const paintedMetal = (color = "#6b7686", o: { rough?: number; metal?: number } = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: o.rough ?? 0.42, metalness: o.metal ?? 0.1 });

/** flat painted colour (plain hulls in bands): no texture, medium roughness */
export const flatPaint = (color: string, rough = 0.7) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: 0 });

/** PAINTED STONE (sea stacks, cliffs): a clean almost flat colour, long darker vertical cracks, soft horizontal strata and
 *  light streaks of painted light; no photo noise. Box projection (metres = side of one repeat). */
export const paintedStone = (o: { base: string; metres?: number; cracks?: number; seed?: number; px?: number; rough?: number }) => {
  const W = o.px ?? 1024, R = rnd(((o.seed ?? 3) * 7919) % 2147483646 || 1), base = new THREE.Color(o.base), dark = base.clone().multiplyScalar(0.62), lite = base.clone().lerp(new THREE.Color("#fff1dc"), 0.35);
  const c = document.createElement("canvas"); c.width = c.height = W; const g = c.getContext("2d")!;
  g.fillStyle = hex(base); g.fillRect(0, 0, W, W);
  // strata: horizontal bands of a very soft tone, wrapped
  for (let i = 0; i < 9; i++) { const y = R() * W, h = W * (0.03 + 0.08 * R()), k = R() < 0.5 ? dark : lite; g.fillStyle = `rgba(${Math.round(k.r * 255)},${Math.round(k.g * 255)},${Math.round(k.b * 255)},${0.12 + 0.1 * R()})`;
    for (const dy of [0, -W, W]) g.fillRect(0, y + dy, W, h); }
  // cracks: long vertical winding strokes, with a light lip beside them (painted light)
  const ng = o.cracks ?? 14;
  for (let i = 0; i < ng; i++) { const x0 = R() * W, y0 = R() * W, L = W * (0.3 + 0.6 * R()), amp = W * 0.015 * (0.5 + R()), w = Math.max(2, W / 300) * (0.7 + 1.3 * R());
    for (const dx of [0, -W, W]) for (const dy of [0, -W, W]) {
      g.lineCap = "round"; g.lineWidth = w; g.strokeStyle = `rgba(${Math.round(dark.r * 230)},${Math.round(dark.g * 230)},${Math.round(dark.b * 230)},0.55)`; g.beginPath();
      for (let y = 0; y <= L; y += 10) { const x = x0 + dx + amp * Math.sin(y / (W * 0.07) + i); if (y === 0) g.moveTo(x, y0 + dy + y); else g.lineTo(x, y0 + dy + y); } g.stroke();
      g.lineWidth = w * 0.6; g.strokeStyle = `rgba(${Math.round(lite.r * 255)},${Math.round(lite.g * 255)},${Math.round(lite.b * 255)},0.35)`; g.beginPath();
      for (let y = 0; y <= L; y += 10) { const x = x0 + dx + w * 1.4 + amp * Math.sin(y / (W * 0.07) + i); if (y === 0) g.moveTo(x, y0 + dy + y); else g.lineTo(x, y0 + dy + y); } g.stroke(); } }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.MeshStandardMaterial({ map: t, roughness: o.rough ?? 0.9 }), U = { uScale: { value: 1 / (o.metres ?? 8) } };
  m.onBeforeCompile = (sh) => { Object.assign(sh.uniforms, U);
    sh.vertexShader = "uniform float uScale;\n" + sh.vertexShader.replace("#include <uv_vertex>", `#include <uv_vertex>
      { vec3 an = abs(normal); vec2 q = an.x > an.y && an.x > an.z ? position.zy : (an.y > an.z ? position.xz : position.xy); vMapUv = q * uScale; }`); };
  m.customProgramCacheKey = () => "stonep";
  return m;
};
