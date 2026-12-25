// Pirate ship example · THE SHIP: a parametric hull built from frames (a 15 m gaff-rigged sloop). Metres; x = length (bow +x), y = 0 waterline, z = beam.
//   const s = buildShip(SLOOP);  root.add(s.g);  every frame:  s.update(t, sun, sunCol, cam)
//   s.deck = a node at deck height (characters and props hang from here and pitch with the ship)
// Materials: wood and iron PAINTED by code (kit/painted_wood.ts); no photos on the ship (only the sail weave normals).
// Reduced from a bigger kit: no gun ports, stern gallery, cannons, galley or wheel. Add your own pieces with the Builder.
import * as THREE from "three";
import { paintedWood, paintedMetal } from "../../kit/painted_wood";
import { Builder } from "../../kit/builder";
import { Ropes, ropeMat } from "../../kit/rope";
import { cloth, sailDrawing, type Cloth } from "../../kit/cloth";
import { lantern, paintFlag, type Lantern } from "./props";

export type ShipOpts = {
  length: number; beam: number; depth: number; draft: number; bulwark: number; sheer: number;
  hull: { tint: string }; stripes: { y0: number; y1: number; color: string }[];
  bulwarkIn: string; rail: string; railR: number; sail: string;
  mast: { s: number; height: number }; bowsprit: number; /** rigging rope radius */ rigging: number;
  lanterns?: [number, number, number][]; lanternScale?: number; flag?: boolean;
};

export const SLOOP: ShipOpts = {
  length: 15, beam: 4.6, depth: 1.25, draft: 1.6, bulwark: 0.78, sheer: 0.55,
  hull: { tint: "#8a5630" }, stripes: [{ y0: 1.68, y1: 1.86, color: "#b8402e" }, { y0: -0.05, y1: 0.32, color: "#3e5a45" }],
  bulwarkIn: "#c9583a", rail: "#d09a58", railR: 0.075, sail: "#efe2c4",
  mast: { s: 0.45, height: 11.5 }, bowsprit: 5, rigging: 0.014,
  lanterns: [[-5.0, 1.75, 2.0], [0.2, 1.75, 2.1], [-6.9, 2.3, 0]], lanternScale: 1, flag: true,
};

const msh = (g: THREE.BufferGeometry, m: THREE.Material, shadow = true) => { const me = new THREE.Mesh(g, m); me.castShadow = shadow; me.receiveShadow = true; return me; };

export type Ship = { g: THREE.Group; deck: THREE.Group; o: ShipOpts; sails: Cloth[]; lanterns: Lantern[];
  /** hull, bulwark and rail: a shot may switch their shadow off if a grazing sun would cover the deck (`sides.forEach(m => m.castShadow = false)`) */ sides: THREE.Mesh[];
  /** edge of the deck: half beam (m) at length x */ halfBeam: (x: number) => number; anchors: Record<string, THREE.Vector3>;
  update: (t: number, sun: THREE.Vector3, sunCol: THREE.Color, cam: THREE.Camera) => void };

