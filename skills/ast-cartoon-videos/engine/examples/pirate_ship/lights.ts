// Pirate ship example · THE THREE LIGHTS of the set: afternoon, night and dawn, plus the sea colours and what the characters read.
// One set, three lights; a light change in the script is a blend between two of them.
//   const L = mountLights(scene, gl);  await L.load(urls)  (inside delayRender);  every frame:  const e = L.blend("afternoon", "night", k)
//   e.character = { key: { dir, color, strength }, lamps, ... } → what the character system reads (applySiteLight)
// SCALE: characters are measured in D (head width). 1 D = D_SCALE m (layout.ts).
import * as THREE from "three";
import { palette, mountLight, skyBlend, paintedSky, type Light, type SkyBlend, type Preset } from "../../kit/light";
import type { SeaColors } from "../../kit/sea";

export type Hour = "afternoon" | "night" | "dawn";
export type ShipPreset = Preset & { skyTint: string; skyCol: string; groundCol: string; sea: SeaColors; expo: number;
  /** PAINTED sky (kit/light paintedSky: gradient + sun halo + golden clouds) over the HDRI background; the HDRI still gives the environment light. paint 0-1 = how much */
  painted: { top: string; hor: string; paint: number; halo: number };
  /** what the character reads: contact shadow colour, strength and length; colour of the lit side and of the shaded side (applySiteLight) */
  character: { shadow: string; strength: number; length: number; color: string; ambient: string } };

/** HDRI files (Poly Haven, CC0) expected in public/sky/ — scripts/fetch_assets.mjs downloads them */
export const PRESETS: Record<Hour, ShipPreset> = {
  /** CLEAN AFTERNOON: warm white sun at 32°, light fill, clean blue sky, turquoise sea; the sunset is only an ACCENT
   *  (a cream band on the horizon, clouds with a peach belly). No orange veil: the fog is pale blue. Tone mapping: Neutral (world.ts) */
  afternoon: { hdr: "sky/kloppenheim_06_puresky_2k.hdr", light: { sun: [0.646, 0.62, -0.747], strength: 3.5, fill: 1.45, warm: "#fff0d6", soft: 1.6 },
    env: 0.3, bg: 1.0, blur: 0, fog: [140, 1700], fogColor: "#cfe3f2", shadow: "#3a4e9a", satur: 0.14, skyTint: "#ffffff", skyCol: "#dbe6fa", groundCol: "#f3dcbc", expo: 1.0,
    sea: { near: "#0a93ac", far: "#22bcc6", crest: "#5fe6e0", sky: "#3aa4e4", horizon: "#a6e6ea", foam: "#ffffff", stroke: 1, sunGlint: 0.7, fog: "#c4e6ee", fogD: [320, 2200], warm: 0.12 },
    character: { shadow: "#2e3a78", strength: 0.5, length: 1.5, color: "#fff0e0", ambient: "#b4c2e2" }, painted: { top: "#3a8ee4", hor: "#ffe4c2", paint: 1, halo: 0.9 } },
  /** BRIGHT NIGHT: strong blue moon, high blue fill, deep blue sky, blue sea with reflections; the ship reads whole and nothing is black.
   *  The warm light comes from the lanterns (pools of light). Low moon in front, to the left */
  night: { hdr: "sky/rogland_moonlit_night_2k.hdr", light: { sun: [-0.918, 0.42, -0.313], strength: 1.15, fill: 1.0, warm: "#86a2ff", soft: 2.2 },
    env: 0.25, bg: 0.5, blur: 0, fog: [60, 900], fogColor: "#2c4a96", shadow: "#18264a", satur: 0.1, skyTint: "#cfdcff", skyCol: "#4670ea", groundCol: "#263c8c", expo: 1.0,
    sea: { near: "#1450a8", far: "#1f5cb4", crest: "#3f8fe0", sky: "#3566c4", horizon: "#5c8ee0", foam: "#d6e6ff", stroke: 0.9, sunGlint: 1.3, fog: "#3a5eb0", fogD: [160, 1500], warm: 0.3 },
    character: { shadow: "#0a1026", strength: 0.55, length: 1.0, color: "#c6d2f6", ambient: "#7284c0" }, painted: { top: "#14267a", hor: "#4a7ad8", paint: 1, halo: 0 } },
  /** dawn: a low clean cream-pink sun from the LEFT, light blue sky with a pinkish horizon as an accent */
  dawn: { hdr: "sky/spruit_sunrise_2k.hdr", light: { sun: [-0.188, 0.36, 0.976], strength: 3.6, fill: 1.35, warm: "#ffe6cc", soft: 1.8 },
    env: 0.25, bg: 1.0, blur: 0, fog: [120, 1400], fogColor: "#e4ecf6", shadow: "#43529e", satur: 0.3, skyTint: "#ffffff", skyCol: "#dce6fa", groundCol: "#f6e0d0", expo: 1.0,
    sea: { near: "#12a2b4", far: "#3cc8cc", crest: "#7cf0e4", sky: "#62b4ea", horizon: "#c4ecee", foam: "#ffffff", stroke: 1, sunGlint: 0.6, fog: "#dcecf2", fogD: [260, 1800], warm: 0.15 },
    character: { shadow: "#2e335c", strength: 0.5, length: 2.0, color: "#fff0e6", ambient: "#b0bce0" }, painted: { top: "#4f9ae8", hor: "#ffd9cc", paint: 1, halo: 0.8 } },
};

