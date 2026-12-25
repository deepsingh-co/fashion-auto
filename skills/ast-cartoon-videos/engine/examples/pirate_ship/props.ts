// Pirate ship example · small world props: flat-colour materials, a hanging lantern and the ship's own flag drawing.
// Simple shapes with flat colours; grip at the origin (the lantern hangs towards −y from its ring).
import * as THREE from "three";
import { worldMat } from "../../kit/light";
import { paintedWood, paintedMetal } from "../../kit/painted_wood";
import { BARREL, barrelRadius, barrelLid, barrelLidRadius } from "./layout";

const MATS = new Map<string, THREE.MeshStandardMaterial>();
/** cached flat world material (double-sided); shine 0 = matte, 1 = polished */
export const mt = (c: string, shine = 0, o: { trans?: number; map?: THREE.Texture } = {}) => {
  const k = `${c}|${shine}|${o.trans ?? 1}|${o.map?.uuid ?? ""}`; let m = MATS.get(k);
  if (!m) { m = worldMat(c, { shine, map: o.map ?? null }); m.side = THREE.DoubleSide; if (o.trans !== undefined && o.trans < 1) { m.transparent = true; m.opacity = o.trans; m.depthWrite = false; } MATS.set(k, m); }
  return m; };
export const COL = { wood: "#9a6a3e", woodDark: "#6e4526", woodLight: "#c49a62", iron: "#5c6068", ironLight: "#9aa0a8", brass: "#d9a93e", gold: "#e8b63a", lead: "#4a4c54" };

const msh = (geo: THREE.BufferGeometry, mat: THREE.Material, p: [number, number, number] = [0, 0, 0], r: [number, number, number] = [0, 0, 0]) => { const m = new THREE.Mesh(geo, mat); m.position.set(...p); m.rotation.set(...r); return m; };
const group = (...children: THREE.Object3D[]) => { const g = new THREE.Group(); g.add(...children); return g; };
const shadowed = <T extends THREE.Object3D>(g: T) => { g.traverse((o) => { if ((o as THREE.Mesh).isMesh) { o.castShadow = true; o.receiveShadow = true; } }); return g; };
const cyl = (r0: number, r1: number, h: number, n = 16, open = false) => new THREE.CylinderGeometry(r0, r1, h, n, 1, open);
const torus = (R: number, r: number, n = 24) => new THREE.TorusGeometry(R, r, 8, n);

/** LANTERN: hangs from its ring (origin) downwards; `light(k)` turns the glass off or on (0-1). `withLight` adds an amber point light (costly: one per lantern) */
export type Lantern = THREE.Group & { light: (k: number) => void };
export const lantern = (withLight = false): Lantern => { const H = mt(COL.iron, 0.6), flame = new THREE.MeshStandardMaterial({ color: "#ffd27a", emissive: new THREE.Color("#ff9a2a"), emissiveIntensity: 2.2, roughness: 0.6 });
  const bars = [0, 1, 2, 3].map((i) => msh(cyl(0.005, 0.005, 0.2, 6), H, [0.062 * Math.cos(i * Math.PI / 2 + 0.78), -0.245, 0.062 * Math.sin(i * Math.PI / 2 + 0.78)]));
  const g = shadowed(group(msh(cyl(0.07, 0.085, 0.03, 12), H, [0, -0.36, 0]), msh(cyl(0.03, 0.08, 0.06, 12), H, [0, -0.115, 0]), msh(torus(0.045, 0.006), H, [0, -0.04, 0]), ...bars)) as Lantern;
  g.add(msh(cyl(0.058, 0.058, 0.2, 12), flame, [0, -0.245, 0]));   // the glass casts no shadow
  const pl = withLight ? new THREE.PointLight("#ffb050", 1.2, 4, 2) : null; if (pl) { pl.position.y = -0.245; g.add(pl); }
  g.light = (k: number) => { flame.emissiveIntensity = 2.2 * k; flame.color.set(k > 0.05 ? "#ffd27a" : "#5a544a"); if (pl) pl.intensity = 1.2 * k; }; return g; };

/** DECK BARREL standing on its base (origin = centre of the base): bulging staves with grain, four iron hoops and a plank lid.
 *  The shape is layout.ts `barrelRadius`, the same function the contact checker measures against. */
