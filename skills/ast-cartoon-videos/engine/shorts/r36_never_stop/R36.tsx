// R36 "never stop working" · THE FILM: one room, two card characters, cuts per production-sheet row, word-by-word captions, his voice.
//   npx remotion studio shorts/r36_never_stop/index.ts
import React, { useEffect, useLayoutEffect, useMemo, useState } from "react";
import { AbsoluteFill, Audio, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { buildCharacter, disposeCharacter, type Env } from "../../kit/character/build";
import type { Lamp } from "../../kit/character/paint";
import { mountRoom } from "./room";
import { CAST, phoneAtHero, trayAt, barAt } from "./acting";
import { WORDS, type W } from "./words";
import { camAt, phoneAt, mummyAt, heroModeAt, nightAt, darkAt, dipAt, bubbleAt, WIDTH, HEIGHT, D_SCALE } from "./layout";

export type R36Props = { frames?: number[]; captions?: boolean; audio?: boolean; /** public/ file played under the film: the voice (default) or the finished mix */ audioFile?: string };
/** his phone: the YouTube comments under his own video, scrolling up while he reads */
const COMMENTS: [string, string, string][] = [["Rahul_edits", "Same boring start 😴", "#e2574c"], ["creator.ankit", "Skipped in 3 sec", "#4f7fd6"], ["meera_vlogs", "Get to the point!", "#27ae60"],
  ["techy_boy", "Intro bahut lamba hai", "#9b51e0"], ["priya.k", "Thumbnail se kuch samajh nahi aaya", "#f2994a"], ["vikas_2x", "First 5 sec me hi chhod diya", "#e2574c"], ["ns.shorts", "Pehle result dikhao bhai", "#4f7fd6"]];
function drawPhone(g: CanvasRenderingContext2D, F: number) {
  const W = 330, H = 676; g.fillStyle = "#0f0f12"; g.fillRect(0, 0, W, H);
  g.fillStyle = "#2a2a30"; g.fillRect(0, 0, W, 150); g.fillStyle = "#3a4160"; g.fillRect(14, 14, W - 28, 122); g.fillStyle = "#f3e7d7"; g.beginPath(); g.arc(W / 2, 75, 34, 0, 7); g.fill();
  g.fillStyle = "#fff"; g.font = "700 17px Arial"; g.textBaseline = "middle"; g.fillText("Comments  ·  48", 16, 172);
  const scroll = Math.max(0, (F - 1080) * 0.9); g.save(); g.beginPath(); g.rect(0, 190, W, H - 190); g.clip();
  COMMENTS.forEach(([u, s, c], i) => { const y = 214 + i * 92 - scroll; if (y < 150 || y > H + 40) return;
    g.fillStyle = c; g.beginPath(); g.arc(30, y + 10, 16, 0, 7); g.fill(); g.fillStyle = "#aaaab2"; g.font = "600 14px Arial"; g.fillText("@" + u, 56, y);
    g.fillStyle = "#ffffff"; g.font = "700 18px Arial"; const words = s.split(" "); let line = "", ly = y + 24;
    for (const w of words) { if (g.measureText(line + w).width > W - 76) { g.fillText(line, 56, ly); line = ""; ly += 22; } line += w + " "; } g.fillText(line, 56, ly);
    g.fillStyle = "#77777f"; g.font = "600 13px Arial"; g.fillText("👍 2   👎   Reply", 56, ly + 24); });
  g.restore();
}
const useF = (frames?: number[]) => { const f = useCurrentFrame(); return frames ? frames[Math.min(frames.length - 1, f)] : f; };

const Inner: React.FC<{ frames?: number[] }> = ({ frames }) => {
  const F = useF(frames);
  const { camera, scene, gl, advance, invalidate } = useThree(), cam = camera as THREE.PerspectiveCamera;
  const W = useMemo(() => mountRoom(scene, gl), [scene, gl]);
  const P = useMemo(() => {   // hand props: the phone and mummy's tray with a hot chai
    const phone = new THREE.Group(), body = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.15, 0.012), new THREE.MeshStandardMaterial({ color: "#20232b", roughness: 0.4 }));
    const pc = document.createElement("canvas"); pc.width = 330; pc.height = 676; const pg = pc.getContext("2d")!; const ptex = new THREE.CanvasTexture(pc); ptex.colorSpace = THREE.SRGBColorSpace; ptex.anisotropy = 8;
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(0.066, 0.135), new THREE.MeshBasicMaterial({ map: ptex, toneMapped: false })); glass.position.z = 0.0065; phone.add(body, glass); phone.scale.setScalar(1.7);
    const tray = new THREE.Group(), plate = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.19, 0.02, 28), new THREE.MeshStandardMaterial({ color: "#c9cdd6", metalness: 0.5, roughness: 0.35 }));
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.045, 0.11, 16), new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.4, emissive: new THREE.Color("#3a3a3a") })); cup.position.y = 0.065;
    const tea = new THREE.Mesh(new THREE.CylinderGeometry(0.043, 0.043, 0.004, 16), new THREE.MeshStandardMaterial({ color: "#b8742f" })); tea.position.y = 0.121; tea.scale.setScalar(1.35);
    const steamM = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.75, depthWrite: false });
    const puffs = [0, 1, 2].map(() => { const s = new THREE.Mesh(new THREE.SphereGeometry(0.02, 10, 8), steamM); tray.add(s); return s; });
    tray.add(plate, cup, tea); [phone, tray].forEach((g) => g.traverse((o) => { (o as THREE.Mesh).castShadow = true; })); scene.add(phone, tray);
    // the barbell: a bar with plates that grow 10 → 20 → 30 kg and a "kg" tag above it
    const bar = new THREE.Group(), steel = new THREE.MeshStandardMaterial({ color: "#9aa0aa", metalness: 0.7, roughness: 0.3 }), rubber = new THREE.MeshStandardMaterial({ color: "#23252b", roughness: 0.6 });
    const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 1.15, 12), steel); rod.rotation.z = Math.PI / 2; bar.add(rod);
    const plates = [-1, 1].map((s) => { const p = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 28), rubber); p.rotation.z = Math.PI / 2; p.position.x = s * 0.46; bar.add(p); return p; });
    const kgC = document.createElement("canvas"); kgC.width = 256; kgC.height = 128; const kgG = kgC.getContext("2d")!; const kgT = new THREE.CanvasTexture(kgC); kgT.colorSpace = THREE.SRGBColorSpace;
    const tag = new THREE.Sprite(new THREE.SpriteMaterial({ map: kgT, transparent: true, depthWrite: false, toneMapped: false })); tag.scale.set(0.34, 0.17, 1); tag.position.set(0.5, 0.3, 0); tag.renderOrder = 5; (tag.material as THREE.SpriteMaterial).depthTest = false; bar.add(tag);
    bar.traverse((o) => { (o as THREE.Mesh).castShadow = true; }); scene.add(bar);
    return { phone, tray, puffs, pg, ptex, bar, plates, kgG, kgT, tag };
  }, [scene]);
  const [handle] = useState(() => delayRender("skies and textures", { timeoutInMilliseconds: 240000 }));
  // the first frame of every render tab must be drawn AFTER the skies and environment maps exist: load → re-render (update runs again) → then release
  const [ready, setReady] = useState(false);
  useEffect(() => { (async () => { try { await W.load(); } catch (e) { console.error(e); } setReady(true); })(); }, [W]);
  useEffect(() => { if (!ready) return; advance(performance.now()); requestAnimationFrame(() => { advance(performance.now()); requestAnimationFrame(() => continueRender(handle)); }); }, [ready, handle, advance]);

  const s = camAt(F);
  cam.position.set(...s.pos); cam.up.set(0, 1, 0); cam.lookAt(new THREE.Vector3(...s.target)); cam.fov = s.fov; cam.near = 0.03; cam.far = 2500; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  const e = W.update(F, cam);

  // hand props
  const ph = phoneAt(F), pp = phoneAtHero(F); drawPhone(P.pg, F); P.ptex.needsUpdate = true; P.phone.visible = ph > 0.01 && heroModeAt(F) === "phone";
  P.phone.position.set(pp[0] * D_SCALE, pp[1] * D_SCALE, pp[2] * D_SCALE); { const face = new THREE.Vector3(pp[0] * D_SCALE - 0.35, pp[1] * D_SCALE + 0.3, pp[2] * D_SCALE); P.phone.lookAt(face.lerp(cam.position, 0.7)); }   // tilted so the screen reads over his shoulder
  const tw = mummyAt(F) === "desk" ? trayAt(F) : null; P.tray.visible = !!tw;
  if (tw) { P.tray.position.set(tw[0] * D_SCALE, tw[1] * D_SCALE, tw[2] * D_SCALE); P.puffs.forEach((p, i) => { const t = ((F + i * 13) % 40) / 40; p.position.set(0.02 * Math.sin(F * 0.2 + i), 0.15 + 0.22 * t, 0); p.scale.setScalar(1 + 2 * t); }); }

  // indoors the characters get their own key light from the top, on the camera side (a sky sun or moon from behind would black out the face shade)
  { const inGym = heroModeAt(F) === "squat" || (F >= 1500 && F < 1660), b = barAt(F); P.bar.visible = inGym;
    if (inGym) { const kg = F >= 1601 ? 30 : b.kg, r = kg === 10 ? 0.09 : kg === 20 ? 0.12 : 0.155, th = kg === 10 ? 0.035 : kg === 20 ? 0.055 : 0.08;
      const restAt = F >= 1601 ? [1.0 * 0 + 0.85 * 2, 0.32, 0.95 * 2] : null; const c = restAt ?? b.c;
      P.bar.position.set(c[0] * D_SCALE, (F >= 1601 ? r / D_SCALE : c[1]) * D_SCALE, c[2] * D_SCALE); P.bar.rotation.set(0, b.turn, 0);
      P.plates.forEach((p) => p.scale.set(th, r, r)); const pop = F - [1512, 1541, 1571][kg === 10 ? 0 : kg === 20 ? 1 : 2];
      P.tag.visible = F < 1601; P.tag.scale.set(0.34 * (pop >= 0 && pop < 6 ? 1 + 0.3 * Math.sin((pop / 6) * Math.PI) : 1), 0.17, 1);
      const g2 = P.kgG; g2.clearRect(0, 0, 256, 128); g2.fillStyle = kg === 30 ? "#e62117" : "#FFDD00"; g2.beginPath(); g2.roundRect(8, 14, 240, 100, 26); g2.fill();
      g2.fillStyle = kg === 30 ? "#fff" : "#1d1a22"; g2.font = "900 68px Arial Black, Arial"; g2.textAlign = "center"; g2.textBaseline = "middle"; g2.fillText(`${kg} KG`, 128, 66); P.kgT.needsUpdate = true; } }
  const camD = W.chars.worldToLocal(cam.position.clone()), cd = new THREE.Vector3(...s.pos).sub(new THREE.Vector3(...s.target)).setY(0).normalize();
  const kv = new THREE.Vector3(0.3, 0, 0).add(cd.multiplyScalar(0.55)).setY(0.8).normalize(), key: [number, number, number] = [kv.x, kv.y, kv.z];
  const env: Env = { cam: [camD.x, camD.y, camD.z], light: [key[0], key[1], key[2]], shadow: e.character.shadow, shadowStrength: e.character.shadowStrength, shadowLength: e.character.shadowLength };
  const lamps: Lamp[] = ph > 0.01 ? [{ pos: [pp[0] - 0.1, pp[1] + 0.3, pp[2] + 0.05], color: "#bfe0ff", strength: 4.5 * ph, reach: 2.2 }] : [];
  useLayoutEffect(() => {
    const gs = CAST.map((c) => { const p = c.pose(F); return p ? buildCharacter(p, c.style, env) : null; }).filter((g): g is THREE.Group => !!g);
    gs.forEach((g) => W.chars.add(g)); W.siteLight(W.chars, e, lamps); invalidate();
    return () => gs.forEach((g) => { W.chars.remove(g); disposeCharacter(g); });
  });
  return null;
};

