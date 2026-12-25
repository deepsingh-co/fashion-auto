// character · paint: materials with a soft gradient that follows the light, clothes and bandana textures, and the face drawing.
// Colours from the character sheet §8. Colours are computed and written in sRGB as they are (no tone mapping).
import * as THREE from "three";
import type { Face } from "./skeleton";

export const INK = "#321D26"; // sheet §3
export const HAND_INK = "#2E1415";  // sheet §5
const FACE_INK = "#2B1820";

const rgb = (h: string) => { const c = parseInt(h.slice(1), 16); return new THREE.Vector3(((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255); };

const VERT = `
varying vec3 vN; varying vec3 vV; varying vec2 vUv; varying vec3 vW;
void main(){
  vUv = uv;
  vec4 wp = modelMatrix * vec4(position, 1.0); vW = wp.xyz;
  vN = normalize(mat3(modelMatrix) * normal);
  vV = normalize(cameraPosition - wp.xyz);
  gl_Position = projectionMatrix * viewMatrix * wp;
}`;
const FRAG = `
uniform vec3 uColor; uniform sampler2D uMap; uniform float uUseMap;
uniform vec3 uShade; uniform float uBright; uniform float uRim; uniform float uSheen; uniform float uPaint; uniform vec3 uLight; uniform float uSheenBack;
// site light (neutral by default: 1,1,1 and no lamps = the approved look as it is): colour of the key light on the lit side,
// tint of the shaded side and up to 2 point lamps (lantern, match) that warm the side facing them
uniform vec3 uLightColor; uniform vec3 uAmbient; uniform vec3 uPLP[2]; uniform vec3 uPLC[2]; uniform float uPLF[2]; uniform float uPLR[2];
// in world METRES (vW): grate = sun coming through a barred hatch (stripes on the character); spot = point light with a strong falloff (match)
uniform vec4 uGrA; uniform vec4 uGrB; uniform vec3 uGrDir; uniform vec3 uGrC; uniform vec3 uSpotP; uniform vec3 uSpotC; uniform float uSpotF; uniform float uSpotR;
varying vec3 vN; varying vec3 vV; varying vec2 vUv; varying vec3 vW;
void main(){
  vec3 base = uUseMap > 0.5 ? texture2D(uMap, vUv).rgb : uColor;
  vec3 N = normalize(vN); if (!gl_FrontFacing) N = -N;
  vec3 L = normalize(uLight); vec3 V = normalize(vV);
  // painted (uPaint): the shadow edge wobbles like a brush stroke and there is a second shadow patch with an edge; the sheen is a light patch of tone, not a plastic highlight
  float pulse = uPaint * (0.20 * sin(vUv.x * 18.85 + vUv.y * 7.0) * sin(vUv.y * 11.0 + 1.3) + 0.09 * sin(vUv.x * 31.42 + 2.0 + vUv.y * 4.0));
  float nl = dot(N, L) + pulse;
  float s = smoothstep(0.35, -0.7, nl);            // continuous gradient towards the side away from the light
  s = max(s, uPaint * 0.8 * smoothstep(-0.02, -0.22, nl));
  vec3 c = base * mix(vec3(1.0), uShade, s);
  c += uBright * smoothstep(0.15, 1.0, nl);          // lit side
  float fres = pow(1.0 - max(dot(N, V), 0.0), 3.0);
  c += uRim * fres * max(nl, 0.0);                  // rim of light on the edge that faces the light
  float h = dot(N, normalize(L + V));
  // uSheenBack (hair): at the back (u far from 0.5, same maths as backness() in hats.ts) the sheen narrows and drops, like the soft highlight seen from the front
  float phiU = (vUv.x - 0.5) * 6.2832, dBk = abs(atan(sin(phiU), cos(phiU))), xBk = clamp((dBk - 1.51) / 0.45, 0.0, 1.0);
  float kBk = uSheenBack * (1.0 - (1.0 - xBk) * (1.0 - xBk));
  if (uPaint > 0.0) c += uSheen * (1.0 - 0.8 * kBk) * smoothstep(mix(0.84, 0.9, kBk), mix(0.92, 0.99, kBk), h + pulse * 0.3) * (base * 0.55 + 0.2);
  else c += uSheen * pow(max(h, 0.0), 26.0);          // highlight streak (mug)
  c *= mix(uAmbient, uLightColor, smoothstep(-0.15, 0.55, nl));
  for (int i = 0; i < 2; i++) {
    if (uPLF[i] > 0.0) {
      vec3 d = uPLP[i] - vW; float r = length(d), at = 1.0 - smoothstep(0.0, uPLR[i], r);
      c += base * uPLC[i] * (uPLF[i] * at * at * smoothstep(-0.25, 0.7, dot(N, d / max(r, 1e-4))));
    }
  }
  if (uGrB.z > 0.0) {   // grate: walk from the point towards the sun up to the hatch plane and test whether it falls in a gap between bars and slats
    float t = (uGrA.w - vW.y) / max(-uGrDir.y, 1e-3); vec3 Q = vW - uGrDir * t; float lx = uGrA.y - uGrA.x, u = (Q.x - uGrA.x) / lx;
    float inside = step(0.0, t) * step(0.0, u) * step(u, 1.0) * (1.0 - smoothstep(uGrA.z - 0.03, uGrA.z, abs(Q.z)));
    float cell = fract(u * uGrB.x), dB = min(cell, 1.0 - cell) * lx / uGrB.x, gap = smoothstep(uGrB.y * 0.5, uGrB.y * 0.5 + 0.02, dB);
    if (uGrB.w > 0.0) { float dz = min(min(abs(Q.z + 0.3), abs(Q.z)), abs(Q.z - 0.3)); gap *= smoothstep(0.018, 0.034, dz); }
    c += base * uGrC * (uGrB.z * inside * gap * (0.3 + 0.7 * max(dot(N, -uGrDir), 0.0)));
  }
  if (uSpotF > 0.0) { vec3 d = uSpotP - vW; float r = length(d); c += base * uSpotC * (uSpotF / (1.0 + r * r / (uSpotR * uSpotR))) * smoothstep(-0.25, 0.8, dot(N, d / max(r, 1e-4))); }
  gl_FragColor = vec4(c, 1.0);
}`;

export interface PaintOpts { color?: string; map?: THREE.Texture; shade?: [number, number, number]; bright?: number; rim?: number; sheen?: number; sheenBack?: number; paint?: number; light: [number, number, number]; side?: THREE.Side }
export function paintMat(o: PaintOpts): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    vertexShader: VERT, fragmentShader: FRAG, side: o.side ?? THREE.FrontSide,
    uniforms: {
      uColor: { value: rgb(o.color ?? "#ffffff") }, uMap: { value: o.map ?? null }, uUseMap: { value: o.map ? 1 : 0 },
      uShade: { value: new THREE.Vector3(...(o.shade ?? [0.92, 0.89, 0.95])) }, uBright: { value: o.bright ?? 0.02 }, uRim: { value: o.rim ?? 0.06 }, uSheen: { value: o.sheen ?? 0 }, uSheenBack: { value: o.sheenBack ?? 0 }, uPaint: { value: o.paint ?? 0 },
      uLight: { value: new THREE.Vector3(...o.light) },
      uLightColor: { value: new THREE.Vector3(1, 1, 1) }, uAmbient: { value: new THREE.Vector3(1, 1, 1) },
      uPLP: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uPLC: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uPLF: { value: [0, 0] }, uPLR: { value: [1, 1] },
      uGrA: { value: new THREE.Vector4() }, uGrB: { value: new THREE.Vector4() }, uGrDir: { value: new THREE.Vector3(0, -1, 0) }, uGrC: { value: new THREE.Vector3() }, uSpotP: { value: new THREE.Vector3() }, uSpotC: { value: new THREE.Vector3() }, uSpotF: { value: 0 }, uSpotR: { value: 1 },
    },
  });
}
export const inkMat = (color = INK, side: THREE.Side = THREE.FrontSide) => new THREE.MeshBasicMaterial({ color, side: side, toneMapped: false });