export const buildShip = (o: ShipOpts): Ship => {
  const L = o.length, B = o.beam, g = new THREE.Group(), deckNode = new THREE.Group(); deckNode.position.y = o.depth; g.add(deckNode);
  // ---------- hull shape ----------
  const widthS = (s: number) => (s < 0.62 ? 0.84 + 0.16 * Math.sin((s / 0.62) * Math.PI / 2) : Math.pow(Math.max(0, Math.cos(((s - 0.62) / 0.38) * Math.PI / 2)), 0.72));
  const half = (s: number) => (B / 2) * widthS(s);
  const yTop = (s: number) => o.depth + o.bulwark + o.sheer * Math.pow(2 * s - 1, 2) * (s > 0.5 ? 1.2 : 0.75);
  const yKeel = (s: number) => -o.draft * (1 - 0.8 * Math.pow(Math.max(0, (s - 0.75) / 0.25), 1.5));
  const tumble = 0.07, fz = (t: number) => (t < 0.72 ? 1 - Math.pow(1 - t / 0.72, 2.3) : 1 - tumble * Math.pow((t - 0.72) / 0.28, 2));   // tumblehome of the topsides
  const sm = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const xS = (s: number, t: number) => -L / 2 + s * L + sm(0.86, 1, s) * t * 0.07 * L - sm(0.05, 0, s) * t * 0.02 * L;
  const P = (s: number, t: number, side: number, inset = 0) => { const y = yKeel(s) + t * (yTop(s) - yKeel(s)); return new THREE.Vector3(xS(s, t), y, side * Math.max(0, half(s) * fz(t) - inset)); };
  const tOf = (s: number, y: number) => (y - yKeel(s)) / (yTop(s) - yKeel(s));
  const sOfX = (x: number) => Math.min(1, Math.max(0, (x + L / 2) / L));
  const halfBeam = (x: number) => { const s = sOfX(x); return half(s) * fz(tOf(s, o.depth)); };

  /** skin: grid (s, t) → point; uv in metres (u along, v up; `vertical` = the texture has its planks vertical) */
  const skin = (s0: number, s1: number, t0: (s: number) => number, t1: (s: number) => number, side: number, nx: number, ny: number, inset = 0, metres = 2, vertical = false, flip = false) => {
    const pos: number[] = [], uv: number[] = [], idx: number[] = [];
    for (let i = 0; i <= nx; i++) { const s = s0 + ((s1 - s0) * i) / nx; for (let j = 0; j <= ny; j++) { const t = t0(s) + ((t1(s) - t0(s)) * j) / ny, p = P(s, t, side, inset);
      pos.push(p.x, p.y, p.z); const u = p.x / metres, v = p.y / metres; uv.push(vertical ? v : u, vertical ? u : v); } }
    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) { const a = i * (ny + 1) + j, b = a + 1, c = a + ny + 1, d = c + 1; const fl = (side > 0) !== flip; if (fl) idx.push(a, c, b, b, c, d); else idx.push(a, b, c, b, d, c); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); geo.setIndex(idx); geo.computeVertexNormals(); return geo;
  };
  const NX = 64, PLANK = { width: 0.25, len: 3.2, grain: 0.6, edge: 0.16, seamWidth: 0.012, relief: 1.6 };
  const mHull = paintedWood({ base: o.hull.tint, metres: 2, box: false, vertical: true, ...PLANK });
  const sides: THREE.Mesh[] = [];
  for (const side of [1, -1]) { const m = msh(skin(0, 1, () => 0, () => 1, side, NX, 22, 0, 2, true), mHull); sides.push(m); g.add(m); }
  // painted stripes: strips stuck to the hull (1.5 cm outside)
  for (const f of o.stripes) { const mF = paintedWood({ base: f.color, metres: 2, box: false, vertical: true, ...PLANK, grain: 0.2, seed: 3 });
    for (const side of [1, -1]) g.add(msh(skin(0.004, 0.996, (s) => Math.max(0, tOf(s, f.y0)), (s) => Math.min(1, tOf(s, f.y1)), side, NX, 2, -0.015, 2, true), mF, false)); }
  // transom: closes the hull at s = 0
  { const pts: THREE.Vector2[] = []; for (let j = 0; j <= 16; j++) { const p = P(0, j / 16, 1); pts.push(new THREE.Vector2(p.z, p.y)); } for (let j = 16; j >= 0; j--) { const p = P(0, j / 16, -1); pts.push(new THREE.Vector2(p.z, p.y)); }
    const ge = new THREE.ShapeGeometry(new THREE.Shape(pts)); ge.rotateY(-Math.PI / 2); ge.translate(-L / 2 - 0.01, 0, 0); g.add(msh(ge, paintedWood({ base: o.hull.tint, metres: 2, vertical: true, width: 0.3 }))); }
  // inner face of the bulwark, and the deck
  const mBI = paintedWood({ base: o.bulwarkIn, metres: 1.5, box: false, vertical: true, width: 0.19, len: 0, nails: false }), thick = 0.12;
  for (const side of [1, -1]) { const m = msh(skin(0.004, 0.99, (s) => tOf(s, o.depth), () => 1, side, NX, 4, thick, 1.5, true, true), mBI); sides.push(m); g.add(m); }
  { const pts: THREE.Vector2[] = []; for (let i = 0; i <= 60; i++) { const s = i / 60, p = P(s, tOf(s, o.depth), 1, thick * 0.5); pts.push(new THREE.Vector2(p.x, p.z)); }
    for (let i = 60; i >= 0; i--) { const s = i / 60, p = P(s, tOf(s, o.depth), -1, thick * 0.5); pts.push(new THREE.Vector2(p.x, p.z)); }
    const gd = new THREE.ShapeGeometry(new THREE.Shape(pts)); gd.rotateX(-Math.PI / 2); gd.translate(0, o.depth, 0);
    g.add(msh(gd, paintedWood({ base: "#dcb27a", metres: 1.8, width: 0.24, len: 2.6, grain: 1, variation: 0.08, edge: 0.18, knots: 3 }), false)); }
  // rail: a rounded handrail on top of the bulwark
  { const mR = paintedWood({ base: o.rail, metres: 1.2, width: 0.15, len: 0, nails: false });
    for (const side of [1, -1]) { const pts: THREE.Vector3[] = []; for (let i = 0; i <= 40; i++) { const s = 0.005 + (i / 40) * 0.985; const p = P(s, 1, side, thick * 0.5); p.y += o.railR * 0.4; pts.push(p); }
      const m = msh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 120, o.railR, 8, false), mR); sides.push(m); g.add(m); } }
  const A = new Builder(), mWood = paintedWood({ base: "#a8703c", metres: 1.4, vertical: true, width: 0.35, len: 0, nails: false, grain: 0.7 }), mIron = paintedMetal("#6c727c");
  // stanchions inside the bulwark
  const step = 1.1;
  for (const side of [1, -1]) for (let x = -L / 2 + step; x < L / 2 - step * 1.5; x += step) { const s = sOfX(x), y0 = o.depth, y1 = yTop(s), p = P(s, tOf(s, (y0 + y1) / 2), side, thick + 0.04);
    A.box(0.09, y1 - y0, 0.08, mBI, p.x, (y0 + y1) / 2, p.z, 0.01); }
  // wales: ribbons along each high stripe, they give a line of light above and of shadow below (the hull stops reading as a flat box)
  { const rC = 0.035, mWale = paintedWood({ base: "#7a4a28", metres: 1.5, width: 0.5, len: 0, nails: false, grain: 0.3 });
    for (const f of o.stripes.filter((f) => f.y0 > 0.5)) for (const y of [f.y0, f.y1]) for (const side of [1, -1]) { const pts: THREE.Vector3[] = [];
      for (let i = 0; i <= 48; i++) { const s = 0.006 + (i / 48) * 0.985; if (yTop(s) < y + 0.1) continue; pts.push(P(s, tOf(s, y), side, -rC * 0.6)); }
      if (pts.length > 3) g.add(msh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 160, rC, 8, false), mWale)); } }
  // ---------- mast, gaff, sails and rigging ----------
  const sails: Cloth[] = [], R = new Ropes(), r = o.rigging, mSpar = paintedWood({ base: "#b07a45", metres: 1.4, vertical: true, width: 0.35, len: 0, nails: false, grain: 0.8, seamWidth: 0.003 });
  const pl = o.mast, x = -L / 2 + pl.s * L, R0 = 0.17, H = pl.height, top = o.depth + H;
  A.cyl(R0 * 0.62, H, mSpar, x, o.depth + H / 2, 0, [0, 0, 0], 14, R0); for (let k = 1; k <= 4; k++) A.cyl(R0 * 1.08 - (k * R0 * 0.08), R0 * 0.25, mIron, x, o.depth + (H * k) / 6, 0, [0, 0, 0], 14);
  A.cyl(R0 * 2.4, R0 * 0.35, mWood, x, o.depth + H * 0.72, 0, [0, 0, 0], 14);   // masthead top
  { const gx = x - 0.2, boomY = o.depth + 2.45,   /* high boom: it passes over the crew's heads */ gaffY = o.depth + H * 0.66;
    A.cyl(0.07, 6.6, mSpar, gx - 3.3, boomY, 0, [0, 0, Math.PI / 2], 10);                                   // boom
    A.at([gx, gaffY, 0], [0, 0, Math.PI / 2 - 0.62], 1, () => A.cyl(0.06, 6.2, mSpar, 0, 3.1, 0, [0, 0, 0], 10));   // gaff
    const ang = 0.62, pX = gx - 6.2 * Math.cos(ang), pY = gaffY + 6.2 * Math.sin(ang);
    const v = cloth({ corners: [[0, 0], [-6.4, 0.05], [pX - gx, pY - boomY], [0, gaffY - boomY]], drawing: sailDrawing({ color: o.sail }), belly: 0.75, wind: 0.5, seg: [28, 28], boltRope: 0.025 });
    v.position.set(gx - 0.12, boomY + 0.1, 0.05); g.add(v); sails.push(v);
    // jib: from the bowsprit to the masthead
    const bx = L / 2 + o.bowsprit * 0.9, by = yTop(1) + o.bowsprit * 0.35;
    const d = bx - x - 0.4, hy = o.depth + H * 0.66 - (by - 0.2);   // luff along the stay: tack on the bowsprit, head up by the mast, clew aft and low
    const jib = cloth({ corners: [[0, 0], [-d * 0.62, 0.9], [-d * 0.96, hy], [-d * 0.965, hy + 0.01]], drawing: sailDrawing({ color: o.sail, cloths: 6, reefs: [] }), belly: 0.55, wind: 0.6, seg: [20, 20] });
    jib.position.set(bx - 0.3, by - 0.2, 0); g.add(jib); sails.push(jib);
    R.rope([bx, by, 0], [x, o.depth + H * 0.68, 0], { sag: 0.04, r });   // forestay
    R.rope([gx - 6.4, boomY, 0], [gx - 6.4, o.depth, 0.6], { sag: 0.02, r: r * 0.8 });   // sheet
    R.rope([pX, pY, 0], [x - 0.4, o.depth + H * 0.9, 0], { sag: 0.05, r: r * 0.8 });   // gaff topping lift
    R.rope([x - 0.3, o.depth + H * 0.7, 0.12], [x - 0.4, o.depth + 0.9, 0.35], { sag: 0.18, r: r * 0.9 });   // slack halyard
  }
  // shrouds: 3 per side, from the rail to the masthead, with ratlines
  const nS = 3;
  for (const side of [1, -1]) { const tops: THREE.Vector3[] = [], bots: THREE.Vector3[] = [];
    for (let k = 0; k < nS; k++) { const xb = x - 0.35 * (k - 0.5), s = sOfX(xb), pb = P(s, 1, side); pb.z += side * 0.25; pb.y -= 0.15;
      const pt = new THREE.Vector3(x, o.depth + H * 0.7, side * R0 * 1.5); R.rope(pb, pt, { sag: 0.01, r }); tops.push(pt); bots.push(pb);
      A.cyl(r * 4, r * 6, mWood, pb.x, pb.y + 0.12, pb.z, [0, 0, 0], 8);   // deadeye
      R.rope(pb, new THREE.Vector3(pb.x, pb.y - 0.35, pb.z - side * 0.04), { sag: 0, r: r * 0.9 }); }
    R.ratlines(bots[0], tops[0], bots[nS - 1], tops[nS - 1], 0.4, r * 0.6); }
  // masthead flag
  if (o.flag) { const f = cloth({ corners: [[0, 0], [1.5, 0], [1.5, 1.0], [0, 1.0]], drawing: paintFlag, belly: 0.12, wind: 1, seg: [16, 8], px: [512, 340] });
    f.position.set(x, top + 0.05, 0); f.rotation.y = Math.PI; f.castShadow = false; g.add(f); sails.push(f); A.cyl(0.025, 1.4, mSpar, x, top + 0.6, 0, [0, 0, 0], 8); }
  // bowsprit
  { const bx = L / 2, by = yTop(1); A.at([bx - 0.4, by - 0.1, 0], [0, 0, -Math.PI / 2 + 0.33], 1, () => A.cyl(0.1, o.bowsprit, mSpar, 0, o.bowsprit / 2, 0, [0, 0, 0], 10, 0.07)); }
  g.add(R.mesh(ropeMat("#a8845a", { pitch: 0.03, sway: 0.05 })));
  g.add(A.done());
  // lanterns: each hangs from an iron davit nailed to the rail (or a post on the centreline): nothing floats
  const lanterns: Lantern[] = (o.lanterns ?? []).map(([lx, y, z]) => { const e = o.lanternScale ?? 1, f = lantern(true); f.scale.setScalar(e); f.position.set(lx, y + 0.4 * e, z); g.add(f);
    const s = sOfX(lx), onRail = Math.abs(z) > 0.5, y0 = onRail ? yTop(s) - 0.35 * e : o.depth, yA = y + 0.55 * e, mP = new THREE.MeshStandardMaterial({ color: "#2b2a2c", roughness: 0.55, metalness: 0.4 });
    const zp = onRail ? Math.sign(z) * (halfBeam(lx) - thick * 0.5) : z - 0.25 * e;
    const post = msh(new THREE.CylinderGeometry(0.02 * e, 0.025 * e, yA - y0, 8), mP); post.position.set(lx, (y0 + yA) / 2, zp); g.add(post);
    const arm = msh(new THREE.CylinderGeometry(0.016 * e, 0.016 * e, Math.abs(zp - z) + 0.04, 6), mP); arm.rotation.x = Math.PI / 2; arm.position.set(lx, yA, (zp + z) / 2); g.add(arm);
    const hookM = msh(new THREE.CylinderGeometry(0.008 * e, 0.008 * e, 0.16 * e, 6), mP); hookM.position.set(lx, y + 0.475 * e, z); g.add(hookM);
    return f; });
  const anchors: Record<string, THREE.Vector3> = { bow: new THREE.Vector3(L / 2, yTop(1), 0), stern: new THREE.Vector3(-L / 2, yTop(0), 0) };
  const update = (t: number, sun: THREE.Vector3, sunCol: THREE.Color, cam: THREE.Camera) => { sails.forEach((v) => v.update(t, sun, sunCol, cam, 0.35)); };
  return { g, deck: deckNode, o, sails, lanterns, halfBeam, anchors, update, sides };
};
