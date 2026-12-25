/* True 3D layer for paisa-decode-reels: isometric dioramas + glossy 3D characters / mascots / .glb models.
 * Runs INSIDE the HyperFrames page (three.js, WebGL), so storyboard stills, live preview and the final render all
 * show real 3D with no separate pre-render. Pure function of time: every pose is computed from t, no clock, no random.
 *   window.PD3D.ready                         Promise: fonts + .glb models loaded
 *   PD3D.diorama(key, scene, t)  -> {canvas, project([x,y,z]) -> [sx, sy]}   opaque diorama frame (tilt-shift is 2D, in pd_engine.js)
 *   PD3D.items(key, scene, list, t) -> canvas                                 transparent layer with 3D characters at screen positions
 * Numbers marked [M] are measured from the 1.1M reference (references/STYLE_BIBLE.md §9).
 */
import * as THREE from 'three';
import { GLTFLoader } from './three/GLTFLoader.js';
import { RoundedBoxGeometry } from './three/RoundedBoxGeometry.js';

const S = window.SCENE, W = S.width || 1080, H = S.height || 1920;
// [M] orthographic iso camera: road edges at 10 deg, plot edges at ~112 deg in frame -> elevation 41 deg, yaw 15 deg
const CAM = Object.assign({ yaw: 15, pitch: 41 }, (S.style || {}).cam3d || {});
const PAL = Object.assign({   // [M] diorama palette (k-means of 30 s / 271 s frames)
  bg: '#F9E6D2', slab: '#EFD2AB', slabSide: '#E0B98E', grass: '#A7D084', road: '#4B424A', roadLine: '#F5EEE7',
  field: '#F1B029', fieldDark: '#E09A1E', plot: '#F3DDBB', plotGlow: '#F26B21', tree: '#7CC36B', trunk: '#9B6B4A',
  white: '#F5EEE7', orange: '#F26B21', pink: '#E56085', roof: '#E86C8F', glass: '#3E4A5E',
  shirt: '#1E908E', shirtLite: '#48AEAC', skin: '#CB8F6A', hair: '#2B211C', pants: '#433948', eyeWhite: '#FBF9F6',
}, (S.style || {}).pal3d || {});

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, k) => a + (b - a) * k;
const io = k => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
const back = k => { const c = 1.7; return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); };
function spring(x, d, z) { if (x <= 0) return 0; if (x >= d * 1.6) return 1; z = z || 0.5; const w = 9.5 / d, wd = w * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w * x) * (Math.cos(wd * x) + (z * w / wd) * Math.sin(wd * x)); }
function hash(a, b) { let h = (a * 374761393 + b * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967295; }
const col = c => new THREE.Color(PAL[c] || c);
const mat = (c, o = {}) => new THREE.MeshStandardMaterial(Object.assign({ color: col(c), roughness: 0.82, metalness: 0 }, o));
const gloss = (c, o = {}) => new THREE.MeshPhysicalMaterial(Object.assign({ color: col(c), roughness: 0.38, metalness: 0, clearcoat: 0.7, clearcoatRoughness: 0.25 }, o));
function keyed(keys, t, i, def) {   // keys: [[t, ...values]]
  if (!keys || !keys.length) return def;
  let p = keys[0], n = keys[keys.length - 1];
  for (let j = 0; j < keys.length; j++) { if (keys[j][0] <= t) p = keys[j]; if (keys[j][0] > t) { n = keys[j]; break; } }
  if (p === n || t >= n[0]) return (t >= n[0] ? n : p)[i];
  return lerp(p[i], n[i], io(clamp((t - p[0]) / Math.max(1e-6, n[0] - p[0]), 0, 1)));
}

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;

/* ---------- text on a texture (signposts) ---------- */
function labelTexture(lines, w = 512, h = 256) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const c = cv.getContext('2d');
  c.fillStyle = '#FFFDF8'; c.fillRect(0, 0, w, h);
  c.strokeStyle = PAL.orange; c.lineWidth = 14; c.strokeRect(7, 7, w - 14, h - 14);
  c.textAlign = 'center'; c.textBaseline = 'middle';
  c.fillStyle = '#4E4A57'; c.font = '600 38px "GeistMono"'; try { c.letterSpacing = '8px'; } catch (e) { /* */ }
  c.fillText((lines[0] || '').toUpperCase(), w / 2, h * 0.34);
  try { c.letterSpacing = '0px'; } catch (e) { /* */ }
  c.fillStyle = PAL.orange; c.font = '900 84px "Inter"'; c.fillText(lines[1] || '', w / 2, h * 0.68);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

/* ---------- diorama pieces (world units ~ metres, X along the road, Z across, Y up; every piece's base at y = 0) ---------- */
function box(w, h, d, m, r) { const g = r ? new RoundedBoxGeometry(w, h, d, 3, r) : new THREE.BoxGeometry(w, h, d); g.translate(0, h / 2, 0); const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o; }
function tree(s = 1) {
  const g = new THREE.Group();
  const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.14 * s, 0.18 * s, 1.3 * s, 10), mat('trunk')); tr.position.y = 0.65 * s; tr.castShadow = true; g.add(tr);
  const cr = new THREE.Mesh(new THREE.SphereGeometry(0.75 * s, 20, 14), mat('tree', { roughness: 0.7 })); cr.position.y = 1.7 * s; cr.castShadow = true; g.add(cr);
  return g;
}
function car(color, kind) {
  const g = new THREE.Group(); const L = kind === 'truck' ? 4.2 : 2.8;
  const body = box(L, 0.7, 1.5, gloss(color, { clearcoat: 0.9 }), 0.22); body.position.y = 0.28; g.add(body);
  const cab = box(kind === 'truck' ? 1.3 : 1.6, 0.6, 1.36, mat(kind === 'truck' ? color : 'white', { roughness: 0.3 }), 0.18); cab.position.set(kind === 'truck' ? L / 2 - 0.75 : -0.1, 0.95, 0); g.add(cab);
  if (kind === 'truck') { const cargo = box(2.6, 1.3, 1.5, mat('#F2C94C'), 0.12); cargo.position.set(-0.7, 0.95, 0); g.add(cargo); }
  const wm = mat('#2A2530', { roughness: 0.6 });
  for (const [x, z] of [[L * 0.32, 0.72], [-L * 0.32, 0.72], [L * 0.32, -0.72], [-L * 0.32, -0.72]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.22, 16), wm); w.rotation.x = Math.PI / 2; w.position.set(x, 0.3, z); w.castShadow = true; g.add(w);
  }
  return g;
}
function stripes(w, d, h, a, b, n) {   // awning / pandal cloth: alternating colours
  const g = new THREE.Group();
  for (let i = 0; i < n; i++) { const s = box(w / n, h, d, mat(i % 2 ? a : b, { roughness: 0.6 })); s.position.x = -w / 2 + (i + 0.5) * w / n; g.add(s); }
  return g;
}
function building(kind) {
  const g = new THREE.Group(); const parts = [];   // parts grow one after another
  if (kind === 'pump') {   // canopy on pillars, two fuel islands, an office block with an orange band
    const pillars = new THREE.Group();
    for (const [x, z] of [[-3, -1.6], [3, -1.6], [-3, 1.6], [3, 1.6]]) { const p = box(0.35, 3.2, 0.35, mat('white')); p.position.set(x, 0, z); pillars.add(p); }
    const canopy = new THREE.Group(); const top = box(8, 0.55, 5, mat('white', { roughness: 0.5 }), 0.1); top.position.y = 3.2; canopy.add(top);
    const band = box(8.05, 0.22, 5.05, mat('orange', { emissive: col('orange'), emissiveIntensity: 0.15 })); band.position.y = 3.25; canopy.add(band);
    const islands = new THREE.Group();
    for (const x of [-1.6, 1.6]) { const b = box(0.9, 0.25, 2.6, mat('#D9CFC4')); b.position.x = x; islands.add(b); const d = box(0.6, 1.4, 0.7, mat('white', { roughness: 0.4 }), 0.08); d.position.set(x, 0.25, 0); islands.add(d); const s = box(0.62, 0.3, 0.72, mat('orange')); s.position.set(x, 1.3, 0); islands.add(s); }
    const office = new THREE.Group(); const o = box(5.5, 2.6, 3.2, mat('white', { roughness: 0.6 }), 0.08); o.position.set(0, 0, -5.2); office.add(o);
    const ob = box(5.56, 0.35, 3.26, mat('orange')); ob.position.set(0, 2.2, -5.2); office.add(ob);
    const win = box(3.4, 1.0, 0.05, mat('glass', { roughness: 0.2 })); win.position.set(0, 0.9, -3.58); office.add(win);
    parts.push(islands, pillars, canopy, office);
  } else if (kind === 'shop') {
    const b = box(4.5, 2.4, 3.2, mat('white', { roughness: 0.6 }), 0.08);
    const aw = stripes(4.7, 1.4, 0.25, 'pink', 'white', 9); aw.position.set(0, 2.1, 2.0); aw.rotation.x = 0.35;
    const door = box(1.2, 1.6, 0.05, mat('glass')); door.position.set(0, 0, 1.62);
    parts.push(new THREE.Group().add(b, door), aw);
  } else if (kind === 'pandal') {
    const posts = new THREE.Group(); for (const [x, z] of [[-3.5, -2.5], [3.5, -2.5], [-3.5, 2.5], [3.5, 2.5]]) { const p = box(0.18, 2.6, 0.18, mat('#E8D7C0')); p.position.set(x, 0, z); posts.add(p); }
    const roof = stripes(7.4, 5.4, 0.5, 'pink', 'white', 11); roof.position.y = 2.6;
    const fringe = stripes(7.6, 5.6, 0.35, 'orange', 'field', 15); fringe.position.y = 2.3;
    parts.push(posts, fringe, roof);
  } else {   // house
    const b = box(3.2, 2.2, 2.8, mat('#F6E7D2', { roughness: 0.7 }), 0.06);
    const r = new THREE.Mesh(new THREE.ConeGeometry(2.6, 1.5, 4), mat('roof')); r.rotation.y = Math.PI / 4; r.position.y = 2.95; r.castShadow = true;
    parts.push(b, new THREE.Group().add(r));
  }
  parts.forEach(p => g.add(p));
  return { g, parts };
}

