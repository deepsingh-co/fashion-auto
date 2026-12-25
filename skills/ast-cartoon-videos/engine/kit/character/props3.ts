// character · small props: barrel, golden mug and the cast's hand props, painted with the same gradient and ink shell as the character.
import * as THREE from "three";
import { paintMat, inkMat, INK } from "./paint";
import type { V3 } from "./skeleton";

const cache = new Map<string, THREE.Object3D>();

function barrelTex(): THREE.Texture {
  const W = 512, H = 256, c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d")!;
  const tones = ["#8A5730", "#7C4D29", "#935F35", "#84522C"];
  const n = 18; for (let i = 0; i < n; i++) { x.fillStyle = tones[(i * 7) % 4]; x.fillRect((i * W) / n, 0, W / n + 1, H); }
  x.fillStyle = "#4E2E1C"; for (let i = 0; i < n; i++) x.fillRect((i * W) / n - 1.5, 0, 3, H);
  x.fillStyle = "#4A4954"; for (const v of [0.2, 0.8]) x.fillRect(0, H * (1 - v) - 9, W, 18);
  x.fillStyle = INK; for (const v of [0.2, 0.8]) { x.fillRect(0, H * (1 - v) - 11, W, 3); x.fillRect(0, H * (1 - v) + 8, W, 3); }
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.anisotropy = 8; return t;
}

/** Standing barrel with its base at the origin. */
export function barrel(radius: number, height: number, light: V3): THREE.Object3D {
  const k = `barrel|${radius}|${height}|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), pts: THREE.Vector2[] = [], ptsInk: THREE.Vector2[] = [], T = 0.04;
  for (let i = 0; i <= 16; i++) { const v = i / 16, r = radius * (0.84 + 0.16 * Math.sin(Math.PI * v)); pts.push(new THREE.Vector2(r, v * height)); ptsInk.push(new THREE.Vector2(r + T, v * height + (v - 0.5) * 2 * T)); }
  g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 40), paintMat({ map: barrelTex(), shade: [0.72, 0.66, 0.7], bright: 0.05, rim: 0.06, light })));
  g.add(new THREE.Mesh(new THREE.LatheGeometry(ptsInk, 40), inkMat(INK, THREE.BackSide)));
  const lid = new THREE.Mesh(new THREE.CircleGeometry(radius * 0.84 - 0.05, 40).rotateX(-Math.PI / 2), inkMat("#5B3A22")); lid.position.y = height - 0.06; g.add(lid);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(radius * 0.84 - 0.02, 0.045, 8, 48).rotateX(Math.PI / 2), paintMat({ color: "#9A6638", shade: [0.75, 0.7, 0.72], light })); lip.position.y = height - 0.02; g.add(lip);
  cache.set(k, g); return g.clone();
}

/** Golden mug. The origin is the point of the handle where the ball hand rests; the body sits towards −x. */
export function mug(light: V3): THREE.Object3D {
  const k = `mug|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), gold = paintMat({ color: "#F2B425", shade: [0.78, 0.6, 0.45], bright: 0.06, rim: 0.12, sheen: 0.3, light }), inner = inkMat(INK, THREE.BackSide);
  const R = 0.17, BH = 0.4, T = 0.035;
  const body = new THREE.Mesh(new THREE.CylinderGeometry(R, R * 0.92, BH, 28), gold); body.position.set(-(R + 0.13), 0, 0);
  const bodyInk = new THREE.Mesh(new THREE.CylinderGeometry(R + T, R * 0.92 + T, BH + 2 * T, 28), inner); bodyInk.position.copy(body.position);
  const foam = new THREE.Mesh(new THREE.CylinderGeometry(R - 0.02, R - 0.02, 0.03, 24), inkMat("#FFF3DC")); foam.position.set(body.position.x, BH / 2 + 0.002, 0);
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.115, 0.04, 10, 28), gold); handle.position.set(-0.115, 0, 0);
  const handleInk = new THREE.Mesh(new THREE.TorusGeometry(0.115, 0.04 + T, 10, 28), inner); handleInk.position.copy(handle.position);
  g.add(handleInk, handle, bodyInk, body, foam);
  cache.set(k, g); return g.clone();
}

