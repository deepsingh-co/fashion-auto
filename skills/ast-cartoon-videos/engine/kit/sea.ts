// KIT · SEA. Water with swell, reflected sky, a sun or moon path,
// PAINTED wave strokes in the target style (light commas on the crest and dark ones in the trough) over PBR water, and foam with masks
// (a ring around hulls and barrels, bow whisker, wake). Everything in metres, y = 0 = calm sea. Deterministic in time.
//   const sea = new Sea(root);  every frame:  sea.update(t, cam, { sun, sunCol, ...seaColors })
//   sea.height(x, z, t) = the same wave the shader paints (so ships and barrels float)
//   sea.foam = [{ a: [x, z], b: [x, z], r, k }]  (capsules: hull = bow-stern segment with r = half beam; barrel = a = b)
import * as THREE from "three";

export type Wave = { ang: number; len: number; amp: number; phase?: number };
/** long waves (they move the mesh and the ships): a calm groundswell */
export const WAVES: Wave[] = [
  { ang: 0.35, len: 23, amp: 0.2, phase: 0 }, { ang: -0.5, len: 13.5, amp: 0.12, phase: 1.7 }, { ang: 1.2, len: 8.2, amp: 0.07, phase: 4.1 }, { ang: -1.4, len: 5.1, amp: 0.04, phase: 2.4 },
];
export type SeaColors = { near: string; far: string; crest: string; sky: string; horizon: string; foam: string; stroke: number; sunGlint: number; fog: string; fogD: [number, number];
  /** low sun: the sea towards the sun warms up (less turquoise by day) and the painted golden path appears; 0 = none */ warm?: number };
export type Foam = { a: [number, number]; b: [number, number]; r: number; k?: number };
const MAXE = 8, MAXK = 4;