function buildDiorama(sc) {
  const w = sc.world || {}, scene = new THREE.Scene(); scene.background = col(w.bg || 'bg');
  const gw = (w.ground || {}).w || 64, gd = (w.ground || {}).d || 44;
  const slab = box(gw, 1.2, gd, mat('slab'), 0.6); slab.position.y = -1.2; scene.add(slab);
  slab.material = [mat('slabSide'), mat('slabSide'), mat('slab'), mat('slabSide'), mat('slabSide'), mat('slabSide')];
  const road = w.road || { z: 0, w: 5 };
  const r = box(gw, 0.06, road.w, mat('road', { roughness: 0.9 })); r.position.z = road.z; scene.add(r);
  for (let x = -gw / 2 + 1; x < gw / 2; x += 3) { const l = box(1.5, 0.02, 0.16, mat('roadLine')); l.position.set(x, 0.06, road.z); scene.add(l); }
  for (const s of [-1, 1]) { const e = box(gw, 0.025, 0.12, mat('roadLine')); e.position.set(0, 0.06, road.z + s * (road.w / 2 - 0.25)); scene.add(e); }
  for (const p of w.grass || []) { const g = box(p.w, 0.08, p.d, mat('grass'), 0.04); g.position.set(p.x, 0, p.z); scene.add(g); }
  for (const p of w.fields || []) {
    const n = Math.max(3, Math.round(p.d / 0.9));
    for (let i = 0; i < n; i++) { const s = box(p.w, 0.22, p.d / n * 0.7, mat(i % 2 ? 'field' : 'fieldDark', { roughness: 0.9 })); s.position.set(p.x, 0, p.z - p.d / 2 + (i + 0.5) * p.d / n); scene.add(s); }
  }
  const dyn = { plots: [], buildings: [], cars: [], signs: [] };
  for (const p of w.plots || []) {
    const g = new THREE.Group(); g.position.set(p.x, 0, p.z);
    const base = box(p.w, 0.05, p.d, mat('plot')); g.add(base);
    const gm = mat('plotGlow', { emissive: col('plotGlow'), emissiveIntensity: 0.5 });
    for (const [x, z, ww, dd] of [[0, -p.d / 2, p.w, 0.22], [0, p.d / 2, p.w, 0.22], [-p.w / 2, 0, 0.22, p.d], [p.w / 2, 0, 0.22, p.d]]) { const b = box(ww, 0.12, dd, gm); b.position.set(x, 0.03, z); g.add(b); }
    scene.add(g); dyn.plots.push({ p, g, gm });
  }
  for (const t of w.trees || []) { const tt = Array.isArray(t) ? { x: t[0], z: t[1], s: t[2] || 1 } : t; const o = tree(tt.s || 1); o.position.set(tt.x, 0, tt.z); scene.add(o); }
  for (const b of w.buildings || []) { const B = building(b.kind); B.g.position.set(b.x, 0, b.z); B.g.rotation.y = (b.rot || 0) * Math.PI / 180; B.g.scale.setScalar(b.scale || 1); scene.add(B.g); dyn.buildings.push({ b, ...B }); }
  for (const c of w.cars || []) { const o = car(c.color || '#3A7BD5', c.kind); scene.add(o); dyn.cars.push({ c, o }); }
  for (const s of w.signs || []) {
    const g = new THREE.Group(); g.position.set(s.x, 0, s.z);
    const pole = box(0.18, 2.6, 0.18, mat('#8E7A66')); g.add(pole);
    const board = new THREE.Mesh(new THREE.BoxGeometry(3.2, 1.6, 0.12), [mat('white'), mat('white'), mat('white'), mat('white'), new THREE.MeshStandardMaterial({ map: labelTexture([s.line1, s.line2]), roughness: 0.6 }), mat('white')]);
    board.position.y = 3.2; board.castShadow = true; g.add(board); g.rotation.y = (s.rot ?? CAM.yaw) * Math.PI / 180;
    scene.add(g); dyn.signs.push({ s, g });
  }
  // light: warm sun from the upper left + sky fill [E: shadows fall down-right in the references]
  scene.add(new THREE.HemisphereLight(0xFFF6EA, 0xC9B18F, 1.25));
  const sun = new THREE.DirectionalLight(0xFFF1DC, 2.1); sun.position.set(-26, 48, 30); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, near: 1, far: 160 }); sun.shadow.bias = -0.0006; sun.shadow.radius = 6;
  scene.add(sun); scene.add(sun.target);
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 500);
  return { scene, cam, dyn, sun, gw };
}