/** captions: up to 3 words of the current line, the word being said in brand yellow */
const CHUNKS: W[][] = (() => { const out: W[][] = []; let cur: W[] = [];
  WORDS.forEach((w, i) => { if (cur.length && (cur.length >= 3 || cur[0].line !== w.line)) { out.push(cur); cur = []; } cur.push(w); if (i === WORDS.length - 1) out.push(cur); }); return out; })();
const Captions: React.FC<{ frames?: number[] }> = ({ frames }) => {
  const F = useF(frames), ch = CHUNKS.find((c, i) => F >= c[0].f0 - 1 && F < (CHUNKS[i + 1]?.[0].f0 ?? c[c.length - 1].f1 + 10) && F < c[c.length - 1].f1 + 12);
  if (!ch) return null;
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 560, pointerEvents: "none" }}>
      <div style={{ maxWidth: 940, textAlign: "center", fontFamily: "Arial Black, Arial, sans-serif", fontSize: 84, lineHeight: 1.12, fontWeight: 900, textTransform: "uppercase" }}>
        {ch.map((w, i) => { const on = F >= w.f0 && F < w.f1 + 2;
          return <span key={i} style={{ color: on ? "#FFDD00" : "#ffffff", WebkitTextStroke: "12px #15110f", paintOrder: "stroke", marginRight: 20, display: "inline-block", transform: `scale(${on ? 1.1 : 1})` }}>{w.t}</span>; })}
      </div>
    </AbsoluteFill>
  );
};
/** blue night grade (walls lit by the warm lamp still read as night), white dips on time jumps, confetti on 100K */
const Grade: React.FC<{ frames?: number[] }> = ({ frames }) => { const F = useF(frames), n = nightAt(F) * (1 - 0.5 * darkAt(F)), d = dipAt(F);
  return <>{n > 0.01 && <AbsoluteFill style={{ background: "#4b5fbf", mixBlendMode: "multiply", opacity: 0.32 * n }} />}{d > 0.01 && <AbsoluteFill style={{ background: "#fff4d6", mixBlendMode: "screen", opacity: d }} />}</>; };
