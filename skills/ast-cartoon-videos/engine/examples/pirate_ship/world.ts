// Pirate ship example · THE WORLD: sea + three lights + the sloop with a few deck props + ink lines. Metres.
//   const W = mountWorld(scene, gl);   await W.load();            (inside delayRender: skies and textures)
//   every frame:  W.float(F);  …place the camera on the ship…;  const e = W.update(F, cam, { a: "afternoon" });  W.siteLight(W.chars, e);
// W.chars is a group at the deck, scaled to D_SCALE: the characters (in D) go there and pitch and roll with the ship.
import * as THREE from "three";
import { staticFile } from "remotion";
import { Sea } from "../../kit/sea";
import { inkOutline, INK } from "../../kit/ink";
import { texBase, texturesReady } from "../../kit/materials";
import { Ropes, ropeMat, ropeTime } from "../../kit/rope";
import { applySiteLight, type Lamp } from "../../kit/character/paint";
import { mountLights, skyUrls, type Hour, type Lights } from "./lights";
import { buildShip, SLOOP } from "./ship";
import { deckBarrel } from "./props";
import { BARREL, D_SCALE } from "./layout";

export type HourMix = { a: Hour; b?: Hour; k?: number };
export type World = ReturnType<typeof mountWorld>;

export const mountWorld = (scene: THREE.Scene, gl: THREE.WebGLRenderer) => {
  texBase(staticFile("tex/"));
  gl.toneMapping = THREE.NeutralToneMapping;   // Neutral: painted colours come out as painted (ACES dulls and greys them)
  gl.toneMappingExposure = 1.0; gl.localClippingEnabled = true;
  const root = new THREE.Group(), L: Lights = mountLights(scene, gl), sea = new Sea(root);
  const ship = buildShip(SLOOP); root.add(ship.g); ship.sides.forEach((m) => { m.castShadow = false; });   // a grazing sun would cover the whole deck in the hull's shadow

  // deck props (local to the deck: y = 0 is the planking). 3-5 props with character in the foreground of every frame.
  const C = ship.deck;
  const barrel = deckBarrel(); barrel.position.set(BARREL.at[0], 0, BARREL.at[1]); barrel.rotation.y = 0.4; C.add(barrel);
  const small = deckBarrel(0.75, "#b97a38"); small.position.set(3.15, 0, -1.55); small.rotation.y = -2.0; C.add(small);
  const R = new Ropes(); R.coil([2.85, 0, 0.8], 0.42, 7, 0.02); R.coil([-2.2, 0, 1.0], 0.36, 6, 0.018); C.add(R.mesh(ropeMat("#c9a46a")));
  root.traverse((o) => { if ((o as THREE.Mesh).isMesh) (o as THREE.Mesh).receiveShadow = true; });
  // ink line on the set: thick up close, thin far away (kit/ink.ts)
  inkOutline(ship.g, { width: 0.02, min: 3.2, max: 7 });
  scene.add(root);
  // the characters' group: hangs from the deck, 1 unit = 1 D
  const chars = new THREE.Group(); chars.scale.setScalar(D_SCALE); C.add(chars);

  /** foam capsule along the hull, in world x/z (the sea draws churned water there) */
  const hullFoam = () => { const a = new THREE.Vector3(-SLOOP.length / 2, 0, 0).applyMatrix4(ship.g.matrixWorld), b = new THREE.Vector3((SLOOP.length / 2) * 0.92, 0, 0).applyMatrix4(ship.g.matrixWorld);
    return { a: [a.x, a.z] as [number, number], b: [b.x, b.z] as [number, number], r: SLOOP.beam * 0.42 }; };
  const nightOf = (h: HourMix) => (h.a === "night" ? 1 - (h.k ?? 0) : 0) + (h.b === "night" ? (h.k ?? 0) : 0);

  return { root, L, sea, ship, chars, barrel,
    load: async () => { await L.load(skyUrls(staticFile)); await texturesReady(); },
    /** 1) the ship rides the waves at frame F (call it BEFORE placing a camera that is mounted on the ship) */
    float: (F: number) => {
      const t = 3 + F / 30, f = sea.floatHull(0, 0, 0, SLOOP.length, SLOOP.beam, t);
      ship.g.position.set(0, f.y - 0.05, 0); ship.g.rotation.set(f.rx, 0, f.rz, "YXZ"); root.updateMatrixWorld(true);
    },
    /** 2) everything that depends on the camera and the light: shadow frame, sea, sails, lanterns, ink colour. Returns the light mix (e.character for the characters) */
    update: (F: number, cam: THREE.PerspectiveCamera, h: HourMix) => {
      const t = 3 + F / 30, e = L.blend(h.a, h.b ?? h.a, h.k ?? 0), kN = nightOf(h);
      L.light.fit(cam, 26, 14); scene.userData.camera = cam;
      sea.foam = [hullFoam()];
      sea.update(t, cam, { ...e.sea, sun: e.sun, sunCol: e.sunCol });
      ship.update(t, e.sun, e.sunCol, cam); ropeTime.value = t;
      ship.lanterns.forEach((l) => l.light(kN));
      INK.color.set("#24120a").lerp(new THREE.Color("#070b1e"), kN);
      return { ...e, night: kN };
    },
    /** site light on a group of characters (scaled by D_SCALE): colour of the lit and shaded sides, and the 2 nearest lit lanterns, in D */
    siteLight: (group: THREE.Object3D, e: { character: { color: string; ambient: string }; night: number }) => {
      const lamps: Lamp[] = e.night < 0.01 ? [] : ship.lanterns.map((l) => { const p = group.worldToLocal(l.getWorldPosition(new THREE.Vector3()));
        return { pos: [p.x, p.y, p.z] as [number, number, number], color: "#ffb050", strength: 1.2 * e.night, reach: 4 / D_SCALE, d: p.length() }; })
        .sort((a, b) => a.d - b.d).slice(0, 2).map(({ d: _d, ...q }) => q);
      applySiteLight(group, { color: e.character.color, ambient: e.character.ambient, lamps });
    },
  };
};