function poseDiorama(D, sc, t) {
  const u = t - sc.s, w = sc.world || {};
  for (const { p, g, gm } of D.dyn.plots) { const k = p.at == null ? 1 : clamp((u - p.at) / 0.5, 0, 1); g.visible = k > 0; g.scale.set(1, 1, 1); gm.emissiveIntensity = 0.35 + 0.35 * (0.5 + 0.5 * Math.sin(u * 4)); g.position.y = (1 - back(k)) * 0.6; }
  for (const { b, parts } of D.dyn.buildings) {
    const at = b.at ?? -99, dur = b.dur || 1.2;
    parts.forEach((pt, i) => { const k = clamp((u - at - i * dur / parts.length * 0.8) / (dur / parts.length * 1.4), 0, 1); const e = at < -50 ? 1 : back(k); pt.visible = e > 0.001; pt.scale.set(1, Math.max(0.001, e), 1); });
  }
  const road = w.road || { z: 0, w: 5 }, L = D.gw;
  for (const { c, o } of D.dyn.cars) {   // cars loop along their lane, deterministic in t
    const dir = (c.lane || 1) > 0 ? -1 : 1, sp = c.speed || 6;
    const x = -L / 2 + (((c.x0 || 0) + L / 2 + dir * sp * u) % L + L) % L;
    o.position.set(x, 0.06, road.z + (c.lane || 1) * road.w / 4); o.rotation.y = dir > 0 ? 0 : Math.PI;
  }
  for (const { s, g } of D.dyn.signs) { const k = s.at == null ? 1 : spring(u - s.at, 0.5, 0.5); g.scale.setScalar(Math.max(0.001, k)); }
  // camera: keys [t, x, z, span (visible width)] relative to the scene start + a slow creep in [M: zoom-in between moves]
  const k = sc.cam3d || [[0, 0, 0, 30]];
  const tx = keyed(k, u, 1, 0), tz = keyed(k, u, 2, 0), span = keyed(k, u, 3, 30) * (1 - 0.006 * u);
  const yaw = THREE.MathUtils.degToRad(CAM.yaw), pitch = THREE.MathUtils.degToRad(CAM.pitch), dist = 120;
  D.cam.position.set(tx + Math.sin(yaw) * Math.cos(pitch) * dist, Math.sin(pitch) * dist, tz + Math.cos(yaw) * Math.cos(pitch) * dist);
  D.cam.lookAt(tx, 0, tz);
  const hw = span / 2, hh = hw * H / W; Object.assign(D.cam, { left: -hw, right: hw, top: hh, bottom: -hh }); D.cam.updateProjectionMatrix();   // span = visible WIDTH in world units (same plan in 9:16 and 16:9)
  D.sun.position.set(tx - 26, 48, tz + 30); D.sun.target.position.set(tx, 0, tz); D.sun.target.updateMatrixWorld();
}