// ---------- cast props: pieces of revolution with an ink shell ----------
const cyl = (g: THREE.Object3D, rBottom: number, rTop: number, len: number, y: number, mat: THREE.Material, T = 0.03) => {
  const a = new THREE.Mesh(new THREE.CylinderGeometry(rTop, rBottom, len, 20), mat); a.position.y = y;
  const b = new THREE.Mesh(new THREE.CylinderGeometry(rTop + T, rBottom + T, len + 2 * T, 20), inkMat(INK, THREE.BackSide)); b.position.y = y;
  g.add(b, a);
};
/** Sheathed sword, 1.03 D from end to end. Axis +y: sheath from −0.56 to 0.12, guard at 0.14 and grip up to 0.46. The origin is where it crosses the sash. */
export function sword(sheath: string, grip: string, light: V3): THREE.Object3D {
  const k = `sword|${sheath}|${grip}|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), p = (color: string, sheen = 0) => paintMat({ color, shade: [0.7, 0.64, 0.72], bright: 0.05, rim: 0.1, sheen, paint: sheen ? 1 : 0.5, light });
  cyl(g, 0.03, 0.038, 0.68, -0.22, p(sheath)); cyl(g, 0.072, 0.072, 0.03, 0.14, p("#F2B92E", 0.4), 0.024); cyl(g, 0.034, 0.034, 0.3, 0.305, p(grip));
  cache.set(k, g); return g.clone();
}
/** Frying pan. The origin is the point of the handle where the hand rests; the handle points towards +x. */
export function pan(light: V3): THREE.Object3D {
  const k = `pan|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), iron = paintMat({ color: "#4B4A5E", shade: [0.66, 0.62, 0.72], bright: 0.06, rim: 0.14, sheen: 0.4, paint: 1, light });
  const grip = new THREE.Group(); grip.rotation.z = -Math.PI / 2; cyl(grip, 0.035, 0.035, 0.46, 0.2, paintMat({ color: "#8A5730", shade: [0.7, 0.64, 0.7], light })); g.add(grip);
  const plate = new THREE.Group(); plate.position.x = 0.72; cyl(plate, 0.25, 0.31, 0.08, 0, iron);
  const bottom = new THREE.Mesh(new THREE.CircleGeometry(0.275, 32).rotateX(-Math.PI / 2), inkMat("#33313F")); bottom.position.y = 0.042; plate.add(bottom); g.add(plate);
  cache.set(k, g); return g.clone();
}
/** Three-section spyglass along +y; the hand rests at the origin. */
/** spyglass lens glass (shared by every clone): plain night blue; a video can give it a `map` (reflection) */
export const LENS_MAT = new THREE.MeshBasicMaterial({ color: "#4a78d8", side: THREE.DoubleSide, toneMapped: false });
export function spyglass(light: V3): THREE.Object3D {
  const k = `spyglass|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), brass = paintMat({ color: "#F2B92E", shade: [0.78, 0.6, 0.45], bright: 0.06, rim: 0.12, sheen: 0.4, paint: 1, light }), leather = paintMat({ color: "#7A4326", shade: [0.7, 0.62, 0.68], light });
  cyl(g, 0.05, 0.05, 0.32, -0.02, brass); cyl(g, 0.064, 0.064, 0.26, 0.26, leather); cyl(g, 0.08, 0.08, 0.2, 0.48, brass);
  // the LENS sits at the mouth of the tube (objective): a brass ring and glass. The video can give it a reflection through LENS_MAT.map
  { const box = new THREE.Box3().setFromObject(g), yb = box.max.y, lensRim = new THREE.Mesh(new THREE.TorusGeometry(0.098, 0.014, 8, 30), brass); lensRim.rotation.x = Math.PI / 2; lensRim.position.y = yb;
    const glass = new THREE.Mesh(new THREE.CircleGeometry(0.098, 30), LENS_MAT); glass.rotation.x = Math.PI / 2; glass.position.y = yb + 0.004; glass.name = "lens"; g.add(lensRim, glass); }
  cache.set(k, g); return g.clone();
}
/** Wooden spoon along +y; the hand rests at the origin and the bowl sits at +0.5. */
export function spoon(light: V3): THREE.Object3D {
  const k = `spoon|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), wood = paintMat({ color: "#C98B4E", shade: [0.74, 0.64, 0.66], bright: 0.05, rim: 0.1, sheen: 0.3, paint: 1, light });
  cyl(g, 0.02, 0.024, 0.52, 0.15, wood, 0.024);
  const bowl = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 14), wood); bowl.scale.set(0.075, 0.105, 0.035); bowl.position.y = 0.5;
  const bowlInk = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 14), inkMat(INK, THREE.BackSide)); bowlInk.scale.set(0.1, 0.13, 0.06); bowlInk.position.y = 0.5;
  g.add(bowlInk, bowl);
  cache.set(k, g); return g.clone();
}

/** Golden hook hand. The origin is the wrist; +y comes out of the forearm; the hook curls in the x-y plane, towards +x. Height 0.36 D. */
export function hook(light: V3, color = "#F2B92E"): THREE.Object3D {
  const k = `hook|${color}|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), gold = paintMat({ color, shade: [0.78, 0.58, 0.42], bright: 0.07, rim: 0.14, sheen: 0.45, paint: 1, light }), inner = inkMat(INK, THREE.BackSide);
  cyl(g, 0.085, 0.1, 0.13, 0, gold, 0.026);   // cup over the stump
  const pts = [[0, 0.06], [0, 0.17], [0.035, 0.27], [0.12, 0.335], [0.215, 0.31], [0.265, 0.22], [0.25, 0.13], [0.2, 0.075]].map(([a, b]) => new THREE.Vector3(a, b, 0));
  const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal"), end = pts[pts.length - 1], tan = curve.getTangent(1).normalize(), q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), tan);
  g.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.034, 10, false), gold), new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.06, 10, false), inner));
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.034, 0.1, 10), gold); tip.position.copy(end).addScaledVector(tan, 0.05); tip.quaternion.copy(q);
  const tipInk = new THREE.Mesh(new THREE.ConeGeometry(0.062, 0.17, 10), inner); tipInk.position.copy(end).addScaledVector(tan, 0.058); tipInk.quaternion.copy(q);
  g.add(tip, tipInk);
  cache.set(k, g); return g.clone();
}
/** Standing gold ring (z axis). The origin is its centre; radius 0.075 D. */
export function goldRing(light: V3): THREE.Object3D {
  const k = `ring|${light}`; const y = cache.get(k); if (y) return y.clone();
  const g = new THREE.Group(), gold = paintMat({ color: "#FFC62E", shade: [0.78, 0.58, 0.42], bright: 0.08, rim: 0.16, sheen: 0.5, paint: 1, light });
  g.add(new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.046, 10, 32), inkMat(INK, THREE.BackSide)), new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.024, 10, 32), gold));
  cache.set(k, g); return g.clone();
}