const CONF = Array.from({ length: 70 }, (_, i) => ({ x: (i * 157) % 1080, s: 14 + (i * 7) % 18, v: 18 + (i * 13) % 22, r: (i * 47) % 360, c: ["#FFDD00", "#30E679", "#e62117", "#3f7ee8", "#ffffff"][i % 5], d: (i * 3) % 12 }));
const Confetti: React.FC<{ frames?: number[] }> = ({ frames }) => { const F = useF(frames), t0 = F - 2513; if (t0 < 0) return null; const t = t0 % 60;   // keeps raining through the dance
  return <AbsoluteFill style={{ pointerEvents: "none" }}>{CONF.map((p, i) => { const tt = Math.max(0, t - p.d); return <div key={i} style={{ position: "absolute", left: p.x + 30 * Math.sin(tt * 0.3 + i), top: -60 + tt * p.v + 0.6 * tt * tt, width: p.s, height: p.s * 0.55, background: p.c, transform: `rotate(${p.r + tt * 23}deg)`, borderRadius: 2 }} />; })}</AbsoluteFill>; };
/** line 9: the comments he reads, rising above his head */
const BUBBLES = ["Same boring start 😴", "Skipped in 3 sec", "Get to the point!"];
const Bubbles: React.FC<{ frames?: number[] }> = ({ frames }) => { const F = useF(frames); if (F < 1090 || F >= 1190 || true) return null;   // the comments are on his phone now
  return <AbsoluteFill style={{ pointerEvents: "none" }}>{BUBBLES.map((s, i) => { const l = bubbleAt(F, i); if (l <= 0 || l >= 1) return null; const o = Math.min(1, 5 * l, 5 * (1 - l));
    return <div key={i} style={{ position: "absolute", left: [90, 330, 170][i], top: 470 - 260 * l - i * 20, opacity: o, transform: `scale(${0.8 + 0.2 * Math.min(1, 6 * l)})`, background: "#fff", borderRadius: 40, padding: "18px 30px",
      fontFamily: "Arial, sans-serif", fontWeight: 800, fontSize: 44, color: "#1d1a22", boxShadow: "0 8px 0 rgba(0,0,0,0.25)", border: "5px solid #15110f", display: "flex", alignItems: "center", gap: 16 }}>
      <span style={{ width: 34, height: 34, borderRadius: 17, background: "#e62117", display: "inline-block" }} />{s}</div>; })}</AbsoluteFill>; };