/* ---------- 3D characters, blob mascots, .glb (unit height 1, feet at y = 0) ---------- */
function person(it) {
  const g = new THREE.Group(), sk = gloss(it.skin || 'skin', { clearcoat: 0.35, roughness: 0.5 }), shirt = gloss(it.shirt || 'shirt'), pants = gloss(it.pants || 'pants', { clearcoat: 0.3 });
  const cap = (r, l, m) => { const o = new THREE.Mesh(new THREE.CapsuleGeometry(r, l, 8, 18), m); o.castShadow = true; return o; };
  const legs = [-0.065, 0.065].map(x => { const l = cap(0.052, 0.16, pants); l.position.set(x, 0.13, 0); g.add(l); const s = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 10), mat('#2A2530')); s.scale.set(1, 0.6, 1.4); s.position.set(x, 0.035, 0.02); g.add(s); return l; });
  const torso = cap(0.165, 0.17, shirt); torso.position.y = 0.42; torso.scale.set(1, 1, 0.82); g.add(torso);
  const arms = [-1, 1].map(sg => { const a = new THREE.Group(); a.position.set(sg * 0.19, 0.52, 0); const m = cap(0.045, 0.17, shirt); m.position.y = -0.11; a.add(m); const h = new THREE.Mesh(new THREE.SphereGeometry(0.05, 14, 10), sk); h.position.y = -0.24; a.add(h); g.add(a); return a; });
  const head = new THREE.Group(); head.position.y = 0.76; g.add(head);
  const hd = new THREE.Mesh(new THREE.SphereGeometry(0.19, 32, 24), sk); hd.castShadow = true; head.add(hd);
  for (const sg of [-1, 1]) { const e = new THREE.Mesh(new THREE.SphereGeometry(0.04, 12, 10), sk); e.position.set(sg * 0.19, 0, 0); head.add(e); }
  const hair = new THREE.Mesh(new THREE.SphereGeometry(0.197, 32, 16, 0, Math.PI * 2, 0, 1.15), gloss(it.hair || 'hair', { clearcoat: 0.5 })); hair.rotation.x = -0.25; head.add(hair);
  const eyes = [-1, 1].map(sg => {
    const e = new THREE.Group(); e.position.set(sg * 0.072, 0.02, 0.16);
    const w = new THREE.Mesh(new THREE.SphereGeometry(0.046, 16, 12), mat('eyeWhite', { roughness: 0.3 })); w.scale.set(1, 1.1, 0.55); e.add(w);
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.024, 12, 10), mat('#141018', { roughness: 0.2 })); p.position.z = 0.022; e.add(p);
    const c = new THREE.Mesh(new THREE.SphereGeometry(0.008, 8, 6), new THREE.MeshBasicMaterial({ color: 0xffffff })); c.position.set(0.008, 0.01, 0.04); e.add(c);
    head.add(e); return e;
  });
  const brows = [-1, 1].map(sg => { const b = new THREE.Mesh(new RoundedBoxGeometry(0.075, 0.016, 0.02, 2, 0.007), mat('hair')); b.position.set(sg * 0.072, 0.085, 0.172); head.add(b); return b; });
  const mouth = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.009, 8, 20, Math.PI), mat('#6E2E2A')); mouth.position.set(0, -0.075, 0.172); mouth.rotation.z = Math.PI; head.add(mouth);
  if (it.acc === 'glasses') for (const sg of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.008, 8, 24), mat('#1B1420')); r.position.set(sg * 0.072, 0.02, 0.19); head.add(r); }
  if (it.acc === 'cap') { const c = new THREE.Mesh(new THREE.SphereGeometry(0.205, 24, 12, 0, Math.PI * 2, 0, 1.0), gloss(it.capColor || 'orange')); c.rotation.x = -0.3; head.add(c); const v = box(0.24, 0.02, 0.16, gloss(it.capColor || 'orange')); v.position.set(0, 0.08, 0.2); head.add(v); }
  return { g, legs, arms, head, eyes, brows, mouth, kind: 'person' };
}
function mascot(it) {
  const g = new THREE.Group(), body = gloss(it.color || '#D7353A', { clearcoat: 0.9, roughness: 0.3 });
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.42, 40, 30), body); b.scale.set(1, 1.06, 0.9); b.position.y = 0.45; b.castShadow = true; g.add(b);
  const head = new THREE.Group(); head.position.y = 0.45; g.add(head);
  if (it.acc === 'horns' || it.acc === 'ears') for (const sg of [-1, 1]) { const h = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.26, 16), gloss(it.color || '#D7353A')); h.position.set(sg * 0.22, 0.42, 0); h.rotation.z = -sg * 0.35; head.add(h); }
  if (it.acc === 'crown') { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 0.14, 5, 1, true), gloss('#FDC83F', { metalness: 0.4, side: THREE.DoubleSide })); c.position.y = 0.5; head.add(c); }
  const eyes = [-1, 1].map(sg => {
    const e = new THREE.Group(); e.position.set(sg * 0.13, 0.08, 0.33);
    const w = new THREE.Mesh(new THREE.SphereGeometry(0.085, 16, 12), mat('eyeWhite', { roughness: 0.25 })); w.scale.set(1, 1.1, 0.5); e.add(w);
    const p = new THREE.Mesh(new THREE.SphereGeometry(0.04, 12, 10), mat('#141018')); p.position.z = 0.035; e.add(p); head.add(e); return e;
  });
  const brows = [-1, 1].map(sg => { const br = new THREE.Mesh(new RoundedBoxGeometry(0.15, 0.03, 0.03, 2, 0.012), mat('#1B1420')); br.position.set(sg * 0.13, 0.2, 0.36); head.add(br); return br; });
  const mouth = new THREE.Group(); mouth.position.set(0, -0.12, 0.36); head.add(mouth);
  const m = new THREE.Mesh(new THREE.SphereGeometry(0.13, 20, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), mat('#3A1020')); m.scale.set(1.2, 0.8, 0.3); mouth.add(m);
  if (it.mood !== 'happy') for (let i = 0; i < 3; i++) { const tth = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.06, 4), mat('#FFFFFF')); tth.rotation.z = Math.PI; tth.position.set(-0.07 + i * 0.07, -0.02, 0.04); mouth.add(tth); }
  return { g, legs: [], arms: [], head, eyes, brows, mouth, kind: 'mascot' };
}
const glbCache = {};
function glbModel(it) {
  const src = glbCache[it.src]; const g = new THREE.Group();
  if (!src) return { g, kind: 'glb' };
  const o = src.scene.clone(true); const bb = new THREE.Box3().setFromObject(o), sz = new THREE.Vector3(); bb.getSize(sz);
  const k = 1 / Math.max(1e-6, sz.y); o.scale.setScalar(k); o.position.set(-(bb.min.x + sz.x / 2) * k, -bb.min.y * k, -(bb.min.z + sz.z / 2) * k);
  o.traverse(m => { if (m.isMesh) m.castShadow = true; }); g.add(o); return { g, kind: 'glb' };
}
function shadowTex() {
  const cv = document.createElement('canvas'); cv.width = cv.height = 128; const c = cv.getContext('2d');
  const gr = c.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(0,0,0,0.55)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = gr; c.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(cv);
}
const SHADOW = shadowTex();

