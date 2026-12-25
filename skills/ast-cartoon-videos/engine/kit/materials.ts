// KIT · MATERIALS: rounded boxes and PHOTO PBR texture sets (Poly Haven CC0, downscaled to 1k).
// The example only uses one set (rough_linen, the sail weave); scripts/fetch_assets.mjs downloads it.
// Files are expected as <name>_{col,nor,rough}_1k.jpg inside the folder given to texBase().
//   texBase(staticFile("tex/"));  const J = pbrSet("rough_linen");  ...  await texturesReady()  (inside delayRender)
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

/** box with rounded edges (radius capped at a quarter of the smallest side) */
export const roundedBox = (w: number, h: number, d: number, r = 0.03) => new RoundedBoxGeometry(w, h, d, 2, Math.min(r, Math.min(w, h, d) * 0.25));

let BASE = "";
const PENDING: Promise<unknown>[] = [];
/** folder (URL) where the maps live; call it once before building the set */
export const texBase = (url: string) => { BASE = url.endsWith("/") ? url : url + "/"; };
/** promise that resolves when every map requested so far has loaded (await it inside delayRender) */
export const texturesReady = () => Promise.all(PENDING);
export type PBRSet = { col: THREE.Texture; nor: THREE.Texture; rough: THREE.Texture; lum: { value: number } };
const sets = new Map<string, PBRSet>();
const meanLum = (img: CanvasImageSource) => {
  const c = document.createElement("canvas"); c.width = c.height = 16; const g = c.getContext("2d")!; g.drawImage(img, 0, 0, 16, 16);
  const d = g.getImageData(0, 0, 16, 16).data; let s = 0; const lin = (v: number) => Math.pow(v / 255, 2.2);
  for (let i = 0; i < d.length; i += 4) s += 0.2126 * lin(d[i]) + 0.7152 * lin(d[i + 1]) + 0.0722 * lin(d[i + 2]);
  return Math.max(0.02, s / 256);
};
export const pbrSet = (name: string, res = "1k"): PBRSet => {
  const key = res === "1k" ? name : name + "@" + res;
  let j = sets.get(key); if (j) return j;
  const L = new THREE.TextureLoader(), lum = { value: 0.2 };
  const load = (kind: string, srgb: boolean) => {
    let ok: () => void = () => {}; PENDING.push(new Promise<void>((r) => { ok = r; }));
    const t = L.load(`${BASE}${name}_${kind}_${res}.jpg`, (tt) => { if (srgb) lum.value = meanLum(tt.image as CanvasImageSource); ok(); }, undefined, (e) => { console.error("missing texture (run scripts/fetch_assets.mjs):", name, kind, e); ok(); });
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t;
  };
  j = { col: load("col", true), nor: load("nor", false), rough: load("rough", false), lum };
  sets.set(key, j); return j;
};