export const deckBarrel = (H = BARREL.height, tint = "#cc8c40") => {
  const g = new THREE.Group(), prof: THREE.Vector2[] = [];
  for (let i = 0; i <= 16; i++) { const y = (i / 16) * H; prof.push(new THREE.Vector2(barrelRadius(y, H), y)); }
  const geo = new THREE.LatheGeometry(prof, 40), uv = geo.attributes.uv, R = barrelRadius(H / 2, H);
  for (let i = 0; i < uv.count; i++) uv.setXY(i, (uv.getX(i) * 2 * Math.PI * R) / 0.9, (uv.getY(i) * H) / 0.9);
  const staves = paintedWood({ base: tint, metres: 0.9, box: false, width: 0.1, len: 0, nails: false, grain: 1.5, edge: 0.2, seamWidth: 0.011, variation: 0.11 });
  g.add(msh(geo, staves));
  const hoopM = paintedMetal("#465060", { rough: 0.36, metal: 0.3 });
  for (const u of [0.08, 0.25, 0.75, 0.92]) { const y0 = u * H - 0.027, y1 = u * H + 0.027;
    g.add(msh(new THREE.CylinderGeometry(barrelRadius(y1, H) + 0.008, barrelRadius(y0, H) + 0.008, 0.054, 40, 1, true), hoopM, [0, u * H, 0])); }
  const lidM = paintedWood({ base: "#b87c3c", metres: 0.6, box: false, width: 0.1, len: 0, nails: false, grain: 1.2 });
  g.add(msh(new THREE.CylinderGeometry(barrelLidRadius(H), barrelLidRadius(H), 0.02, 28), lidM, [0, barrelLid(H) - 0.01, 0]));
  return shadowed(g);
};

/** the ship's own flag, drawn on a W×H canvas: a black cloth with a round skull (round eye sockets and a crooked toothy grin) over two crossed bones.
 *  An invented design: replace it with your own crew's emblem. */
export const paintFlag = (g: CanvasRenderingContext2D, W: number, H: number) => { g.save(); g.scale(W / 512, H / 340); { const W = 512, H = 340;
  const INK = "#17151b", BONE = "#f4efe2", cx = W / 2, cy = H * 0.52, R = 78; g.lineCap = "round"; g.lineJoin = "round";
  g.fillStyle = "#211f27"; g.fillRect(0, 0, W, H); g.strokeStyle = "#3a3742"; g.lineWidth = 6; g.strokeRect(9, 9, W - 18, H - 18);
  for (const s of [-1, 1]) { const x0 = cx - s * 150, y0 = cy + 92, x1 = cx + s * 150, y1 = cy - 58;
    for (const [col, lw, rr] of [[INK, 40, 25], [BONE, 26, 18]] as const) { g.strokeStyle = col; g.fillStyle = col; g.lineWidth = lw; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
      for (const [x, y] of [[x0, y0], [x1, y1]]) for (const k of [-1, 1]) { g.beginPath(); g.arc(x + k * 5, y + k * s * 8, rr, 0, 7); g.fill(); } } }
  g.fillStyle = BONE; g.strokeStyle = INK; g.lineWidth = 9; g.beginPath(); g.arc(cx, cy, R, 0, 7); g.fill(); g.stroke();
  g.fillStyle = INK; for (const s of [-1, 1]) { g.beginPath(); g.ellipse(cx + s * 30, cy - 2, 17, 20, 0, 0, 7); g.fill(); }
  g.save(); g.translate(cx + 3, cy + 38); g.rotate(-0.08); g.beginPath(); g.moveTo(-44, -8); g.quadraticCurveTo(0, 12, 46, -14); g.quadraticCurveTo(40, 22, 0, 24); g.quadraticCurveTo(-36, 22, -44, -8); g.closePath();
  g.fillStyle = "#fffdf6"; g.fill(); g.lineWidth = 6; g.stroke(); g.clip(); g.lineWidth = 4; for (const x of [-26, -9, 8, 25]) { g.beginPath(); g.moveTo(x, -14); g.lineTo(x, 26); g.stroke(); } g.restore();
  } g.restore(); };