const VERT = /* glsl */ `
uniform float uT; uniform vec4 uWave[4]; uniform vec2 uCam, uDrift;
varying vec3 vW; varying float vDist;
void main(){
  vec3 p = position; p.xz += uCam;
  float fade = 1.0 - smoothstep(120.0, 420.0, length(p.xz - uCam));
  float h = 0.0;
  for (int i = 0; i < 4; i++) { vec4 o = uWave[i]; vec2 d = vec2(cos(o.x), sin(o.x)); float k = 6.2831853 / o.y; h += o.z * sin(k * dot(d, p.xz - uDrift) - sqrt(9.8 * k) * uT + o.w); }
  p.y = h * fade;
  vW = p; vDist = length(p.xz - uCam);
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
}`;
const FRAG = /* glsl */ `
uniform float uT; uniform vec4 uWave[4]; uniform vec3 uSun, uSunCol, uNear, uFar, uCrest, uSky, uHor, uFoam, uFog; uniform float uStroke, uGlint, uWarm; uniform vec2 uFD;
uniform vec4 uE[${MAXE}]; uniform float uEk[${MAXE}]; uniform int uNE;
uniform vec2 uDrift; uniform vec4 uK[${MAXK}]; uniform vec4 uKd[${MAXK}]; uniform int uNK;
varying vec3 vW; varying float vDist;
float hs(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ns(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 4; i++) { v += a * ns(p); p = p * 2.07 + 3.1; a *= 0.5; } return v; }
// foam cells: big patches with round holes (bubbles)
float cells(vec2 p){ vec2 i = floor(p), f = fract(p); float m = 9.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 g = vec2(x, y); vec2 o = vec2(hs(i + g), hs(i + g + 7.3)); m = min(m, length(g + o - f)); } return m; }
float dSeg(vec2 p, vec2 a, vec2 b){ vec2 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0); return length(pa - ba * h); }
void main(){
  vec2 p = vW.xz; vec2 pw = p - uDrift; float fade = 1.0 - smoothstep(120.0, 420.0, vDist);
  // normal: long waves (analytic) + a fine ripple that fades with distance before it aliases
  vec2 g = vec2(0.0);
  for (int i = 0; i < 4; i++) { vec4 o = uWave[i]; vec2 d = vec2(cos(o.x), sin(o.x)); float k = 6.2831853 / o.y; g += o.z * k * d * cos(k * dot(d, pw) - sqrt(9.8 * k) * uT + o.w); }
  g *= fade;
  float rz = 1.0 - smoothstep(25.0, 140.0, vDist);
  for (int i = 0; i < 6; i++) { float fi = float(i); float a = fi * 2.399 + 0.6; vec2 d = vec2(cos(a), sin(a)); float L = 0.55 + fi * 0.42; float k = 6.2831853 / L;
    g += 0.009 * k * d * cos(k * dot(d, pw) - sqrt(9.8 * k) * uT + fi * 1.3) * (0.35 + 0.65 * rz) * L * 0.6; }
  vec3 N = normalize(vec3(-g.x, 1.0, -g.y));
  vec3 V = normalize(cameraPosition - vW);
  float cr = clamp(0.5 + 0.5 * (vW.y / 0.32), 0.0, 1.0);                 // 0 trough, 1 crest
  vec3 base = mix(uNear, uFar, smoothstep(8.0, 260.0, vDist));
  // light passing through the crest (light turquoise towards the sun)
  float tr = pow(max(dot(-V, -uSun) * 0.5 + 0.5, 0.0), 3.0) * cr * fade;
  base = mix(base, uCrest, 0.35 * cr + 0.4 * tr);
  float dif = 0.72 + 0.36 * max(dot(N, uSun), 0.0);
  vec3 c = base * dif;
  // reflected sky (fresnel)
  vec3 R = reflect(-V, N); R.y = abs(R.y);
  vec3 sky = mix(uHor, uSky, pow(clamp(R.y, 0.0, 1.0), 0.55));
  float F = 0.02 + 0.98 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  c = mix(c, sky, clamp(F, 0.0, 0.16));
  // sun or moon path: a narrow glint + a wide glow
  float sd = max(dot(R, uSun), 0.0);
  c += uSunCol * uGlint * (2.2 * pow(sd, 900.0) + 0.16 * pow(sd, 60.0));
  // low sun (uWarm): water facing the sun takes its colour and a golden path of strokes that runs from the sun to the camera
  if (uWarm > 0.0) { vec2 vh = normalize(vW.xz - cameraPosition.xz), sh = normalize(uSun.xz + 1e-5); float az = max(dot(vh, sh), 0.0), low = 1.0 - smoothstep(0.15, 0.6, uSun.y);
    float wm = uWarm * low * smoothstep(0.2, 0.97, az);
    c = mix(c, c * 0.7 + uSunCol * 0.2 + uHor * 0.05, wm * 0.4);
    float path = pow(az, 260.0) * low * uWarm; float glit = smoothstep(0.6, 0.95, cr + 0.35 * fbm(pw * vec2(0.9, 2.6) + uT * 0.15));
    c += uSunCol * uGlint * path * (0.06 + 0.55 * glit + 0.5 * pow(sd, 40.0)); }
  // painted strokes of the target style: light commas on the crest and dark ones in the trough, stretched along the main wave
  // two layers: near (commas of ~3 m) and far (3× bigger, up to 300 m); one in four light commas is a WHITE foam crest
  vec2 d0 = vec2(cos(uWave[0].x), sin(uWave[0].x)), t0 = vec2(-d0.y, d0.x);
  for (int layer = 0; layer < 2; layer++) {
    float sc = layer == 0 ? 1.0 : 0.34;
    float tz = uStroke * (layer == 0 ? 1.0 - smoothstep(25.0, 110.0, vDist) : smoothstep(30.0, 80.0, vDist) * (1.0 - smoothstep(180.0, 420.0, vDist)));
    if (tz <= 0.0) continue;
    vec2 q = vec2(dot(pw, t0) * 0.32, dot(pw, d0) * 1.25) * sc + vec2(fbm(pw * 0.21 * sc) * 2.0, 0.0) + float(layer) * 17.3;
    vec2 ci = floor(q); vec2 cf = fract(q) - 0.5; float rnd = hs(ci);
    vec2 off = vec2(hs(ci + 3.1) - 0.5, hs(ci + 5.7) - 0.5) * 0.45;
    vec2 e = (cf - off) * vec2(1.0, 4.2); e.y += 0.25 * e.x * e.x * 3.0;     // curved comma
    float comma = 1.0 - smoothstep(0.16, 0.24, length(e) + 0.12 * abs(cf.x));
    float lite = comma * step(0.45, rnd) * smoothstep(0.38, 0.62, cr);
    float dark = comma * step(rnd, 0.38) * smoothstep(0.62, 0.36, cr);
    float white = lite * step(0.64, rnd) * (0.6 + 0.4 * sin(uT * 1.3 + rnd * 40.0));   // the crest breaks and fades
    c = mix(c, uCrest * 1.35 + 0.08, lite * 0.85 * tz);
    c = mix(c, uFoam, clamp(white, 0.0, 1.0) * 0.95 * tz);
    c = mix(c, uNear * 0.5, dark * 0.75 * tz);
  }
  // sun (or moon) glints on the water: sparks that switch on and off along the light path
  { vec2 sc3 = floor(pw * 2.2); float on = hs(sc3 + floor(uT * 7.0 + hs(sc3) * 7.0) * 1.37);
    float lane = pow(sd, 18.0) * (1.0 - smoothstep(20.0, 260.0, vDist));
    vec2 fc = fract(pw * 2.2) - 0.5; float pt = 1.0 - smoothstep(0.05, 0.2, length(fc));
    c += uSunCol * uGlint * step(0.93, on) * pt * lane * 2.4; }
  float fo0 = smoothstep(uFD.x, uFD.y, vDist);
  // foam: capsules (hulls, barrel) with a ring, bubbles and wake; more foam on the crest
  float foam = 0.0;
  for (int i = 0; i < ${MAXE}; i++) { if (i >= uNE) break; vec4 e = uE[i]; float r = uEk[i];
    float d = dSeg(p, e.xy, e.zw) - r;
    float ring = (1.0 - smoothstep(0.0, 0.55 + 0.25 * ns(p * 1.7 + uT), d)) * step(-0.4, d);
    foam = max(foam, ring); }
  float cel = cells(pw * 2.3 + vec2(uT * 0.05, 0.0)), cel2 = cells(pw * 6.1 - vec2(0.0, uT * 0.08));
  float tex = smoothstep(0.15, 0.55, cel) * (0.55 + 0.45 * smoothstep(0.1, 0.4, cel2));
  float foamCr = smoothstep(0.8, 1.0, cr) * smoothstep(0.5, 0.7, fbm(pw * 0.9 + uT * 0.1)) * fade * 0.9;
  // WAKES: per hull, bow whisker, the arms of the V that open and fade, a turbulent wake behind the stern; churned water gets lighter
  float wk = 0.0, churn = 0.0;
  float farT = smoothstep(35.0, 140.0, vDist), texW = mix(tex, 0.55 + 0.45 * smoothstep(0.35, 0.65, fbm(pw * 0.35)), farT);
  for (int i = 0; i < ${MAXK}; i++) { if (i >= uNK) break; vec4 k = uK[i], kd = uKd[i];
    float hL = kd.x, hB = kd.y, s = clamp(kd.z / 3.2, 0.0, 1.6), Lw = kd.w; if (s <= 0.01) continue;
    vec2 d = p - k.xy; float u = dot(d, k.zw), av = abs(dot(d, vec2(-k.w, k.z)));
    float du = hL - u; if (du < -0.15 * hL - 1.0 || du > Lw * 4.0 + 2.0 * hL) continue;
    float hw = hB * sqrt(clamp(1.0 - pow(clamp(u / hL, -1.0, 1.0), 2.0), 0.04, 1.0));     // half beam at u (spindle-shaped hull)
    // bow whisker: a band that hugs the bow and widens with speed; a cushion of foam in front of the stem
    float bw = (0.35 + 0.15 * hB) * (0.6 + s) * (0.4 + 0.6 * smoothstep(-0.2 * hL, 0.9 * hL, u));
    float big = (1.0 - smoothstep(0.0, bw, av - hw)) * step(-0.3, av - hw) * smoothstep(-0.4 * hL, 0.6 * hL, u);
    float stem = (1.0 - smoothstep(0.0, 0.5 + 0.13 * hB, length(vec2(max(u - hL, 0.0), av)))) * step(0.85 * hL, u);
    // arms of the V from the bow: they open at ~19° and fade along Lw
    float arm = abs(av - (0.25 * hB + 0.33 * du)), w = 0.2 + 0.045 * du + 0.08 * hB;
    float fA = exp(-du / Lw) * smoothstep(0.15 * hL, 0.6 * hL, du);
    float armF = (1.0 - smoothstep(0.0, w, arm)) * fA * (0.55 + 0.45 * smoothstep(0.3, 0.7, fbm(pw * 0.6 + float(i) * 3.0)));
    // waves of the V (diagonal crests inside the arms), colour only
    float inside = smoothstep(0.0, 0.6 * w, (0.25 * hB + 0.33 * du) - av) * fA;
    // turbulent wake behind the stern
    float us = du - 2.0 * hL, ww = hB * 0.8 + 0.07 * max(us, 0.0);
    float turb = (1.0 - smoothstep(ww * 0.45, ww, av)) * exp(-max(us, 0.0) / (0.9 * Lw)) * smoothstep(-0.5 * hL, 0.0, us);
    // foam in STREAKS along the hull (not in dots): cells stretched along the bow axes, in water coordinates (they drift astern)
    vec2 ql = vec2(dot(pw, k.zw) * 0.28, dot(pw, vec2(-k.w, k.z)) * 1.6);
    float tx = mix(smoothstep(0.1, 0.5, cells(ql)) * (0.55 + 0.45 * smoothstep(0.08, 0.4, cells(ql * 2.6 + 5.0))), 0.55 + 0.45 * smoothstep(0.35, 0.65, fbm(pw * 0.35)), farT);
    wk = max(wk, s * max(max(big * 1.2, stem), max(armF, turb * 0.95)) * tx);
    churn = max(churn, s * max(turb, inside * 0.5)); }
  c = mix(c, uCrest * 1.15 + 0.04, clamp(churn, 0.0, 1.0) * 0.35 * (1.0 - fo0));
  float E = clamp(foam * tex * 1.25 + foamCr * tex + wk * 1.35, 0.0, 1.0);
  c = mix(c, uFoam * (0.75 + 0.35 * max(dot(N, uSun), 0.0)), E);
  // air: far things melt into the sky fog
  float fo = smoothstep(uFD.x, uFD.y, vDist);
  c = mix(c, uFog, fo);
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const lin = (h: string) => new THREE.Color(h);

export class Sea {
  mesh: THREE.Mesh; mat: THREE.ShaderMaterial; foam: Foam[] = [];
  /** flowing water: displacement of the water (m, [x, z]) at time t; waves, foam and strokes go with it (relative motion) */
  drift: ((t: number) => [number, number]) | null = null;
  /** hull wakes: c centre, dir bow direction, L length, B beam, vel m/s relative to the water */
  wakes: { c: [number, number]; dir: [number, number]; L: number; B: number; vel: number }[] = [];
  /** pitch and roll: ×roll on top of what the waves give */
  roll = 1;
  constructor(parent: THREE.Object3D, private waves: Wave[] = WAVES, o: { rings?: number; sides?: number; radius?: number } = {}) {
    // radial mesh centred on the camera: dense near (rings of ~0.25 m) and open up to the horizon
    const A = o.rings ?? 260, S = o.sides ?? 256, R = o.radius ?? 3000, pos: number[] = [], idx: number[] = [];
    const rr = (i: number) => (i === 0 ? 0 : 0.25 * (Math.pow(R / 0.25, i / A)));
    for (let i = 0; i <= A; i++) for (let j = 0; j < S; j++) { const a = (j / S) * Math.PI * 2, r = rr(i); pos.push(Math.cos(a) * r, 0, Math.sin(a) * r); }
    for (let i = 0; i < A; i++) for (let j = 0; j < S; j++) { const a = i * S + j, b = i * S + ((j + 1) % S), c = (i + 1) * S + j, d = (i + 1) * S + ((j + 1) % S); idx.push(a, c, b, b, c, d); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); geo.setIndex(idx);
    const U: Record<string, THREE.IUniform> = {
      uT: { value: 0 }, uCam: { value: new THREE.Vector2() }, uWave: { value: waves.slice(0, 4).map((w) => new THREE.Vector4(w.ang, w.len, w.amp, w.phase ?? 0)) },
      uSun: { value: new THREE.Vector3(0, 1, 0) }, uSunCol: { value: new THREE.Color(1, 1, 1) }, uNear: { value: new THREE.Color() }, uFar: { value: new THREE.Color() }, uCrest: { value: new THREE.Color() },
      uSky: { value: new THREE.Color() }, uHor: { value: new THREE.Color() }, uFoam: { value: new THREE.Color() }, uFog: { value: new THREE.Color() }, uStroke: { value: 1 }, uGlint: { value: 1 }, uWarm: { value: 0 }, uFD: { value: new THREE.Vector2(200, 2000) },
      uE: { value: Array.from({ length: MAXE }, () => new THREE.Vector4()) }, uEk: { value: new Array(MAXE).fill(0) }, uNE: { value: 0 },
      uDrift: { value: new THREE.Vector2() }, uK: { value: Array.from({ length: MAXK }, () => new THREE.Vector4()) }, uKd: { value: Array.from({ length: MAXK }, () => new THREE.Vector4()) }, uNK: { value: 0 },
    };
    this.mat = new THREE.ShaderMaterial({ uniforms: U, vertexShader: VERT, fragmentShader: FRAG, side: THREE.DoubleSide });
    this.mesh = new THREE.Mesh(geo, this.mat); this.mesh.frustumCulled = false; this.mesh.receiveShadow = false; this.mesh.renderOrder = -1;
    parent.add(this.mesh);
  }
  /** the wave at (x, z) at time t (s): the same sum as the shader */
  height(x: number, z: number, t: number) {
    const dr = this.drift ? this.drift(t) : [0, 0]; x -= dr[0]; z -= dr[1];
    let h = 0; for (const o of this.waves.slice(0, 4)) { const k = (Math.PI * 2) / o.len; h += o.amp * Math.sin(k * (Math.cos(o.ang) * x + Math.sin(o.ang) * z) - Math.sqrt(9.8 * k) * t + (o.phase ?? 0)); } return h;
  }
  /** pitch and roll of a hull of length L and beam B centred at (x, z) with heading ry: { y, rx, rz } */
  floatHull(x: number, z: number, ry: number, L: number, B: number, t: number) {
    const c = Math.cos(ry), s = Math.sin(ry), h = (dx: number, dz: number) => this.height(x + c * dx + s * dz, z - s * dx + c * dz, t);
    const bow = h(L / 2, 0), stern = h(-L / 2, 0), stb = h(0, B / 2), port = h(0, -B / 2);
    return { y: (bow + stern + stb + port) / 4, rz: this.roll * Math.atan2(bow - stern, L), rx: -this.roll * Math.atan2(stb - port, B) };
  }
  update(t: number, cam: THREE.Camera, o: SeaColors & { sun: THREE.Vector3; sunCol: THREE.Color | string }) {
    const U = this.mat.uniforms; U.uT.value = t;
    U.uCam.value.set(Math.round(cam.position.x / 4) * 4, Math.round(cam.position.z / 4) * 4);
    U.uSun.value.copy(o.sun).normalize(); (U.uSunCol.value as THREE.Color).set(o.sunCol as THREE.Color);
    (U.uNear.value as THREE.Color).copy(lin(o.near)); (U.uFar.value as THREE.Color).copy(lin(o.far)); (U.uCrest.value as THREE.Color).copy(lin(o.crest));
    (U.uSky.value as THREE.Color).copy(lin(o.sky)); (U.uHor.value as THREE.Color).copy(lin(o.horizon)); (U.uFoam.value as THREE.Color).copy(lin(o.foam)); (U.uFog.value as THREE.Color).copy(lin(o.fog));
    U.uStroke.value = o.stroke; U.uGlint.value = o.sunGlint; U.uWarm.value = o.warm ?? 0; U.uFD.value.set(...o.fogD);
    const dr = this.drift ? this.drift(t) : [0, 0]; U.uDrift.value.set(dr[0], dr[1]);
    const K = this.wakes.slice(0, MAXK); U.uNK.value = K.length;
    K.forEach((k, i) => { (U.uK.value as THREE.Vector4[])[i].set(k.c[0], k.c[1], k.dir[0], k.dir[1]); (U.uKd.value as THREE.Vector4[])[i].set(k.L / 2, k.B / 2, k.vel, Math.max(6, k.L * 1.6)); });
    const E = this.foam.slice(0, MAXE); U.uNE.value = E.length;
    E.forEach((e, i) => { (U.uE.value as THREE.Vector4[])[i].set(e.a[0], e.a[1], e.b[0], e.b[1]); (U.uEk.value as number[])[i] = e.r; });
  }
}