const canvas2d = (w: number, h: number) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
const canvasTex = (c: HTMLCanvasElement, srgb = false) => {
  const t = new THREE.CanvasTexture(c);
  t.wrapS = THREE.RepeatWrapping; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
};

/** Striped shirt around the torso: u = around (0.5 = front), v = height (0 = hem). 0.2 D stripes like hoops (sheet §7). */
export function stripesTex(a: string, b: string, len: number, button?: string): THREE.Texture {
  const W = 512, H = 1024, c = canvas2d(W, H), x = c.getContext("2d")!;
  x.fillStyle = b; x.fillRect(0, 0, W, H);
  const period = 0.215, band = 0.116; // D: ~5 coloured stripes over a 1.08 D torso (sheet §7)
  x.fillStyle = a;
  for (let s = -0.045; s < len; s += period) {
    const y1 = H * (1 - s / len), y0 = H * (1 - (s + band) / len);
    x.fillRect(0, y0, W, y1 - y0);
  }
  if (button) { // test mark for the turn: a button on the front line
    x.fillStyle = button; x.beginPath();
    x.ellipse(W * 0.5, H * (1 - 0.5 / len), W * 0.05 / (2 * Math.PI * 0.33), H * 0.05 / len, 0, 0, Math.PI * 2); x.fill();
  }
  return canvasTex(c);
}

const rand = (i: number) => { const v = Math.sin(i * 12.9898 + 4.1) * 43758.5453; return v - Math.floor(v); };