export type PointLamp = { pos: [number, number, number]; color: string; strength: number; reach: number };
/** what the set exposes to the characters every frame */
export type CharacterLight = { key: { dir: [number, number, number]; color: string; strength: number }; lamps: PointLamp[]; shadow: string; shadowStrength: number; shadowLength: number;
  /** for applySiteLight: colour of the lit side and of the shaded side */ color: string; ambient: string };

/** soft radial gradient for halos (sun, lanterns): white in the centre, long tail */
export const haloTex = (() => { let t: THREE.CanvasTexture | null = null; return () => { if (t) return t; const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d")!;
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(0.1, "rgba(255,255,255,0.62)"); gr.addColorStop(0.3, "rgba(255,255,255,0.26)"); gr.addColorStop(0.6, "rgba(255,255,255,0.08)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256); t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; }; })();
const mixC = (a: string, b: string, k: number) => `#${new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString()}`;
const mixN = (a: number, b: number, k: number) => a + (b - a) * k;

export type Lights = { light: Light; sky: SkyBlend | null; /** sun halo (follows scene.userData.camera) */ halo: THREE.Sprite; load: (url: (h: Hour) => string) => Promise<void>;
  blend: (a: Hour, b: Hour, k: number) => { sea: SeaColors; sun: THREE.Vector3; sunCol: THREE.Color; character: CharacterLight; expo: number } };

export const mountLights = (scene: THREE.Scene, gl: THREE.WebGLRenderer): Lights => {
  const P = palette("#efe2c4", "#1fb3bd", "#ffb050"), A0 = PRESETS.afternoon;
  const light = mountLight(scene, gl, P, { ...A0.light, map: 4096, skyCol: A0.skyCol, groundCol: A0.groundCol });
  scene.fog = new THREE.Fog(new THREE.Color(A0.fogColor), A0.fog[0], A0.fog[1]);
  let urlOf: (h: Hour) => string = () => "";
  const PP = palette("#efe2c4", "#1fb3bd", "#ffb050"); PP.skyTop = new THREE.Color(A0.painted.top); PP.horizon = new THREE.Color(A0.painted.hor);
  const paint = paintedSky(scene, PP, light.sunDir, { halo: A0.painted.halo }); paint.renderOrder = -9;
  const pm = paint.material as THREE.ShaderMaterial; pm.transparent = true;
  pm.fragmentShader = pm.fragmentShader.replace("gl_FragColor = vec4(c, 1.0); }", "gl_FragColor = vec4(c, uPaint); }")
    // three-step gradient (horizon → golden cream → light blue → top blue): a direct orange-blue mix came out pinkish grey
    .replace("vec3 c = mix(uH, uA, pow(h, 0.45));", "vec3 cr = mix(vec3(1.0, 0.95, 0.84), uH * 1.1, uNight), az = mix(vec3(0.50, 0.77, 0.99), mix(uH, uA, 0.5), uNight); vec3 c = h < 0.03 ? mix(uH, cr, h / 0.03) : (h < 0.13 ? mix(cr, az, smoothstep(0.03, 0.13, h)) : mix(az, uA, pow((h - 0.13) / 0.87, 0.75)));")
    // clean pink-gold clouds (not bluish grey)
    .replace("vec3(0.62, 0.68, 0.82)", "vec3(0.98, 0.82, 0.72)").replace("vec3(1.05, 1.02, 0.98)", "vec3(1.0, 0.99, 0.96)").replace("uniform float uK;", "uniform float uK; uniform float uPaint; uniform float uNight;")
    // at night: thin dark blue clouds (no pink-gold)
    .replace("c = mix(c, cloud, m * 0.9);", "c = mix(c, mix(cloud, uA * 2.2 + 0.02, uNight), m * 0.9 * (1.0 - 0.45 * uNight));")
    // a tighter, more orange sun halo (the wide one whitened half the sky against the light)
    .replace("vec3(1.0, 0.85, 0.6) * (0.45 * pow(s, 6.0) + 0.9 * pow(s, 48.0))", "vec3(1.0, 0.72, 0.42) * (0.2 * pow(s, 12.0) + 0.55 * pow(s, 120.0))"); pm.uniforms.uPaint = { value: 1 }; pm.uniforms.uNight = { value: 0 }; pm.needsUpdate = true;
  const envs: Partial<Record<Hour, { env: THREE.Texture; az: number }>> = {};
  // sun halo: an additive sprite with no tone mapping or fog
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex(), color: "#ffb060", blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false, transparent: true }));
  halo.renderOrder = -8; halo.frustumCulled = false; scene.add(halo);
  const L: Lights = { light, sky: null, halo,
    load: async (url) => { urlOf = url; const hs = ["afternoon", "night", "dawn"] as Hour[];
      L.sky = await skyBlend(scene, gl, hs.map(url), { envCap: 3 });
      // each hour has its OWN environment light: one PMREM per sky, without the sun disc
      const { RGBELoader } = await import("three/examples/jsm/loaders/RGBELoader.js");
      for (const h of hs) { const t = await new RGBELoader().setDataType(THREE.FloatType).loadAsync(url(h)); const img = t.image as unknown as { data: Float32Array; width: number; height: number };
        let best = -1, bi = 0; for (let i = 0; i < img.width * img.height; i++) { const l = img.data[i * 4] + img.data[i * 4 + 1] + img.data[i * 4 + 2]; if (l > best) { best = l; bi = i; } }
        const d2 = new Float32Array(img.data.length); for (let i = 0; i < d2.length; i++) d2[i] = Math.min(img.data[i], 3);
        const noSun = new THREE.DataTexture(d2, img.width, img.height, THREE.RGBAFormat, THREE.FloatType); noSun.mapping = THREE.EquirectangularReflectionMapping; noSun.flipY = t.flipY; noSun.minFilter = noSun.magFilter = THREE.LinearFilter; noSun.needsUpdate = true;
        const pm = new THREE.PMREMGenerator(gl); envs[h] = { env: pm.fromEquirectangular(noSun).texture, az: (((bi % img.width) + 0.5) / img.width - 0.5) * 2 * Math.PI }; pm.dispose(); noSun.dispose(); t.dispose(); } },
    blend: (a, b, k) => {
      const A = PRESETS[a], B = PRESETS[b];
      const sun = new THREE.Vector3(...A.light.sun).normalize().lerp(new THREE.Vector3(...B.light.sun).normalize(), k).normalize();
      light.move(sun); light.sun.color.set(mixC(A.light.warm, B.light.warm, k)); light.sun.intensity = mixN(A.light.strength, B.light.strength, k);
      light.sky.color.set(mixC(A.skyCol, B.skyCol, k)); light.sky.groundColor.set(mixC(A.groundCol, B.groundCol, k)); light.sky.intensity = mixN(A.light.fill, B.light.fill, k);
      scene.environmentIntensity = mixN(A.env, B.env, k);
      const f = scene.fog as THREE.Fog; f.color.set(mixC(A.fogColor, B.fogColor, k)); f.near = mixN(A.fog[0], B.fog[0], k); f.far = mixN(A.fog[1], B.fog[1], k);
      if (L.sky) {
        L.sky.set({ url: urlOf(a), sunDir: new THREE.Vector3(...A.light.sun), bg: A.bg, tint: new THREE.Color(A.skyTint) },
          { url: urlOf(b), sunDir: new THREE.Vector3(...B.light.sun), bg: B.bg, tint: new THREE.Color(B.skyTint) }, k); }
      { const h = k < 0.5 ? a : b, E = envs[h]; if (E) { scene.environment = E.env; const Ps = PRESETS[h].light.sun; scene.environmentRotation.set(0, E.az - Math.atan2(Ps[2], Ps[0]), 0); } }
      { const cam = scene.userData.camera as THREE.Camera | undefined, hk = mixN(A.painted.halo, B.painted.halo, k), lo = 1 - Math.min(1, Math.max(0, (sun.y - 0.12) / 0.4));
        halo.visible = !!cam && hk > 0.05; if (cam) { halo.position.copy(cam.position).addScaledVector(sun, 700); halo.scale.setScalar(700 * 0.22); }
        (halo.material as THREE.SpriteMaterial).opacity = Math.min(1, 0.3 * hk * (0.5 + 0.5 * lo)); (halo.material as THREE.SpriteMaterial).color.set(mixC(A.light.warm, B.light.warm, k)); }
      PP.skyTop.set(mixC(A.painted.top, B.painted.top, k)); PP.horizon.set(mixC(A.painted.hor, B.painted.hor, k)); pm.uniforms.uK.value = mixN(A.painted.halo, B.painted.halo, k);
      pm.uniforms.uPaint.value = mixN(A.painted.paint, B.painted.paint, k); pm.uniforms.uNight.value = mixN(a === "night" ? 1 : 0, b === "night" ? 1 : 0, k); paint.visible = pm.uniforms.uPaint.value > 0.01;
      const ma = A.sea, mb = B.sea;
      const sea: SeaColors = { near: mixC(ma.near, mb.near, k), far: mixC(ma.far, mb.far, k), crest: mixC(ma.crest, mb.crest, k), sky: mixC(ma.sky, mb.sky, k), horizon: mixC(ma.horizon, mb.horizon, k),
        foam: mixC(ma.foam, mb.foam, k), stroke: mixN(ma.stroke, mb.stroke, k), sunGlint: mixN(ma.sunGlint, mb.sunGlint, k), fog: mixC(ma.fog, mb.fog, k), fogD: [mixN(ma.fogD[0], mb.fogD[0], k), mixN(ma.fogD[1], mb.fogD[1], k)], warm: mixN(ma.warm ?? 0, mb.warm ?? 0, k) };
      const sunCol = light.sun.color.clone();
      const character: CharacterLight = { key: { dir: [sun.x, sun.y, sun.z], color: `#${sunCol.getHexString()}`, strength: light.sun.intensity }, lamps: [],
        shadow: mixC(A.character.shadow, B.character.shadow, k), shadowStrength: mixN(A.character.strength, B.character.strength, k), shadowLength: mixN(A.character.length, B.character.length, k), color: mixC(A.character.color, B.character.color, k), ambient: mixC(A.character.ambient, B.character.ambient, k) };
      return { sea, sun, sunCol, character, expo: mixN(A.expo, B.expo, k) };
    } };
  return L;
};
/** the urls of the three skies (staticFile) for L.load, so the dome knows which is which */
export const skyUrls = (sf: (p: string) => string) => (h: Hour) => sf(PRESETS[h].hdr);