const Tint: React.FC<{ frames?: number[] }> = ({ frames }) => { const F = useF(frames), k = Math.min(1, Math.max(0, (F - 2086) / 12)) * Math.min(1, Math.max(0, (2134 - F) / 12));   // the recap's warm flashback tint fades in and out
  return k > 0.01 ? <AbsoluteFill style={{ background: "#ffcf7a", mixBlendMode: "multiply", opacity: 0.55 * k }} /> : null; };
export const R36: React.FC<R36Props> = ({ frames, captions = true, audio = true, audioFile = "r36/voice.mp3" }) => (
  <AbsoluteFill style={{ backgroundColor: "#f2dfae" }}>
    <ThreeCanvas width={WIDTH} height={HEIGHT} shadows gl={{ antialias: true, stencil: false, powerPreference: "high-performance" }} camera={{ fov: 80, near: 0.03, far: 2500 }}>
      <Inner frames={frames} />
    </ThreeCanvas>
    <Tint frames={frames} />
    <Grade frames={frames} />
    <Confetti frames={frames} />
    <Bubbles frames={frames} />
    <AbsoluteFill style={{ background: "radial-gradient(ellipse 80% 70% at 50% 48%, rgba(0,0,0,0) 62%, rgba(40,20,10,0.26) 100%)", pointerEvents: "none" }} />
    {captions && <Captions frames={frames} />}
    {audio && !frames && <Audio src={staticFile(audioFile)} />}
  </AbsoluteFill>
);
