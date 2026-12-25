// KIT · ROPE: rigging lines in a catenary, flat coils and ratlines. Merged into ONE mesh per material
// (one draw call for the whole rigging). The rope carries the twist of its strands painted in the shader (helix stripes).
//   const R = new Ropes();  R.rope(a, b, { sag: 0.05, r: 0.012 });  R.coil([x, y, z], 0.35, 6, 0.018);  group.add(R.mesh(ropeMat("#c9a46a")))
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

type P3 = [number, number, number] | THREE.Vector3;
const v3 = (p: P3) => (p instanceof THREE.Vector3 ? p.clone() : new THREE.Vector3(...p));

/** points of a rope from a to b that hangs `sag` m in the middle (a parabola, which at this scale looks the same as a catenary) */
export const catenary = (a: P3, b: P3, sag = 0.05, n = 16) => { const A = v3(a), B = v3(b), out: THREE.Vector3[] = [];
  for (let i = 0; i <= n; i++) { const t = i / n; out.push(A.clone().lerp(B, t).add(new THREE.Vector3(0, -4 * sag * t * (1 - t), 0))); } return out; };

/** rope material: helix stripes (strands) over the colour; uv.x = metres along, uv.y = around */
/** shared clock for the sway of the ropes (s): the shot sets ropeTime.value = t every frame */
export const ropeTime = { value: 0 };
/** sway = metres the middle of each rope swings (the ends stay still: attribute aS = sin(πu)) */
export const ropeMat = (color = "#c9a46a", o: { pitch?: number; contrast?: number; rough?: number; sway?: number } = {}) => {
  const m = new THREE.MeshStandardMaterial({ color, roughness: o.rough ?? 0.85 });
  const U = { uPitch: { value: o.pitch ?? 0.03 }, uCon: { value: o.contrast ?? 0.35 }, uSway: { value: o.sway ?? 0 }, uTC: ropeTime };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = "varying vec2 vUvC; attribute float aS; uniform float uSway, uTC;\n" + sh.vertexShader.replace("#include <uv_vertex>", "#include <uv_vertex>\n vUvC = uv;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\n transformed += vec3(sin(uTC * 1.3 + position.y * 0.35 + position.x * 0.2), 0.25 * sin(uTC * 0.9 + position.z), cos(uTC * 1.05 + position.x * 0.3)) * uSway * aS;");
    sh.fragmentShader = "varying vec2 vUvC; uniform float uPitch, uCon;\n" + sh.fragmentShader.replace("#include <map_fragment>", `#include <map_fragment>
      { float h = fract(vUvC.x / uPitch + vUvC.y * 3.0); float cord = smoothstep(0.0, 0.18, h) * smoothstep(1.0, 0.7, h);
        diffuseColor.rgb *= mix(1.0 - uCon, 1.0, cord); }`);
  };
  m.customProgramCacheKey = () => "rope2";
  return m;
};

export class Ropes {
  private geos: THREE.BufferGeometry[] = [];
  /** rope through a list of points (or from a to b with a sag) with radius r */
  line(pts: THREE.Vector3[], r = 0.012, sides = 6) {
    if (pts.length < 2) return this;
    const curve = new THREE.CatmullRomCurve3(pts), L = curve.getLength(), seg = Math.max(2, Math.min(360, Math.ceil(L / 0.25) + pts.length));
    const g = new THREE.TubeGeometry(curve, seg, r, sides, false), uv = g.attributes.uv;
    const aS = new Float32Array(uv.count); for (let i = 0; i < uv.count; i++) { aS[i] = Math.sin(Math.PI * uv.getX(i)); uv.setX(i, uv.getX(i) * L); }
    g.setAttribute("aS", new THREE.BufferAttribute(aS, 1));
    this.geos.push(g); return this;
  }
  rope(a: P3, b: P3, o: { sag?: number; r?: number } = {}) { return this.line(catenary(a, b, o.sag ?? 0.04, 12), o.r ?? 0.012); }
  /** coil: rope wound flat on the floor (centre c, outer radius R, n turns, thickness r) with a loose end coming out */
  coil(c: P3, R = 0.35, n = 6, r = 0.018) {
    const C = v3(c), pts: THREE.Vector3[] = [];
    for (let i = 0; i <= n * 24; i++) { const a = (i / 24) * Math.PI * 2, rr = R - (i / (n * 24)) * (R - 2.4 * r * 1.2) * 0.85;
      pts.push(new THREE.Vector3(C.x + Math.cos(a) * rr, C.y + r + 0.002 * Math.sin(i * 0.7) + (i % 48 < 24 ? 0 : 0.6 * r) * 0.3, C.z + Math.sin(a) * rr)); }
    pts.reverse(); const e = pts[pts.length - 1].clone(); pts.push(e.clone().add(new THREE.Vector3(R * 0.5, 0, R * 0.25)), e.clone().add(new THREE.Vector3(R * 1.05, 0, R * 0.15)));
    return this.line(pts.reverse(), r, 7);
  }
  /** ratlines: rope rungs between two shrouds (every `step` m of height) */
  ratlines(a0: THREE.Vector3, a1: THREE.Vector3, b0: THREE.Vector3, b1: THREE.Vector3, step = 0.42, r = 0.008) {
    const n = Math.floor(a0.distanceTo(a1) / step);
    for (let i = 1; i < n; i++) { const t = i / n; this.rope(a0.clone().lerp(a1, t), b0.clone().lerp(b1, t), { sag: 0.012, r }); }
    return this;
  }
  mesh(mat: THREE.Material, shadow = true) {
    const m = new THREE.Mesh(this.geos.length ? mergeGeometries(this.geos, false) : new THREE.BufferGeometry(), mat);
    m.castShadow = shadow; m.receiveShadow = true; m.userData.noInk = true; this.geos = []; return m;   // no ink line: from afar the ratlines clog up
  }
}
