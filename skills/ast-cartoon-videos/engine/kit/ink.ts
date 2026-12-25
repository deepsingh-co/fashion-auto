// KIT · INK. The target style's LINE on the set: every piece (barrel, cannon, rail, hull, pillar)
// gets a dark outline with an almost constant on-screen width, just like the characters. No compositor: an "inverted hull" — the same mesh
// painted on the inside (BackSide) and pushed outwards on screen along a SMOOTHED normal (the average of the normals of the vertices
// that share a position, so hard-edged boxes do not split open at the corners).
//   inkOutline(ship.g, { width: 0.014 });                       // once, after building; anything added later is not inked
//   inkOutline(pillars, { width: 0.25, max: 3 });               // far pieces: width in m, with a cap in px
//   INK.color.set("#070a14")                                     // per time of day (shared by every outline)
// Width: `width` m in the world, clamped between `min` and `max` px (px of a 1920-high frame; it scales with the canvas).
// Not inked: transparent things, sprites, points, lines, custom shader materials, nor anything marked with userData.noInk (nor its children).
import * as THREE from "three";

export const INK = { color: new THREE.Color("#2e1a10") };
export type InkOpts = { width?: number; min?: number; max?: number; filter?: (m: THREE.Mesh) => boolean };

const VERT = /* glsl */ `attribute vec3 nInk; uniform float uG, uMin, uMax; uniform vec2 uRes;
#include <common>
#include <fog_pars_vertex>
#include <clipping_planes_pars_vertex>
void main(){
  vec4 mvPosition = vec4(position, 1.0); vec3 n = nInk;
  #ifdef USE_INSTANCING
    mvPosition = instanceMatrix * mvPosition; n = mat3(instanceMatrix) * n;
  #endif
  mvPosition = modelViewMatrix * mvPosition; n = normalMatrix * n;
  gl_Position = projectionMatrix * mvPosition;
  vec2 d = n.xy; float l = length(d); d = l > 1e-5 ? d / l : vec2(0.0);
  float k = uRes.y / 1920.0, px = clamp(uG * projectionMatrix[1][1] * uRes.y * 0.5 / max(gl_Position.w, 1e-3), uMin * k, uMax * k);
  gl_Position.xy += d * px * 2.0 / uRes * gl_Position.w;
  #include <clipping_planes_vertex>
  #include <fog_vertex>
}`;
const FRAG = /* glsl */ `uniform vec3 uColor;
#include <common>
#include <fog_pars_fragment>
#include <clipping_planes_pars_fragment>
void main(){
  #include <clipping_planes_fragment>
  gl_FragColor = vec4(uColor, 1.0);
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

const done = new WeakSet<THREE.BufferGeometry>();
/** adds the nInk attribute to the geometry: the average normal of all the vertices that share a position */
export const inkNormals = (g: THREE.BufferGeometry) => {
  if (done.has(g) || !g.attributes.position) return; done.add(g);
  if (!g.attributes.normal) g.computeVertexNormals();
  const p = g.attributes.position as THREE.BufferAttribute, nn = g.attributes.normal as THREE.BufferAttribute, N = p.count, out = new Float32Array(N * 3), map = new Map<string, number[]>();
  for (let i = 0; i < N; i++) { const k = `${Math.round(p.getX(i) * 2000)},${Math.round(p.getY(i) * 2000)},${Math.round(p.getZ(i) * 2000)}`; const a = map.get(k); if (a) a.push(i); else map.set(k, [i]); }
  for (const ids of map.values()) { let x = 0, y = 0, z = 0; for (const i of ids) { x += nn.getX(i); y += nn.getY(i); z += nn.getZ(i); }
    const l = Math.hypot(x, y, z) || 1; for (const i of ids) { out[i * 3] = x / l; out[i * 3 + 1] = y / l; out[i * 3 + 2] = z / l; } }
  g.setAttribute("nInk", new THREE.BufferAttribute(out, 3));
};

const res = new THREE.Vector2();
const inkMat = (o: Required<Pick<InkOpts, "width" | "min" | "max">>, planes: THREE.Plane[] | null) => {
  const m = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, side: THREE.BackSide, fog: true, clipping: !!planes,
    uniforms: { ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog), uColor: { value: INK.color }, uG: { value: o.width }, uMin: { value: o.min }, uMax: { value: o.max }, uRes: { value: res } } });
  if (planes) m.clippingPlanes = planes;
  return m;
};

/** inks every opaque mesh under `root` (once). Returns the outlines it created (to hide them: c.visible = false) */
export const inkOutline = (root: THREE.Object3D, o: InkOpts = {}) => {
  const cfg = { width: o.width ?? 0.014, min: o.min ?? 1.4, max: o.max ?? 5 }, mats = new Map<THREE.Plane[] | null, THREE.ShaderMaterial>(), list: THREE.Mesh[] = [], out: THREE.Mesh[] = [];
  const walk = (ob: THREE.Object3D) => { if (ob.userData.noInk || ob.userData.isInk) return;
    const me = ob as THREE.Mesh; if (me.isMesh && !(ob as unknown as { isSprite?: boolean }).isSprite) list.push(me); ob.children.forEach(walk); };
  walk(root);
  for (const me of list) {
    const mt = (Array.isArray(me.material) ? me.material[0] : me.material) as THREE.Material & { isShaderMaterial?: boolean; isMeshBasicMaterial?: boolean };
    if (!mt || mt.transparent || mt.isShaderMaterial || mt.isMeshBasicMaterial || mt.side !== THREE.FrontSide || !me.visible) continue;
    if ((me as unknown as { isSkinnedMesh?: boolean }).isSkinnedMesh || (o.filter && !o.filter(me))) continue;
    inkNormals(me.geometry);
    const pl = mt.clippingPlanes && mt.clippingPlanes.length ? mt.clippingPlanes : null; let m = mats.get(pl); if (!m) { m = inkMat(cfg, pl); mats.set(pl, m); }
    const im = me as unknown as THREE.InstancedMesh;
    const c = im.isInstancedMesh ? (() => { const q = new THREE.InstancedMesh(me.geometry, m!, im.count); q.instanceMatrix = im.instanceMatrix; q.onBeforeRender = (r) => { q.count = im.count; r.getDrawingBufferSize(res); }; return q as THREE.Mesh; })() : new THREE.Mesh(me.geometry, m);
    if (!im.isInstancedMesh) c.onBeforeRender = (r) => { r.getDrawingBufferSize(res); };
    c.userData.isInk = true; c.castShadow = false; c.receiveShadow = false; c.frustumCulled = me.frustumCulled; c.renderOrder = me.renderOrder; me.add(c); out.push(c);
  }
  return out;
};