const layers = {};
function itemLayer(key, sc) {
  if (layers[key]) return layers[key];
  const scene = new THREE.Scene(); const night = /night|dark|board|indigo|slate/.test(sc.surface || '');
  scene.add(new THREE.HemisphereLight(0xFFFFFF, night ? 0x2A2448 : 0xB9A38C, night ? 0.9 : 1.4));
  const key1 = new THREE.DirectionalLight(0xFFF3E6, night ? 1.9 : 2.3); key1.position.set(-0.6, 1.0, 1.6); scene.add(key1);
  const rim = new THREE.DirectionalLight(night ? 0x8E7CFF : 0xFFE2C4, night ? 1.6 : 0.9); rim.position.set(1.2, 0.8, -1.2); scene.add(rim);
  const cam = new THREE.OrthographicCamera(0, W, 0, -H, -5000, 5000); cam.position.z = 1000;
  layers[key] = { scene, cam, rigs: {} }; return layers[key];
}
function poseRig(R, it, t) {
  const x = t - (it.at || 0), ph = hash(it.seed || 1, 5) * 6.28;
  const blink = (((t + ph) % 3.7) < 0.12) ? 0.12 : 1;
  for (const e of R.eyes || []) e.scale.y = blink;
  if (R.head) { R.head.rotation.y = Math.sin(t * 0.9 + ph) * 0.22 + (it.look || 0); R.head.rotation.z = Math.sin(t * 0.7 + ph) * 0.04; }
  const mood = it.mood || 'neutral', tilt = mood === 'angry' || mood === 'greedy' ? -0.35 : mood === 'sad' || mood === 'worried' ? 0.35 : 0;
  (R.brows || []).forEach((b, i) => { b.rotation.z = (i ? -1 : 1) * tilt; });   // sad: inner ends up, angry: inner ends down
  if (R.kind === 'person' && R.mouth) R.mouth.rotation.z = mood === 'sad' || mood === 'worried' ? 0 : Math.PI;
  (R.arms || []).forEach((a, i) => { a.rotation.z = (i ? 1 : -1) * (0.12 + 0.05 * Math.sin(t * 2.2 + ph + i)) + (it.wave && i ? -2.2 - 0.3 * Math.sin(t * 8) : 0); a.rotation.x = 0.1 * Math.sin(t * 1.6 + ph + i * 3); });
  return x > 0.6 ? Math.abs(Math.sin(x * 2.6 + ph)) * 0.012 : 0;   // idle bob, in units of height
}