/** Polka-dot bandana over the skull cap: u = around, v = 1 at the top and 0 at the edge. Painted: darker towards the edge, tone patches and uneven dots. */
export function bandanaTex(color: string, dotColor: string, radius: number, thetaMax: number, edge?: (u: number) => number): THREE.Texture {
  // with `edge` (edge theta per u) the bandana drops at the back: the canvas covers 2·thetaMax and its top half is the same as always
  const W = 1024, H = 512, HT = edge ? 2 * H : H, c = canvas2d(W, HT), x = c.getContext("2d")!;
  x.fillStyle = color; x.fillRect(0, 0, W, HT);
  for (let j = 0; j < 128; j++) { // gradient towards the edge, column by column (the edge drops at the back)
    const L = H * ((edge ? edge((j + 0.5) / 128) : thetaMax) / thetaMax);
    const g = x.createLinearGradient(0, 0, 0, L); g.addColorStop(0, "rgba(255,225,190,0.16)"); g.addColorStop(0.45, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(70,0,40,0.26)");
    x.fillStyle = g; x.fillRect(j * 8, 0, 8, HT);
  }
  for (let i = 0; i < 5; i++) { // brush patches
    const cx = rand(i) * W, cy = (0.45 + 0.5 * rand(i + 9)) * H, r = 90 + 80 * rand(i + 20);
    for (const k of [-1, 0, 1]) { const m = x.createRadialGradient(cx + k * W, cy, 4, cx + k * W, cy, r); m.addColorStop(0, i % 2 ? "rgba(70,0,40,0.16)" : "rgba(255,220,180,0.13)"); m.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = m; x.fillRect(0, 0, W, H); }
  }
  x.fillStyle = dotColor;
  const rows: [number, number, number][] = [[0.22, 3, 0.1], [0.6, 5, 0.0], [0.98, 7, 0.45], [1.3, 8, 0.1]]; // theta, how many, offset
  if (edge) rows.push([1.64, 8, 0.55], [1.98, 7, 0.2], [2.3, 5, 0.6]); // dots on the back drop
  let q = 0;
  for (const [theta0, n, offset] of rows) {
    for (let i = 0; i < n; i++) {
      q++;
      const theta = theta0 + 0.07 * (rand(q) - 0.5), r = 0.029 * (0.75 + 0.55 * rand(q + 50)); // D: ~0.06 D dot, uneven
      const u = ((i + offset + 0.37 + 0.25 * (rand(q + 80) - 0.5)) / n) % 1;
      if (theta > (edge ? edge(u) : thetaMax) - 0.08) continue;
      const y = H * (theta / thetaMax), ry = (r / (radius * thetaMax)) * H, rx = (r / (2 * Math.PI * radius * Math.sin(theta))) * W;
      for (const k of [-1, 0, 1]) { x.beginPath(); x.ellipse((u + k) * W, y, rx, ry, 0, 0, Math.PI * 2); x.fill(); }
    }
  }
  return canvasTex(c);
}

/** Clothes in layers over the torso of revolution (sheet §7: 2-4 big shapes): ang = around in rad (0 = front, + = the character's left), s = height in D from the hem. */
export type Layer =
  | { t: "plain"; color: string }
  | { t: "stripes"; a: string; b: string }
  | { t: "band"; s0: number; s1: number; color: string }
  | { t: "open"; s0: number; s1: number; a0: number; a1: number; inner: string }   // garment open at the front: gap of half-width a0 at the bottom and a1 at the top
  | { t: "panel"; s0: number; s1: number; a: number; color: string }                   // cloth panel at the front (apron)
  | { t: "tail"; ang: number; s0: number; s1: number; width: number; color: string }   // hanging end of a sash
  | { t: "buttons"; ang: number; s0: number; s1: number; n: number; r: number; color: string }
  | { t: "ribs"; s0: number; s1: number; n: number; color: string };              // small curved lines on the sides (skinny body)
export function clothesTex(layers: Layer[], len: number): THREE.Texture {
  const W = 1024, H = 640, c = canvas2d(W, H), x = c.getContext("2d")!;
  const X = (a: number) => W * (a / (2 * Math.PI) + 0.5), Y = (s: number) => H * (1 - s / len), T = (0.027 * H) / len, PX = W / (2 * Math.PI * 0.35);
  x.lineJoin = "round"; x.lineCap = "round"; x.strokeStyle = INK; x.lineWidth = T;
  for (const k of layers) {
    if (k.t === "plain") { x.fillStyle = k.color; x.fillRect(0, 0, W, H); }
    else if (k.t === "stripes") {
      x.fillStyle = k.b; x.fillRect(0, 0, W, H); x.fillStyle = k.a;
      for (let s = -0.045; s < len; s += 0.215) x.fillRect(0, Y(s + 0.116), W, Y(s) - Y(s + 0.116));
    } else if (k.t === "band") {
      x.fillStyle = k.color; x.fillRect(0, Y(k.s1), W, Y(k.s0) - Y(k.s1));
      for (const s of [k.s0, k.s1]) if (s > 0.02 && s < len - 0.02) { x.beginPath(); x.moveTo(-9, Y(s)); x.lineTo(W + 9, Y(s)); x.stroke(); }
    } else if (k.t === "open") {
      const am = (k.a0 + k.a1) / 2 + 0.05, sm = (k.s0 + k.s1) / 2;
      x.fillStyle = k.inner; x.beginPath(); x.moveTo(X(-k.a0), Y(k.s0)); x.quadraticCurveTo(X(-am), Y(sm), X(-k.a1), Y(k.s1)); x.lineTo(X(k.a1), Y(k.s1)); x.quadraticCurveTo(X(am), Y(sm), X(k.a0), Y(k.s0)); x.closePath(); x.fill(); x.stroke();
    } else if (k.t === "panel") {
      x.fillStyle = k.color; x.beginPath(); x.moveTo(X(-k.a), Y(k.s1)); x.lineTo(X(k.a), Y(k.s1)); x.quadraticCurveTo(X(k.a * 1.08), Y((k.s0 + k.s1) / 2), X(k.a * 0.9), Y(k.s0) + 20); x.lineTo(X(-k.a * 0.9), Y(k.s0) + 20); x.quadraticCurveTo(X(-k.a * 1.08), Y((k.s0 + k.s1) / 2), X(-k.a), Y(k.s1)); x.closePath(); x.fill(); x.stroke();
    } else if (k.t === "tail") {
      const x0 = X(k.ang), w = k.width * PX, y1 = Y(k.s1), y0 = Y(k.s0);
      x.fillStyle = k.color; x.beginPath(); x.moveTo(x0 - w * 0.5, y1 - 4); x.lineTo(x0 + w * 0.5, y1 - 4); x.quadraticCurveTo(x0 + w * 0.95, (y0 + y1) / 2, x0 + w * 0.7, y0); x.quadraticCurveTo(x0 + w * 0.1, y0 - w * 0.35, x0 - w * 0.45, y0 - w * 0.1); x.quadraticCurveTo(x0 - w * 0.75, (y0 + y1) / 2, x0 - w * 0.5, y1 - 4); x.closePath(); x.fill(); x.stroke();
    } else if (k.t === "buttons") {
      x.fillStyle = k.color; x.lineWidth = T * 0.6;
      for (let i = 0; i < k.n; i++) { const s = k.n > 1 ? k.s0 + ((k.s1 - k.s0) * i) / (k.n - 1) : k.s0; x.beginPath(); x.ellipse(X(k.ang), Y(s), k.r * PX, (k.r * H) / len, 0, 0, Math.PI * 2); x.fill(); x.stroke(); }
      x.lineWidth = T;
    } else if (k.t === "ribs") {
      x.save(); x.strokeStyle = k.color; x.lineWidth = T * 0.7;
      for (let i = 0; i < k.n; i++) { const s = k.s0 + ((k.s1 - k.s0) * i) / Math.max(1, k.n - 1); for (const sg of [-1, 1]) { x.beginPath(); x.moveTo(X(sg * 0.12), Y(s)); x.quadraticCurveTo(X(sg * 0.5), Y(s - 0.05), X(sg * 0.95), Y(s + 0.01)); x.stroke(); } }
      x.restore();
    }
  }
  return canvasTex(c);
}

/** Soft blob for the contact shadow. */
export function blobTex(): THREE.Texture {
  const c = canvas2d(128, 128), x = c.getContext("2d")!;
  const g = x.createRadialGradient(64, 64, 4, 64, 64, 62);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.55, "rgba(255,255,255,0.75)"); g.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = g; x.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

/** Face mark: at most one per character (sheet §12). side: +1 = the character's left eye (right of the image). */
export type Mark = { t: "scar" | "slash" | "patch" | "noEye" | "slashV"; side: 1 | -1 } | { t: "mustache" } | { t: "stitched" };   // slashV: vertical scar over the eye (opens with face.markEye); stitched: horizontal stitched scar under the eyes
type Ctx = CanvasRenderingContext2D;
/** Brush stroke with pressure: thick in the middle and thin at the ends (sheet §3: only the face features taper). */
function penStroke(x: Ctx, ax: number, ay: number, cx: number, cy: number, bx: number, by: number, w: number) {
  let nx = -(by - ay), ny = bx - ax; const l = Math.hypot(nx, ny) || 1; nx /= l; ny /= l;
  x.beginPath(); x.moveTo(ax, ay); x.quadraticCurveTo(cx + nx * w, cy + ny * w, bx, by); x.quadraticCurveTo(cx - nx * w, cy - ny * w, ax, ay); x.closePath(); x.fill();
  x.save(); x.lineWidth = w * 0.45; x.beginPath(); x.moveTo(ax, ay); x.quadraticCurveTo(cx, cy, bx, by); x.stroke(); x.restore();
}

/** Eye of the vertical scar: closed (lid) or open with a crimson iris and a red glow; the scar runs behind the eye. */
function slashEye(x: Ctx, face: Face, side: number, noSlash = false) {
  const o = face.markEye, ab = o ? Math.min(1, Math.max(0, o.open)) : 0, e = o?.scale ?? 1, b = o?.glow ?? 0;
  if (b > 0.01) { const r = 0.34 * (0.6 + 0.4 * b), g = x.createRadialGradient(0, 0, 0.02, 0, 0, r); g.addColorStop(0, `rgba(255,40,50,${0.62 * b})`); g.addColorStop(0.45, `rgba(225,16,40,${0.3 * b})`); g.addColorStop(1, "rgba(200,0,30,0)"); x.save(); x.fillStyle = g; x.beginPath(); x.arc(0, 0, r, 0, Math.PI * 2); x.fill(); x.restore(); }
  if (!noSlash) x.save(), x.fillStyle = "#3a1a20", x.strokeStyle = "#3a1a20", penStroke(x, side * 0.014, -0.225, -side * 0.016, -0.02, side * 0.01, 0.19, 0.0125), x.restore();
  if (ab < 0.06) { penStroke(x, -0.092, -0.012, 0, 0.034, 0.092, -0.004, 0.03); return; }
  // EXACTLY the kit's normal "moon" eye (lid + half moon, same measurements), with the half moon RED instead of ink
  x.save(); penStroke(x, -0.096 * e, 0, 0, -0.006, 0.096 * e, 0, 0.033);
  x.fillStyle = "#D9141E"; x.beginPath(); x.ellipse(0, 0.004, 0.068 * e, 0.1 * 0.75 * e * ab, 0, 0, Math.PI); x.fill(); x.restore();
}
/** Cigar in the corner of the mouth: base, direction and length in D on the face canvas. */
function cigarGeo(face: Face, dx: number, dy: number, comp: number) {
  const pu = face.cigar!, l = pu.side ?? 1, g = face.mouthTilt ?? 0, mx = 1.43 * dx + (face.mouthX ?? 0) * comp, my = 0.158 + dy * 1.1, a = -0.3 + (pu.ang ?? 0);
  const ux = l * Math.cos(a) * (0.6 + 0.4 * comp), uy = Math.sin(a);
  return { bx: mx + l * 0.085 * comp * Math.cos(g), by: my + 0.014 + l * 0.085 * Math.sin(g), ang: Math.atan2(uy, ux), L: (pu.kind === "cigarette" ? 0.2 : 0.29) * Math.hypot(ux, uy) };
}
/** Tip of the cigar (D, on the face canvas: x to the right of the image, y down): the smoke comes out of here. */
export function cigarTip(face: Face, dx: number, dy: number, comp: number): [number, number] { const q = cigarGeo(face, dx, dy, comp); return [q.bx + Math.cos(q.ang) * q.L, q.by + Math.sin(q.ang) * q.L]; }

/** The face: few ink features, thin and clean (sheet §6). The canvas covers 1.05 D; dx, dy = eye slide in D; comp = compression when turning. */
export function drawFace(face: Face, dx: number, dy: number, comp: number, skin: string, mark?: Mark): HTMLCanvasElement {
  const N = 512, c = canvas2d(N, N), x = c.getContext("2d")!;
  const k = N / 1.05; // px per D
  x.translate(N / 2, N / 2); x.scale(k, k);
  x.save(); x.beginPath(); x.ellipse(0, 0, 0.488, 0.488 * 0.93, 0, 0, Math.PI * 2); x.clip();
  x.lineCap = "round"; x.lineJoin = "round"; x.strokeStyle = FACE_INK; x.fillStyle = FACE_INK;
  const ey = (face.eyesY ?? 0.0) + dy, sep = 0.285 * comp, blink = Math.min(1, Math.max(0, face.blink ?? 0));
  if (mark && mark.t === "patch") { // the patch strap crosses the head
    const ex = dx + (mark.side * sep) / 2; x.lineWidth = 0.02; x.beginPath(); x.moveTo(ex - mark.side * 0.8, ey - 0.3); x.lineTo(ex + mark.side * 0.4, ey + 0.15); x.stroke();
  }
  for (const side of [-1, 1]) {
    const ex = dx + (side * sep) / 2, m = mark && mark.t !== "mustache" && mark.t !== "stitched" && mark.side === side ? mark.t : null;
    if (m === "noEye") continue;
    x.save(); x.translate(ex, ey); x.scale(comp, 1);
    if (m === "patch") { x.beginPath(); x.ellipse(0, 0.005, 0.1, 0.09, 0, 0, Math.PI * 2); x.fill(); x.restore(); continue; }
    const ab = 1 - blink;
    if (m === "slashV") { slashEye(x, face, side); x.restore(); continue; }
    if (face.brows && m !== "slash") { // no brow over the slash: brow + lid + scar read as a double cross
      x.save(); x.translate(0, -0.118 - face.brows.height); x.rotate(side * face.brows.ang);
      penStroke(x, -0.085, 0.004, 0, -0.014, 0.085, 0.004, 0.027); x.restore();
    }
    const kind = m === "slash" ? "slash" : blink > 0.92 ? "line" : face.eyes;
    if (kind === "slash") {
      // closed eye of the slash: lid curved downwards and the long scar, thin and slightly tilted, pushed outwards (a line + a line read as a cross)
      penStroke(x, -0.092, -0.012, 0, 0.034, 0.092, -0.004, 0.03);
      x.save(); x.lineWidth = 0.008; penStroke(x, side * 0.085, -0.25, side * 0.045, -0.02, side * 0.035, 0.215, 0.011); x.restore();
    } else if (kind === "moon" || kind === "line") {
      penStroke(x, -0.096, 0, 0, -0.006, 0.096, 0, 0.033);
      if (kind === "moon") { x.beginPath(); x.ellipse(0, 0.004, 0.068, 0.1 * (face.lid ?? 0.75) * ab, 0, 0, Math.PI); x.fill(); }
    } else if (kind === "chevron") {
      // the vertex points at the centre of the face: > <
      penStroke(x, side * 0.085, -0.075 * ab, side * 0.005, -0.0375 * ab, -side * 0.075, 0, 0.03); penStroke(x, -side * 0.075, 0, side * 0.005, 0.0375 * ab, side * 0.085, 0.075 * ab, 0.03);
    } else if (kind === "O") {
      // wide-open eyes: tall narrow oval with a thin stroke and a big low pupil (round thick rings read as glasses)
      x.lineWidth = 0.015; x.fillStyle = skin; x.beginPath(); x.ellipse(0, 0, 0.068, 0.098 * Math.max(ab, 0.1), 0, 0, Math.PI * 2); x.fill(); x.stroke();
      x.fillStyle = FACE_INK; x.beginPath(); x.ellipse(0, 0.018 * ab, 0.036, 0.046 * ab, 0, 0, Math.PI * 2); x.fill();
    } else if (kind === "arc") {
      penStroke(x, -0.09, 0.035 * ab, 0, -0.105 * ab, 0.09, 0.035 * ab, 0.032);
    } else if (kind === "blank") {
      // BLANK eyes: round without a pupil, thin stroke (fainted)
      x.save(); x.lineWidth = 0.016; x.fillStyle = "#fbfbf4"; x.beginPath(); x.ellipse(0, 0, 0.078, 0.092 * Math.max(ab, 0.1), 0, 0, Math.PI * 2); x.fill(); x.stroke(); x.restore();
    } else if (kind === "ring") {
      // open, staring eye with a crimson ring iris and a small pupil
      x.save(); x.lineWidth = 0.016; x.fillStyle = "#fbfbf4"; x.beginPath(); x.ellipse(0, 0, 0.082, 0.07 * Math.max(ab, 0.1), 0, 0, Math.PI * 2); x.fill(); x.stroke();
      x.strokeStyle = "#E0101A"; x.lineWidth = 0.02; x.beginPath(); x.arc(0, 0, 0.036, 0, Math.PI * 2); x.stroke(); x.fillStyle = FACE_INK; x.beginPath(); x.arc(0, 0, 0.016, 0, Math.PI * 2); x.fill(); x.restore();
    }
    else if (kind === "big") {
      // huge shiny eyes: light eyeball, sky-blue iris, big pupil and two highlights
      const ry = 0.118 * Math.max(ab, 0.08), mi = face.look ?? [0, 0];
      x.save(); x.lineWidth = 0.016; x.fillStyle = "#F1FAF6"; x.beginPath(); x.ellipse(0, 0, 0.112, ry, 0, 0, Math.PI * 2); x.fill(); x.save(); x.clip();
      const ix = 0.03 * mi[0], iy = 0.012 + 0.03 * mi[1];
      x.fillStyle = "#8FD6E4"; x.beginPath(); x.arc(ix, iy, 0.088, 0, Math.PI * 2); x.fill();
      x.fillStyle = FACE_INK; x.beginPath(); x.arc(ix * 1.25, iy, 0.055, 0, Math.PI * 2); x.fill();
      x.fillStyle = "#ffffff"; x.beginPath(); x.arc(ix - 0.034, iy - 0.04, 0.024, 0, Math.PI * 2); x.fill(); x.beginPath(); x.arc(ix + 0.034, iy + 0.034, 0.011, 0, Math.PI * 2); x.fill();
      x.restore(); x.beginPath(); x.ellipse(0, 0, 0.112, ry, 0, 0, Math.PI * 2); x.stroke(); x.restore();
    }
    if (m === "scar") {   // under the eye: a thin CURVED stroke with TWO cross stitches; it lives on the face canvas, so it turns and slides with the face
      x.save(); x.strokeStyle = "#2a1410"; x.lineCap = "round"; x.lineWidth = 0.0125; x.beginPath(); x.translate(side * 0.05, 0); x.moveTo(-0.046, 0.1); x.quadraticCurveTo(0.002, 0.136, 0.046, 0.096); x.stroke();   // on the cheek under the eye and outwards: it must not touch the eye or the mouth corner
      x.lineWidth = 0.0105; for (const [px, py, a] of [[-0.018, 0.1125, 0.22], [0.02, 0.1115, -0.24]]) { x.beginPath(); x.moveTo(px - 0.019 * Math.sin(a), py - 0.019 * Math.cos(a)); x.lineTo(px + 0.019 * Math.sin(a), py + 0.019 * Math.cos(a)); x.stroke(); }
      x.restore(); }
    x.restore();
  }
  if (face.markEye && face.markEye.side && face.markEye.open >= 0.06) {   // glowing eye on a HEALTHY eye: covers the normal eye and paints the open one on top
    x.save(); x.translate(dx + (face.markEye.side * sep) / 2, ey); x.scale(comp, 1); x.fillStyle = skin; x.beginPath(); x.ellipse(0, -0.005, 0.125, 0.1, 0, 0, Math.PI * 2); x.fill(); x.fillStyle = FACE_INK; slashEye(x, face, face.markEye.side, true); x.restore();
  }
  if (face.locks) {   // loose locks falling from the hair over the forehead and temple
    x.save(); x.fillStyle = face.locks; x.strokeStyle = face.locks;
    penStroke(x, dx - 0.05 * comp, -0.5, dx - 0.2 * comp, -0.3, dx - 0.115 * comp, ey - 0.165, 0.06);
    penStroke(x, dx + 0.16 * comp, -0.5, dx + 0.31 * comp, -0.33, dx + 0.235 * comp, ey - 0.14, 0.052);
    penStroke(x, dx + 0.02 * comp, -0.5, dx + 0.07 * comp, -0.36, dx + 0.035 * comp, ey - 0.225, 0.04);
    penStroke(x, dx - 0.36 * comp - 0.1, -0.36, dx - 0.4 * comp - 0.08, -0.12, dx - 0.36 * comp - 0.085, ey + 0.035, 0.046);
    x.restore();
  }
  if (mark && mark.t === "stitched") {   // horizontal stitched scar from side to side under the eyes; it slides with the face
    // ONE scar from cheek to cheek across the bridge of the nose, with 14 short perpendicular stitches; frown and eye bags marked
    const w = 0.445 * (0.5 + 0.5 * comp), y0 = ey + 0.098, ya = y0 + 0.03, yb = y0 - 0.03, yc = y0 + 0.022;
    x.save(); x.strokeStyle = "#3a1a20"; x.lineWidth = 0.0115; x.beginPath(); x.moveTo(dx - w, ya); x.quadraticCurveTo(dx, yb, dx + w, yc); x.stroke(); x.lineWidth = 0.0085;
    for (let i = 0; i < 14; i++) { const t = (i + 0.5) / 14, u = 1 - t, px = dx - w + 2 * w * t, py = u * u * ya + 2 * u * t * yb + t * t * yc, tx = 2 * w, ty = 2 * u * (yb - ya) + 2 * t * (yc - yb), tl = Math.hypot(tx, ty), nx = -ty / tl, ny = tx / tl, h = 0.0155 + 0.003 * (i % 3); x.beginPath(); x.moveTo(px - nx * h, py - ny * h); x.lineTo(px + nx * h, py + ny * h); x.stroke(); }
    x.strokeStyle = FACE_INK; x.lineWidth = 0.0085; x.globalAlpha = 0.8;
    for (const l of [-1, 1]) { x.beginPath(); x.moveTo(dx + l * 0.022 * comp, ey - 0.15); x.quadraticCurveTo(dx + l * 0.012 * comp, ey - 0.12, dx + l * 0.026 * comp, ey - 0.085); x.stroke();   // frown
      x.beginPath(); x.moveTo(dx + l * (sep / 2 - 0.07 * comp), ey + 0.058); x.quadraticCurveTo(dx + l * sep / 2, ey + 0.074, dx + l * (sep / 2 + 0.075 * comp), ey + 0.05); x.stroke(); }   // eye bag
    x.restore();
  }
  if (face.patch) {   // eye patch with strap: a face piece that moves from one eye to the other; the strap continues behind in 3D (build.ts)
    const q = face.patch, px = dx + (q.p * sep) / 2, py = ey - (q.raise ?? 0) + 0.004, k = 0.64 * Math.max(-1, Math.min(1, q.p));
    x.save(); x.strokeStyle = "#1F1A22"; x.lineWidth = 0.026; x.beginPath(); x.moveTo(px - 0.75, py - 0.75 * k); x.lineTo(px + 0.75, py + 0.75 * k); x.stroke();
    x.translate(px, py); x.rotate((q.tilt ?? 0) + Math.atan(k) * 0.5); x.scale(comp, 1);
    x.fillStyle = "#1F1A22"; x.beginPath(); x.moveTo(-0.108, -0.06); x.quadraticCurveTo(0, -0.095, 0.108, -0.06); x.quadraticCurveTo(0.112, 0.06, 0, 0.108); x.quadraticCurveTo(-0.112, 0.06, -0.108, -0.06); x.closePath(); x.fill();
    x.strokeStyle = "rgba(255,255,255,0.2)"; x.lineWidth = 0.011; x.beginPath(); x.moveTo(-0.075, -0.035); x.quadraticCurveTo(-0.02, -0.062, 0.05, -0.05); x.stroke();
    x.restore();
  }
  // mouth: slides 1.43 times as far as the eyes
  const w0: Record<string, number> = { smirk: 0.07, line: 0.1, wavy: 0.2, teeth: 0.25, o: 0.07, laugh: 0.24, smile: 0.2, talk: 1 };
  const w = w0[face.mouth] * (face.mouthScale ?? 1), open = face.mouthOpen ?? 1;
  x.save(); x.translate(1.43 * dx + (face.mouthX ?? 0) * comp, 0.158 + dy * 1.1); x.rotate(face.mouthTilt ?? 0); x.scale(comp, 1);
  if (mark && mark.t === "mustache") for (const sg of [-1, 1]) { // handlebar mustache: works as the nose (sheet §6)
    x.beginPath(); x.moveTo(0, -0.08); x.bezierCurveTo(sg * 0.06, -0.105, sg * 0.15, -0.06, sg * 0.2, -0.112); x.bezierCurveTo(sg * 0.19, -0.03, sg * 0.08, -0.022, 0, -0.048); x.closePath(); x.fill();
  }
  x.fillStyle = "#5C2027"; x.lineWidth = 0.024;
  if (face.mouth === "smirk") { x.fillStyle = FACE_INK; penStroke(x, -w / 2, 0.008, 0, -0.018, w / 2, 0.01, 0.028); }
  else if (face.mouth === "line") { x.fillStyle = FACE_INK; penStroke(x, -w / 2, 0, 0, 0.003, w / 2, 0, 0.026); }
  else if (face.mouth === "smile") { x.fillStyle = FACE_INK; penStroke(x, -w / 2, -0.01, 0, 0.07, w / 2, -0.02, 0.026); }
  else if (face.mouth === "wavy") {
    x.beginPath(); x.moveTo(-w / 2, 0.01); x.bezierCurveTo(-w * 0.3, -0.05, -w * 0.15, -0.05, 0, 0); x.bezierCurveTo(w * 0.15, 0.05, w * 0.3, 0.05, w / 2, -0.01); x.stroke();
  } else if (face.mouth === "o") { x.beginPath(); x.ellipse(0, 0.01, w / 2, 0.045 * open, 0, 0, Math.PI * 2); x.fill(); x.stroke(); }
  else if (face.mouth === "talk") {
    const h = face.talk ?? { w: 0.12, h: 0 }, a = h.w / 2;
    if (h.h < 0.015) { x.fillStyle = FACE_INK; penStroke(x, -a, 0, 0, 0.004, a, 0, 0.026); }
    else {
      const shape = () => { x.beginPath(); if (h.round) x.ellipse(0, h.h * 0.4, a, h.h / 2, 0, 0, Math.PI * 2); else { x.moveTo(-a, 0); x.quadraticCurveTo(0, -0.014, a, 0); x.quadraticCurveTo(a * 0.85, h.h, 0, h.h); x.quadraticCurveTo(-a * 0.85, h.h, -a, 0); x.closePath(); } };
      shape(); x.fill(); x.save(); shape(); x.clip();
      if (h.tongue) { x.fillStyle = "#E69A9C"; x.beginPath(); x.ellipse(0.01, h.h * 1.02, a * 0.62, h.h * 0.42, 0, 0, Math.PI * 2); x.fill(); }
      if (h.teeth) { x.fillStyle = skin; x.fillRect(-a, -0.03, 2 * a, 0.03 + Math.min(0.032, h.h * 0.38)); }
      x.restore(); shape(); x.stroke();
    }
  }
  else if (face.mouth === "teeth" || face.mouth === "laugh") {
    const depth = (face.mouth === "laugh" ? 0.2 : 0.13) * open;
    const shape = () => { x.beginPath(); x.moveTo(-w / 2, -0.012); x.quadraticCurveTo(0, 0.012, w / 2, -0.03); x.quadraticCurveTo(w * 0.28, depth, -w * 0.08, depth * 0.86); x.quadraticCurveTo(-w * 0.4, depth * 0.62, -w / 2, -0.012); x.closePath(); };
    shape(); x.fill();
    x.save(); shape(); x.clip();
    if (face.mouth === "laugh") { x.fillStyle = "#E69A9C"; x.beginPath(); x.ellipse(w * 0.06, depth * 1.02, w * 0.3, depth * 0.42, 0, 0, Math.PI * 2); x.fill(); }
    x.fillStyle = skin; const toothH = face.mouth === "laugh" ? 0.03 : 0.052;
    x.beginPath(); x.moveTo(-w / 2, -0.04); x.lineTo(w / 2, -0.05); x.lineTo(w / 2, toothH - 0.012); x.quadraticCurveTo(0, toothH + 0.022, -w / 2, toothH); x.closePath(); x.fill();
    if (face.mouth === "teeth") { x.lineWidth = 0.009; for (let i = -1; i <= 2; i++) { x.beginPath(); x.moveTo((i * w) / 5.2, -0.03); x.lineTo((i * w) / 5.2, toothH + 0.03); x.stroke(); } }
    x.restore();
    x.lineWidth = 0.024; shape(); x.stroke();
  }
  x.restore();
  x.restore();   // outside the head clip: the cigar may stick out of the outline
  if (face.cigar) {   // fat cigar or cigarette BITTEN in the mouth corner: shaded cylinder, detailed leaf/paper, ember and ash, and the lips on top
    const pu = face.cigar, cig = pu.kind === "cigarette", q = cigarGeo(face, dx, dy, comp), L = q.L, l2 = pu.side ?? 1;
    const G = cig ? 0.034 : 0.07, br = pu.unlit ? 0 : Math.min(1, Math.max(0, pu.ember ?? 0)), lit = !pu.unlit;
    if (!cig) { x.strokeStyle = FACE_INK; x.lineWidth = 0.02; x.lineCap = "round"; x.beginPath(); x.moveTo(q.bx - l2 * 0.21 * comp, q.by - 0.002); x.quadraticCurveTo(q.bx - l2 * 0.1 * comp, q.by + 0.014, q.bx + l2 * 0.012, q.by - 0.004); x.stroke(); }   // the bored mouth reaches the cigar
    x.save(); x.translate(q.bx, q.by); x.rotate(q.ang); x.lineCap = "butt"; x.lineJoin = "round";
    const cylGrad = (c0: string, c1: string, c2: string, h: number) => { const gr = x.createLinearGradient(0, -h / 2, 0, h / 2); gr.addColorStop(0, c0); gr.addColorStop(0.3, c1); gr.addColorStop(1, c2); return gr; };
    const segment = (a0: number, a1: number, h0: number, h1: number) => { x.beginPath(); x.moveTo(a0, -h0 / 2); x.lineTo(a1, -h1 / 2); x.lineTo(a1, h1 / 2); x.lineTo(a0, h0 / 2); x.closePath(); };
    const h0 = G * (cig ? 1 : 0.86), fc = cig ? (lit ? L * 0.9 : L) : (lit ? L * 0.8 : L), hAt = (u: number) => h0 + (G - h0) * (u / L);
    // soft shadow of the cigar on the skin, only next to the mouth (inside the head)
    { const sg = x.createLinearGradient(0, G * 0.35, 0, G * 0.35 + 0.045); sg.addColorStop(0, "rgba(70,32,22,0.30)"); sg.addColorStop(1, "rgba(70,32,22,0)"); x.fillStyle = sg; x.beginPath(); x.moveTo(-0.01, G * 0.3); x.lineTo(0.1, G * 0.3); x.lineTo(0.08, G * 0.35 + 0.045); x.lineTo(0, G * 0.35 + 0.045); x.closePath(); x.fill(); }
    // ink outline of the whole body
    x.fillStyle = FACE_INK; segment(0, L + 0.012, h0 + 0.024, G + 0.024); x.fill();
    if (cig) {   // white paper with a cream filter and its line
      x.fillStyle = cylGrad("#FFFFFF", "#F4F1EC", "#BDB7B0", G); segment(0.004, fc, h0, G); x.fill();
      x.fillStyle = cylGrad("#F6E7C4", "#E6CF9A", "#B79A62", G); segment(0.004, L * 0.3, h0, hAt(L * 0.3)); x.fill();
      x.fillStyle = "rgba(150,110,60,0.55)"; for (const [px, py] of [[0.02, -0.006], [0.035, 0.007], [0.05, -0.002], [0.012, 0.009]]) { x.beginPath(); x.arc(px * L / 0.2, py, 0.0025, 0, 7); x.fill(); }
      x.strokeStyle = "rgba(120,90,50,0.8)"; x.lineWidth = 0.004; x.beginPath(); x.moveTo(L * 0.3, -G / 2); x.lineTo(L * 0.3, G / 2); x.stroke();
    } else {   // tobacco leaf: brown with a top highlight, spiral wraps of the wrapper and a light vein
      x.fillStyle = cylGrad("#B27A4E", "#7E4A2A", "#3E2213", G); segment(0.004, fc, h0, hAt(fc)); x.fill();
      x.save(); segment(0.004, fc, h0, hAt(fc)); x.clip();
      x.strokeStyle = "rgba(48,24,12,0.5)"; x.lineWidth = 0.005; for (let u = 0.1; u < fc; u += 0.042) { x.beginPath(); x.moveTo(u, -G / 2); x.quadraticCurveTo(u + 0.012, 0, u + 0.03, G / 2); x.stroke(); }
      x.strokeStyle = "rgba(255,214,170,0.35)"; x.lineWidth = 0.006; x.beginPath(); x.moveTo(0.1, -G * 0.24); x.quadraticCurveTo(fc * 0.55, -G * 0.3, fc, -G * 0.2); x.stroke();
      x.fillStyle = "rgba(40,20,10,0.25)"; for (const [px, py, pr] of [[0.15, 0.012, 0.006], [0.2, -0.004, 0.004], [0.13, -0.014, 0.004]]) { x.beginPath(); x.arc(px, py, pr, 0, 7); x.fill(); }
      x.restore();
      // cigar band: red ring with gold edges next to the mouth
      const v0 = 0.045, v1 = 0.085; x.fillStyle = cylGrad("#E0484A", "#A3262A", "#5E1014", G); segment(v0, v1, hAt(v0) + 0.004, hAt(v1) + 0.004); x.fill();
      x.fillStyle = cylGrad("#FFE9A0", "#E2B23A", "#8A6414", G); segment(v0, v0 + 0.008, hAt(v0) + 0.006, hAt(v0) + 0.006); x.fill(); segment(v1 - 0.008, v1, hAt(v1) + 0.006, hAt(v1) + 0.006); x.fill();
      x.fillStyle = "#F1C94E"; x.beginPath(); x.arc((v0 + v1) / 2, -G * 0.05, 0.007, 0, 7); x.fill();
    }
    if (lit) {   // ember (a ring that glows with the puff) and grey ash with streaks and a jagged tip
      const e0 = fc - 0.012, glo = br > 0.02 ? `rgb(255,${Math.round(110 + 100 * br)},${Math.round(40 + 70 * br)})` : "#C9481F";
      x.fillStyle = cylGrad("#FF9B4A", glo, "#7A1E0C", G); segment(e0, fc + 0.004, hAt(e0), hAt(fc)); x.fill();
      x.fillStyle = cylGrad("#E6E2DD", "#BDB8B2", "#77726E", G); segment(fc + 0.004, L, hAt(fc) * 0.97, G * 0.95); x.fill();
      x.strokeStyle = "rgba(90,86,84,0.7)"; x.lineWidth = 0.004; for (let k = 0; k < 3; k++) { const u = fc + 0.01 + k * (L - fc) / 3.2; x.beginPath(); x.moveTo(u, -G / 2); x.quadraticCurveTo(u + 0.008, 0, u - 0.004, G / 2); x.stroke(); }
      x.fillStyle = FACE_INK; x.beginPath(); x.ellipse(L + 0.003, 0, G * 0.2 + 0.01, G * 0.5 + 0.01, 0, 0, 7); x.fill();
      x.fillStyle = "#CFCAC4"; x.beginPath(); x.ellipse(L + 0.003, 0, G * 0.2, G * 0.48, 0, 0, 7); x.fill();
      x.fillStyle = "#8F8A86"; for (const [ay, ar] of [[-G * 0.25, G * 0.13], [G * 0.18, G * 0.15], [0, G * 0.09]]) { x.beginPath(); x.arc(L + 0.005, ay, ar, 0, 7); x.fill(); }
      if (br > 0.02) { const gl = x.createRadialGradient(fc, 0, 0.004, fc, 0, 0.14); gl.addColorStop(0, `rgba(255,150,40,${0.75 * br})`); gl.addColorStop(1, "rgba(255,90,20,0)"); x.fillStyle = gl; x.beginPath(); x.arc(fc, 0, 0.14, 0, Math.PI * 2); x.fill(); }
    } else {   // unlit: the cut tobacco shows
      x.fillStyle = FACE_INK; x.beginPath(); x.ellipse(L + 0.002, 0, G * 0.2 + 0.008, G * 0.5 + 0.008, 0, 0, 7); x.fill();
      x.fillStyle = cig ? "#A0703F" : "#5A3219"; x.beginPath(); x.ellipse(L + 0.002, 0, G * 0.2, G * 0.48, 0, 0, 7); x.fill();
    }
    // lips that BITE: flesh of the mouth corner over the end, ink above and below, and their shadow on the cigar
    const lw = cig ? 0.016 : 0.022, hb = h0 / 2;
    x.fillStyle = "rgba(40,18,10,0.35)"; segment(0.012, 0.034, h0, h0); x.fill();   // lip shadow on the cigar
    x.fillStyle = FACE_INK; x.beginPath(); x.ellipse(0.004, 0, cig ? 0.011 : 0.014, hb + (cig ? 0.008 : 0.01), 0, 0, Math.PI * 2); x.fill();   // half-open mouth: the end goes inside
    x.strokeStyle = FACE_INK; x.lineCap = "round";
    x.lineWidth = cig ? 0.011 : 0.014; x.beginPath(); x.moveTo(-lw, -hb * 0.35); x.quadraticCurveTo(0.002, -hb - (cig ? 0.014 : 0.019), lw, -hb - 0.002); x.stroke();   // upper lip squeezing
    x.lineWidth = cig ? 0.009 : 0.012; x.beginPath(); x.moveTo(-lw, hb * 0.35); x.quadraticCurveTo(0.002, hb + (cig ? 0.012 : 0.016), lw, hb + 0.002); x.stroke();     // lower lip, thinner
    x.lineWidth = cig ? 0.011 : 0.014; x.beginPath(); x.moveTo(-lw - 0.016, 0); x.lineTo(-0.006, 0); x.stroke();   // the mouth line reaches the cigar
    x.restore();
  }
  return c;
}
export function faceTex(face: Face, dx: number, dy: number, comp: number, skin: string, mark?: Mark): THREE.Texture {
  const t = new THREE.CanvasTexture(drawFace(face, dx, dy, comp, skin, mark));
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

/** Site light for the character and its props (the set exposes it per frame, see examples/pirate_ship/lights.ts). No fields = neutral (the approved look).
 *  color: colour of the key light (tints the lit side; e.g. an orange evening sun or a blue moon); ambient: multiplier of the shaded side;
 *  lamps: up to 2 lights {pos, color, strength (0-1.5), reach (D)} that warm the side facing them (amber lantern, match). Values per frame. */
export interface Lamp { pos: [number, number, number]; color: string; strength: number; reach: number }
/** sun through a barred hatch, in world METRES: opening from x0 to x1 and from −z to z at height y, n bars of width `bar` (m) along x, slats at z = −0.3/0/0.3 if `slats`; dir = where the light goes (normalised) */
export interface Grate { x0: number; x1: number; z: number; y: number; n: number; bar: number; slats?: boolean; dir: [number, number, number]; color: string; strength: number }
/** point light in world METRES with a strong falloff 1/(1+(r/r0)²): match, candle */
export interface Spot { pos: [number, number, number]; color: string; strength: number; r0: number }
export interface SiteLight { color?: string; ambient?: string; lamps?: Lamp[]; grate?: Grate; spot?: Spot }
const linear = (h: string) => rgb(h);
/** Puts the site light on every painted material of an object (character, hat, props). Pure function of the value: call it every frame. */
export function applySiteLight(obj: THREE.Object3D, l?: SiteLight) {
  const col = l?.color ? linear(l.color) : new THREE.Vector3(1, 1, 1), amb = l?.ambient ? linear(l.ambient) : new THREE.Vector3(1, 1, 1), pl = (l?.lamps ?? []).slice(0, 2);
  obj.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.ShaderMaterial | undefined; const u = m?.uniforms; if (!u?.uLightColor) return;
    u.uLightColor.value.copy(col); u.uAmbient.value.copy(amb);
    for (let i = 0; i < 2; i++) { const p = pl[i]; u.uPLF.value[i] = p ? p.strength : 0; if (p) { u.uPLP.value[i].set(...p.pos); u.uPLC.value[i].copy(linear(p.color)); u.uPLR.value[i] = p.reach; } }
    if (!u.uGrB) return; const rj = l?.grate, fo = l?.spot;
    u.uGrB.value.set(rj?.n ?? 0, rj?.bar ?? 0, rj ? rj.strength : 0, rj?.slats ? 1 : 0); if (rj) { u.uGrA.value.set(rj.x0, rj.x1, rj.z, rj.y); u.uGrDir.value.set(...rj.dir).normalize(); u.uGrC.value.copy(linear(rj.color)); }
    u.uSpotF.value = fo ? fo.strength : 0; if (fo) { u.uSpotP.value.set(...fo.pos); u.uSpotC.value.copy(linear(fo.color)); u.uSpotR.value = fo.r0; }
  });
}