async function preload() {
  if (document.fonts) await Promise.all(['600 38px "GeistMono"', '900 84px "Inter"'].map(f => document.fonts.load(f).catch(() => 0)));
  const srcs = new Set();
  for (const sc of S.scenes || []) for (const it of sc.items || []) if (it.type === 'glb3d' && it.src) srcs.add(it.src);
  const ld = new GLTFLoader();
  await Promise.all([...srcs].map(s => ld.loadAsync(s).then(g => { glbCache[s] = g; }).catch(e => console.error('glb load failed', s, e && e.message))));
  return true;
}

const dioramas = {};
window.PD3D = {
  ready: null,
  diorama(key, sc, t) {
    const D = dioramas[key] || (dioramas[key] = buildDiorama(sc));
    poseDiorama(D, sc, t); renderer.setClearColor(D.scene.background, 1); renderer.render(D.scene, D.cam);
    const v = new THREE.Vector3();
    return { canvas: renderer.domElement, project: p => { v.set(p[0], p[1], p[2]).project(D.cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; } };
  },
  // list: [{it, sx, sy (feet, screen px), px (screen px per unit height), alpha}]
  items(key, sc, list, t) {
    const L = itemLayer(key, sc);
    for (const r of Object.values(L.rigs)) r.g.visible = false;
    for (const e of list) {
      const id = e.it._id; let R = L.rigs[id];
      if (!R) {
        R = e.it.type === 'mascot3d' ? mascot(e.it) : e.it.type === 'glb3d' ? glbModel(e.it) : person(e.it);
        const sh = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.16), new THREE.MeshBasicMaterial({ map: SHADOW, transparent: true, depthWrite: false })); sh.position.set(0, 0.005, -0.4); R.g.add(sh); R.shadow = sh;
        R.g.rotation.x = 0.12; L.scene.add(R.g); L.rigs[id] = R;
      }
      R.g.visible = e.alpha > 0.01;
      const bob = poseRig(R, e.it, t);
      R.g.position.set(e.sx, -e.sy + (bob + (e.lift || 0) / Math.max(1, e.px)) * e.px, 0); R.g.scale.setScalar(e.px);
      R.g.rotation.y = (e.it.turn || 0) * Math.PI / 180 + (R.kind === 'glb' ? 0.4 * Math.sin(t * 0.6) : 0);
      if (R.shadow) { R.shadow.position.y = 0.005 - (e.lift || 0) / Math.max(1, e.px); R.shadow.material.opacity = clamp(1 - (e.lift || 0) / 300, 0.3, 1); }
      R.g.traverse(m => { if (m.material && !Array.isArray(m.material) && m !== R.shadow) { m.material.transparent = e.alpha < 0.999; m.material.opacity = e.alpha; } });
    }
    renderer.setClearColor(0x000000, 0); renderer.render(L.scene, L.cam);
    return renderer.domElement;
  },
};
window.PD3D.ready = preload().then(() => { window.dispatchEvent(new Event('pd3d-ready')); return true; });
