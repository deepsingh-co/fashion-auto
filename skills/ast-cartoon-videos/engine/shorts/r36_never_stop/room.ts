// R36 · THE ROOM: one small creator's room with five zones (desk, bed, door, window wall, ceiling). Metres.
//   const W = mountRoom(scene, gl); await W.load();   every frame: const e = W.update(F, cam);  W.siteLight(W.chars, e, extraLamps)
// The window shows the kit's real skies (dawn / afternoon / moonlit night = subah / dopahar / raat).
import * as THREE from "three";
import { staticFile } from "remotion";
import { inkOutline, INK } from "../../kit/ink";
import { texBase, texturesReady } from "../../kit/materials";
import { worldMat } from "../../kit/light";
import { paintedWood } from "../../kit/painted_wood";
import { Builder } from "../../kit/builder";
import { applySiteLight, type Lamp } from "../../kit/character/paint";
import { mountLights, skyUrls } from "../../examples/pirate_ship/lights";
import {
  ROOM, WINDOW, DOOR, DESK, LAPTOP, MIC, DUMBBELL, CHAIR, BED, SIDE_TABLE, TOWER, FAN, D_SCALE,
  hourAt, darkAt, counterAt, screenAt, uploadAt, cupDrop, betterPop, bubbleAt, lidShutAt, laptopTurnAt, towerCups, fanAngle, dumbbellSize, betterNoteAt, thumbsCrossAt, alarmRing, micLive, doorOpenAt, camPropAt, outsideAt, sunArcAt, cupFallStart,
} from "./layout";

const MATS = new Map<string, THREE.MeshStandardMaterial>();
const mt = (c: string, shine = 0) => { const k = `${c}|${shine}`; let m = MATS.get(k); if (!m) { m = worldMat(c, { shine }); MATS.set(k, m); } return m; };
const COL = { wall: "#f2dfae", wallBack: "#f6e6b9", trim: "#c98b4e", ceiling: "#fbf3df", desk: "#b87a44", deskLeg: "#5b4a42", chair: "#33363f", bed: "#7a5235",
  sheet: "#4f7fd6", pillow: "#fdf6ea", blanket: "#e8604a", metal: "#4a4f5a", laptop: "#c9ced8", cup: "#fbfaf4", chai: "#b8742f", red: "#e8382c", door: "#c98b4e" };

/** a flat canvas drawing on a lit card (sticky notes, thumbnails, posters) */
const card = (w: number, h: number, draw: (g: CanvasRenderingContext2D, W: number, H: number) => void, px = 256, lit = true) => {
  const c = document.createElement("canvas"); c.width = px; c.height = Math.round((px * h) / w); const g = c.getContext("2d")!; draw(g, c.width, c.height);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  const m = lit ? new THREE.MeshStandardMaterial({ map: t, roughness: 0.9 }) : new THREE.MeshBasicMaterial({ map: t, toneMapped: false });
  const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.userData.noInk = true; me.receiveShadow = true; return me;
};
const note = (text: string[], bg: string, size = 0.2) => card(size, size, (g, W, H) => {
  g.fillStyle = bg; g.fillRect(0, 0, W, H); g.fillStyle = "rgba(0,0,0,0.08)"; g.fillRect(0, 0, W, H * 0.12);
  g.fillStyle = "#1d1a22"; g.textAlign = "center"; g.textBaseline = "middle"; const fs = Math.round(W * (text.length > 1 ? 0.2 : 0.24)); g.font = `900 ${fs}px Arial Black, Arial`;
  text.forEach((s, i) => g.fillText(s, W / 2, H / 2 + (i - (text.length - 1) / 2) * fs * 1.12)); });

/** the laptop screen: subscriber counter, or the SUBSCRIBE + bell screen; redrawn every frame from F */
const SCR = { W: 640, H: 420 };
const drawScreenOnly = (g: CanvasRenderingContext2D, F: number) => {
  const { W, H } = SCR, mode = screenAt(F); g.clearRect(0, 0, W, H);
  if (mode === "off") { g.fillStyle = "#07080c"; g.fillRect(0, 0, W, H); return; }
  if (mode === "record") {   // his webcam view while recording
    g.fillStyle = "#2b3140"; g.fillRect(0, 0, W, H); g.fillStyle = "#3d4558"; g.fillRect(0, H * 0.62, W, H * 0.38);
    g.fillStyle = "#f3e7d7"; g.beginPath(); g.arc(W / 2, H * 0.42, 92, 0, 7); g.fill(); g.fillStyle = "#191314"; g.beginPath(); g.arc(W / 2, H * 0.36, 94, Math.PI * 1.05, Math.PI * 1.95); g.fill();
    g.fillStyle = "#262932"; g.beginPath(); g.ellipse(W / 2, H * 0.95, 150, 110, 0, 0, 7); g.fill(); g.fillStyle = "#1d1a22"; g.beginPath(); g.arc(W / 2 - 30, H * 0.42, 10, 0, 7); g.arc(W / 2 + 30, H * 0.42, 10, 0, 7); g.fill();
    if (Math.floor(F / 12) % 2 === 0) { g.fillStyle = "#e62117"; g.beginPath(); g.arc(46, 42, 16, 0, 7); g.fill(); }
    g.fillStyle = "#fff"; g.font = "900 34px Arial Black, Arial"; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText("REC", 72, 43);
    const s = Math.floor((F - 409) / 30) + 12; g.font = "700 30px Arial"; g.textAlign = "right"; g.fillText(`00:${String(s).padStart(2, "0")}`, W - 30, 43); return; }
  if (mode === "edit") {   // a video editor: preview on top, timeline with clips below, playhead moving
    g.fillStyle = "#1f2230"; g.fillRect(0, 0, W, H); g.fillStyle = "#11131b"; g.fillRect(150, 24, W - 300, 190); g.fillStyle = "#3a4160"; g.fillRect(170, 40, W - 340, 158);
    g.fillStyle = "#f3e7d7"; g.beginPath(); g.arc(W / 2, 112, 46, 0, 7); g.fill();
    g.fillStyle = "#9aa3bf"; g.font = "700 20px Arial"; g.textAlign = "left"; g.textBaseline = "middle"; ["V1", "A1", "M"].forEach((l, i) => g.fillText(l, 12, 262 + i * 50));
    const tr = [[["#4f7fd6", 50, 160], ["#7c5cd6", 215, 120], ["#4f7fd6", 340, 190], ["#d6a24f", 535, 90]], [["#27ae60", 50, 400], ["#27ae60", 455, 170]], [["#e2574c", 50, 575]]] as [string, number, number][][];
    tr.forEach((row, i) => row.forEach(([c, x, w]) => { g.fillStyle = c; g.beginPath(); g.roundRect(x, 245 + i * 50, w - 6, 36, 6); g.fill(); }));
    const px = 60 + ((F - 446) / 15) * 520; g.fillStyle = "#ff3b30"; g.fillRect(px, 228, 4, 170); g.beginPath(); g.moveTo(px - 10, 224); g.lineTo(px + 14, 224); g.lineTo(px + 2, 238); g.fill();
    g.fillStyle = "#fff"; g.font = "800 24px Arial"; g.fillText("EDITING  ·  final_v3.mp4", 20, H - 16); return; }
  if (mode === "upload") { const u = uploadAt(F); g.fillStyle = "#ffffff"; g.fillRect(0, 0, W, H); g.fillStyle = "#1d1a22"; g.font = "900 54px Arial Black, Arial"; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(u >= 1 ? "UPLOADED!" : "UPLOADING...", W / 2, H * 0.36); g.fillStyle = "#e4e6ea"; g.beginPath(); g.roundRect(70, H * 0.55, W - 140, 46, 23); g.fill();
    g.fillStyle = u >= 1 ? "#18a957" : "#e62117"; g.beginPath(); g.roundRect(70, H * 0.55, Math.max(46, (W - 140) * u), 46, 23); g.fill(); g.fillStyle = "#555"; g.font = "700 34px Arial"; g.fillText(`${Math.round(u * 100)}%`, W / 2, H * 0.78); return; }
  if (mode === "subscribe") {
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, W, H);
    const pulse = 1 + 0.05 * Math.sin(F * 0.5); g.save(); g.translate(W * 0.42, H * 0.52); g.scale(pulse, pulse);
    g.fillStyle = "#e62117"; const bw = 380, bh = 120; g.beginPath(); g.roundRect(-bw / 2, -bh / 2, bw, bh, 22); g.fill();
    // the word is measured and sized to sit inside the button with a margin
    g.fillStyle = "#fff"; let fs = 60; g.font = `900 ${fs}px Arial Black, Arial`; const tw = g.measureText("SUBSCRIBE").width; if (tw > bw - 56) { fs *= (bw - 56) / tw; g.font = `900 ${fs}px Arial Black, Arial`; }
    g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("SUBSCRIBE", 0, 3); g.restore();
    // bell
    g.save(); g.translate(W * 0.86, H * 0.5); g.rotate(0.25 * Math.sin(F * 0.9)); g.fillStyle = "#1d1a22";
    g.beginPath(); g.moveTo(-40, 30); g.quadraticCurveTo(-38, -46, 0, -50); g.quadraticCurveTo(38, -46, 40, 30); g.lineTo(52, 42); g.lineTo(-52, 42); g.closePath(); g.fill();
    g.beginPath(); g.arc(0, 54, 12, 0, 7); g.fill(); g.restore();
    g.fillStyle = "#555"; g.font = "700 30px Arial"; g.textAlign = "center"; g.fillText("SUBSCRIBERS  99,999", W / 2, H * 0.88); return;
  }
  // the creator DASHBOARD (Studio-style): side menu, "Channel dashboard", analytics card; the subscriber count is highlighted
  const n = counterAt(F), flash = F >= 2095 && F < 2125;
  g.fillStyle = flash ? "#fff4dc" : "#f9f9fb"; g.fillRect(0, 0, W, H);
  g.fillStyle = "#ffffff"; g.fillRect(0, 0, W, 48); g.fillStyle = "#e62117"; g.beginPath(); g.roundRect(14, 12, 36, 24, 6); g.fill(); g.fillStyle = "#fff"; g.beginPath(); g.moveTo(27, 18); g.lineTo(27, 30); g.lineTo(37, 24); g.fill();
  g.fillStyle = "#1d1a22"; g.font = "800 22px Arial"; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText("Studio", 58, 25);
  g.fillStyle = "#ffffff"; g.fillRect(0, 48, 112, H - 48); g.fillStyle = "#dfe1e6"; g.fillRect(112, 48, 2, H - 48);
  ["Dashboard", "Content", "Analytics", "Comments", "Earn"].forEach((s, i) => { if (i === 0) { g.fillStyle = "#ececf1"; g.fillRect(0, 62, 112, 36); } g.fillStyle = i === 0 ? "#1d1a22" : "#7a7f8c"; g.font = `${i === 0 ? 800 : 600} 16px Arial`; g.fillText(s, 14, 80 + i * 44); });
  g.fillStyle = "#1d1a22"; g.font = "800 26px Arial"; g.fillText("Channel dashboard", 134, 80);
  g.fillStyle = "#ffffff"; g.strokeStyle = "#dfe1e6"; g.lineWidth = 2; g.beginPath(); g.roundRect(132, 104, W - 150, H - 120, 12); g.fill(); g.stroke();
  g.fillStyle = "#1d1a22"; g.font = "800 20px Arial"; g.fillText("Channel analytics", 150, 132); g.fillStyle = "#7a7f8c"; g.font = "600 16px Arial"; g.fillText("Current subscribers", 150, 162);
  const txt = n >= 100000 ? "100,000" : n.toLocaleString("en-US"); g.font = `900 ${txt.length > 5 ? 96 : 112}px Arial Black, Arial`; const tw = g.measureText(txt).width;
  const pul = 0.5 + 0.5 * Math.sin(F * 0.35); g.fillStyle = n >= 100000 ? "rgba(48,230,121,0.55)" : `rgba(255,221,0,${0.55 + 0.25 * pul})`; g.beginPath(); g.roundRect(140, 172, tw + 40, 120, 14); g.fill();
  g.strokeStyle = n >= 100000 ? "#18a957" : "#e6b800"; g.lineWidth = 5 + 3 * pul; g.beginPath(); g.roundRect(140, 172, tw + 40, 120, 14); g.stroke();
  g.fillStyle = n >= 100000 ? "#0d7a3c" : "#1d1a22"; g.fillText(txt, 160, 234);
  if (n < 100000 && Math.floor(F / 15) % 2 === 0) { g.fillStyle = "#1d1a22"; g.fillRect(166 + tw, 190, 6, 86); }
  const ax = 200 + tw, ay = 232; g.fillStyle = "#e62117"; g.beginPath(); g.moveTo(ax + 6, ay); g.lineTo(ax + 46, ay - 26); g.lineTo(ax + 46, ay - 10); g.lineTo(ax + 90, ay - 10); g.lineTo(ax + 90, ay + 10); g.lineTo(ax + 46, ay + 10); g.lineTo(ax + 46, ay + 26); g.closePath(); g.fill();
  g.fillStyle = "#7a7f8c"; g.font = "600 16px Arial"; g.fillText("Summary · last 28 days", 150, 318);
  const up = Math.min(1, Math.log10(Math.max(1, n / 312)) / Math.log10(320)); g.strokeStyle = n > 312 ? "#18a957" : "#9aa0aa"; g.lineWidth = 6; g.lineCap = "round"; g.beginPath();
  for (let i = 0; i <= 20; i++) { const x = 150 + (i / 20) * (W - 190), y = H - 34 - (n > 312 ? Math.pow(i / 20, 2.2) * 50 * up : 3 * Math.sin(i)); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke();
};

/** screen changes never jump: for 10 frames after a change the new screen slides in from the right and pushes the old one (frozen) off to the left */
const SLIDE = 10, bufA = document.createElement("canvas"), bufB = document.createElement("canvas"); bufA.width = bufB.width = SCR.W; bufA.height = bufB.height = SCR.H;
const drawScreen = (g: CanvasRenderingContext2D, F: number) => {
  let b = -1; for (let k = 0; k < SLIDE; k++) if (screenAt(F - k - 1) !== screenAt(F - k)) { b = F - k; break; }
  if (b < 0 || screenAt(F) === "off" || screenAt(b - 1) === "off") { drawScreenOnly(g, F); return; }
  const u = (F - b + 1) / SLIDE, e = u < 0.5 ? 4 * u ** 3 : 1 - Math.pow(-2 * u + 2, 3) / 2;
  drawScreenOnly(bufA.getContext("2d")!, b - 1); drawScreenOnly(bufB.getContext("2d")!, F);
  g.clearRect(0, 0, SCR.W, SCR.H); g.drawImage(bufA, -e * SCR.W, 0); g.drawImage(bufB, (1 - e) * SCR.W, 0);
};

export const mountRoom = (scene: THREE.Scene, gl: THREE.WebGLRenderer) => {
  texBase(staticFile("tex/"));
  gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = 1.0;
  const root = new THREE.Group(), L = mountLights(scene, gl);
  const inner = new THREE.HemisphereLight("#fff3dc", "#8a6a4a", 0.9); scene.add(inner);          // light bounced around the room
  const lamp = new THREE.PointLight("#ffb860", 0, 4.5, 1.6); lamp.position.set(2.15, 1.25, -1.6); scene.add(lamp);   // desk lamp at night
  const glow = new THREE.PointLight("#bcd4ff", 0, 2.2, 1.8); scene.add(glow);                     // laptop / phone glow

  // ---------- shell: floor, walls with a window and a door, ceiling ----------
  const S = new Builder(), wallM = mt(COL.wall), backM = mt(COL.wallBack), trimM = mt(COL.trim, 0.3), ceilM = mt(COL.ceiling);
  const { x0, x1, z0, z1, h } = ROOM, T = 0.12;
  // back wall around the window
  S.box(WINDOW.x0 - x0, h, T, backM, (x0 + WINDOW.x0) / 2, h / 2, z0 - T / 2, 0);
  S.box(x1 - WINDOW.x1, h, T, backM, (WINDOW.x1 + x1) / 2, h / 2, z0 - T / 2, 0);
  S.box(WINDOW.x1 - WINDOW.x0, WINDOW.y0, T, backM, (WINDOW.x0 + WINDOW.x1) / 2, WINDOW.y0 / 2, z0 - T / 2, 0);
  S.box(WINDOW.x1 - WINDOW.x0, h - WINDOW.y1, T, backM, (WINDOW.x0 + WINDOW.x1) / 2, (WINDOW.y1 + h) / 2, z0 - T / 2, 0);
  // left wall around the door
  S.box(T, h, DOOR.z0 - z0, wallM, x0 - T / 2, h / 2, (z0 + DOOR.z0) / 2, 0);
  S.box(T, h, z1 - DOOR.z1, wallM, x0 - T / 2, h / 2, (DOOR.z1 + z1) / 2, 0);
  S.box(T, h - DOOR.h, DOOR.z1 - DOOR.z0, wallM, x0 - T / 2, (DOOR.h + h) / 2, (DOOR.z0 + DOOR.z1) / 2, 0);
  S.box(T, h, z1 - z0, wallM, x1 + T / 2, h / 2, (z0 + z1) / 2, 0);                                   // right wall
  S.box(x1 - x0 + 2 * T, h, T, wallM, 0, h / 2, z1 + T / 2, 0);                                     // front wall (the room is closed on all four sides)
  S.box(x1 - x0 + 2 * T, T, z1 - z0, ceilM, 0, h + T / 2, (z0 + z1) / 2, 0);                         // ceiling
  // window frame, sill, cross bars; door frame; skirting
  const wf = 0.06, wx = (WINDOW.x0 + WINDOW.x1) / 2, wy = (WINDOW.y0 + WINDOW.y1) / 2, ww = WINDOW.x1 - WINDOW.x0, wh = WINDOW.y1 - WINDOW.y0;
  S.box(ww + 2 * wf, wf, 0.16, trimM, wx, WINDOW.y1 + wf / 2, z0, 0.01); S.box(ww + 0.2, 0.05, 0.22, trimM, wx, WINDOW.y0 - 0.025, z0 + 0.04, 0.01);
  S.box(wf, wh, 0.16, trimM, WINDOW.x0 - wf / 2, wy, z0, 0.01); S.box(wf, wh, 0.16, trimM, WINDOW.x1 + wf / 2, wy, z0, 0.01);
  S.box(ww, 0.035, 0.05, trimM, wx, WINDOW.y1 - 0.2, z0 - 0.03, 0);
  S.box(0.12, DOOR.h + 0.06, 0.06, trimM, x0 + 0.02, (DOOR.h + 0.06) / 2, DOOR.z0 - 0.03, 0.01); S.box(0.12, DOOR.h + 0.06, 0.06, trimM, x0 + 0.02, (DOOR.h + 0.06) / 2, DOOR.z1 + 0.03, 0.01);
  S.box(0.12, 0.06, DOOR.z1 - DOOR.z0 + 0.12, trimM, x0 + 0.02, DOOR.h + 0.03, (DOOR.z0 + DOOR.z1) / 2, 0.01);
  S.box(x1 - x0, 0.09, 0.02, trimM, 0, 0.045, z0 + 0.01, 0); S.box(0.02, 0.09, z1 - z0, trimM, x1 - 0.01, 0.045, (z0 + z1) / 2, 0);
  // curtains
  // pelmet above the window: cream and gold blocks (like his photo)
  for (let i = 0, xs = WINDOW.x0 - 0.55, n = 10; i < n; i++) { const w = (ww + 1.1) / n; S.box(w - 0.01, i % 2 ? 0.2 : 0.26, 0.1, mt(i % 2 ? "#c99a3e" : "#f3ead3", 0.2), xs + w * (i + 0.5), 2.27 - (i % 2 ? 0.03 : 0), z0 + 0.1, 0.02); }
  S.box(ww + 1.14, 0.05, 0.14, mt("#8a6526", 0.3), wx, 2.14, z0 + 0.1, 0.01);
  const shell = S.done(false); shell.traverse((o) => { o.castShadow = false; }); root.add(shell);
  // pleated drapes, tied back with a cord: gold outer layer + cream sheer behind (TubeGeometry along each fold)
  const drapes = new Builder(), gold = mt("#c99a3e", 0.25), goldD = mt("#a77a2a", 0.25), cream = mt("#f3ead3", 0.15);
  const tube = (pts: number[][], r: number, n: number) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(p[0], p[1], p[2]))), n, r, 6, false);
  for (const [edge, dir] of [[WINDOW.x0 - 0.45, 1], [WINDOW.x1 + 0.45, -1]] as [number, number][]) {
    for (let j = 0; j < 9; j++) { const u = j / 8, wave = 0.025 * Math.sin(j * 2.1);
      drapes.put(tube([[edge + dir * u * 0.58, 2.12, z0 + 0.13 + wave], [edge + dir * (0.04 + u * 0.3), 1.65, z0 + 0.14 + wave], [edge + dir * (0.03 + u * 0.13), 1.15, z0 + 0.16], [edge + dir * (0.03 + u * 0.24), 0.6, z0 + 0.15 + wave], [edge + dir * (0.02 + u * 0.38), 0.04, z0 + 0.13 + wave]], 0.034, 24), j % 2 ? goldD : gold); }
    for (let j = 0; j < 6; j++) { const u = j / 5; drapes.put(tube([[edge + dir * (0.5 + u * 0.12), 2.1, z0 + 0.06], [edge + dir * (0.45 + u * 0.1), 1.1, z0 + 0.07], [edge + dir * (0.48 + u * 0.12), 0.05, z0 + 0.06]], 0.025, 12), cream); }
    drapes.at([edge + dir * 0.1, 1.15, z0 + 0.2], [0, 0, 0], 1, () => { drapes.ball(0.045, mt("#6e2a1e", 0.3), 0, 0, 0, [1.6, 0.8, 0.8]); drapes.cyl(0.012, 0.2, mt("#6e2a1e", 0.3), 0, -0.13, 0); drapes.ball(0.03, mt("#6e2a1e", 0.3), 0, -0.25, 0, [1, 1.4, 1]); }); }
  root.add(drapes.done(true));
  // ---------- outside: lawn, roof, trees, mountains, sun and moon (seen when the camera flies out of the window) ----------
  const out = new THREE.Group(); root.add(out);
  const lawn = new THREE.Mesh(new THREE.PlaneGeometry(500, 500), mt("#7cc35b")); lawn.rotation.x = -Math.PI / 2; lawn.position.y = -0.02; lawn.receiveShadow = true; lawn.userData.noInk = true; out.add(lawn);
  const pathM = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 9), mt("#d9c7a2")); pathM.rotation.x = -Math.PI / 2; pathM.position.set(1.0, -0.01, z0 - 4.8); pathM.userData.noInk = true; out.add(pathM);
  const roof = new Builder(), rise = 1.4, half = (z1 - z0) / 2 + 0.35, ang = Math.atan2(rise, half), len = Math.hypot(rise, half), zc = (z0 + z1) / 2, roofM = mt("#b5452f", 0.2);
  roof.box(x1 - x0 + 0.7, 0.14, len, roofM, 0, h + 0.12 + rise / 2, zc - half / 2, 0.02, [-ang, 0, 0]); roof.box(x1 - x0 + 0.7, 0.14, len, roofM, 0, h + 0.12 + rise / 2, zc + half / 2, 0.02, [ang, 0, 0]);
  const gable = new THREE.Shape([new THREE.Vector2(-half, 0), new THREE.Vector2(half, 0), new THREE.Vector2(0, rise)]);
  for (const gx of [x0 - 0.12, x1 + 0.12]) roof.at([gx, h + 0.06, zc], [0, Math.PI / 2, 0], 1, () => { roof.put(new THREE.ShapeGeometry(gable), mt("#efd9a4"), [0, 0, 0]); });
  roof.box(x1 - x0 + 0.2, 0.25, 0.12, mt("#e9d3a0"), 0, 0.12, z0 - 0.18, 0.01); out.add(roof.done(true));
  const trees = new Builder(), trunk = mt("#7a5235", 0.1), leaves = [mt("#3f9a4a"), mt("#5bb04f"), mt("#2f7f40")];
  const TREES: [number, number, number][] = [[-6, -6, 1.1], [-9, -12, 1.4], [5, -7, 1.0], [8, -13, 1.5], [-3, -16, 1.3], [12, -4, 1.2], [-12, -3, 1.3], [-8, 7, 1.5], [7, 9, 1.4], [-14, 12, 1.8], [15, 14, 1.7], [2, 16, 1.6], [-4, 22, 2.0], [10, 24, 2.0], [-18, 24, 2.2], [20, 4, 1.6]];
  TREES.forEach(([x, z, s], i) => { trees.cyl(0.14 * s, 1.6 * s, trunk, x, 0.8 * s, z, [0, 0, 0], 8, 0.1 * s);
    trees.put(new THREE.IcosahedronGeometry(1.0 * s, 0), leaves[i % 3], [x, 2.1 * s, z], [i, i * 2, 0]); trees.put(new THREE.IcosahedronGeometry(0.75 * s, 0), leaves[(i + 1) % 3], [x + 0.5 * s, 2.7 * s, z - 0.2 * s], [i * 3, 0, i]); trees.put(new THREE.IcosahedronGeometry(0.6 * s, 0), leaves[(i + 2) % 3], [x - 0.45 * s, 2.9 * s, z + 0.3 * s], [0, i, i * 2]); });
  out.add(trees.done(true));
  const mts = new Builder(), mcol = [mt("#6f8fae"), mt("#7f9db7"), mt("#5d7f8f")], snow = mt("#f7fbff");
  const MTS: [number, number, number, number][] = [[-60, 90, 38, 48], [0, 120, 55, 60], [55, 95, 34, 44], [110, 70, 30, 36], [-115, 60, 32, 40], [30, 150, 50, 58], [-40, 150, 45, 52], [80, -90, 36, 44], [-70, -100, 40, 50], [0, -130, 50, 58]];
  MTS.forEach(([x, z, h2, r], i) => { mts.put(new THREE.ConeGeometry(r, h2, 7), mcol[i % 3], [x, h2 / 2 - 1, z], [0, i, 0]); if (h2 > 40) mts.put(new THREE.ConeGeometry(r * 0.28, h2 * 0.28, 7), snow, [x, h2 - 1 - h2 * 0.14 + 0.3, z], [0, i, 0]); });
  out.add(mts.done(false));
  const disc = (core: string, glow: string) => { const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d")!; const gr = g.createRadialGradient(128, 128, 30, 128, 128, 128);
    gr.addColorStop(0, glow); gr.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = gr; g.fillRect(0, 0, 256, 256); g.fillStyle = core; g.beginPath(); g.arc(128, 128, 46, 0, 7); g.fill();
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, fog: false, toneMapped: false })); s.renderOrder = -5; return s; };
  const sun = disc("#fff3b0", "rgba(255,190,80,0.85)"), moon = disc("#f2f4ff", "rgba(170,190,255,0.55)"); sun.scale.setScalar(26); moon.scale.setScalar(16); out.add(sun, moon);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0), paintedWood({ base: "#d6a267", width: 0.18, metres: 1.6 }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, (z0 + z1) / 2); floor.receiveShadow = true; floor.userData.noInk = true; root.add(floor);
  // open door leaf
  const doorLeaf = new THREE.Mesh(new THREE.BoxGeometry(0.05, DOOR.h - 0.02, DOOR.z1 - DOOR.z0 - 0.02), mt(COL.door, 0.2));
  doorLeaf.geometry.translate(0, 0, (DOOR.z1 - DOOR.z0) / 2); const hinge = new THREE.Group(); hinge.position.set(x0 + 0.03, DOOR.h / 2, DOOR.z0 + 0.01); hinge.rotation.y = 0; hinge.add(doorLeaf); root.add(hinge);

  const hall = new THREE.Mesh(new THREE.PlaneGeometry(3, 2.6), new THREE.MeshBasicMaterial({ color: "#d9a86a", toneMapped: false })); hall.rotation.y = Math.PI / 2; hall.position.set(x0 - 1.3, 1.3, (DOOR.z0 + DOOR.z1) / 2); hall.userData.noInk = true; root.add(hall);
  // ---------- furniture ----------
  const F_ = new Builder(), wood = paintedWood({ base: COL.desk, width: 0.15, metres: 1.2 }), leg = mt(COL.deskLeg, 0.3);
  F_.box(DESK.x1 - DESK.x0, 0.045, DESK.z1 - DESK.z0, wood, (DESK.x0 + DESK.x1) / 2, DESK.top - 0.0225, (DESK.z0 + DESK.z1) / 2, 0.012);
  for (const lx of [DESK.x0 + 0.05, DESK.x1 - 0.05]) for (const lz of [DESK.z0 + 0.05, DESK.z1 - 0.05]) F_.box(0.045, DESK.top - 0.045, 0.045, leg, lx, (DESK.top - 0.045) / 2, lz, 0.01);
  // chair (back on the hero's -x side)
  const ch = mt(COL.chair, 0.35); F_.box(0.46, 0.06, 0.46, ch, CHAIR.x, CHAIR.seat - 0.03, CHAIR.z, 0.03); F_.box(0.06, 0.5, 0.42, ch, CHAIR.x - 0.24, CHAIR.seat + 0.27, CHAIR.z, 0.03);
  F_.cyl(0.03, CHAIR.seat - 0.1, mt(COL.metal, 0.6), CHAIR.x, (CHAIR.seat - 0.1) / 2 + 0.05, CHAIR.z); F_.box(0.5, 0.04, 0.06, mt(COL.metal, 0.6), CHAIR.x, 0.05, CHAIR.z, 0.01); F_.box(0.06, 0.04, 0.5, mt(COL.metal, 0.6), CHAIR.x, 0.05, CHAIR.z, 0.01);
  // bed with pillow and blanket; side table
  F_.box(BED.x1 - BED.x0, 0.3, BED.z1 - BED.z0, mt(COL.bed, 0.2), (BED.x0 + BED.x1) / 2, 0.15, (BED.z0 + BED.z1) / 2, 0.03);
  F_.box(BED.x1 - BED.x0 - 0.04, 0.16, BED.z1 - BED.z0 - 0.04, mt(COL.sheet), (BED.x0 + BED.x1) / 2, 0.38, (BED.z0 + BED.z1) / 2, 0.06);
  F_.box(0.55, 0.12, 0.34, mt(COL.pillow), (BED.x0 + BED.x1) / 2, 0.5, BED.z0 + 0.25, 0.06);
  F_.box(BED.x1 - BED.x0 + 0.02, 0.06, 0.9, mt(COL.blanket), (BED.x0 + BED.x1) / 2, 0.48, BED.z1 - 0.5, 0.03, [0.06, 0, 0.04]);
  F_.box(BED.x1 - BED.x0, 0.75, 0.08, mt(COL.bed, 0.2), (BED.x0 + BED.x1) / 2, 0.375, BED.z0 + 0.02, 0.02);
  F_.box(0.4, SIDE_TABLE.h, 0.4, wood, SIDE_TABLE.x, SIDE_TABLE.h / 2, SIDE_TABLE.z, 0.02);
  // mic on a desk stand
  // the CAMERA on a small desk tripod, lens towards him (-x)
  const TP = new Builder(), blk = mt("#1f2126", 0.45), grey = mt("#5c6068", 0.6), rub = mt("#111215", 0.1), Yv = new THREE.Vector3(0, 1, 0);
  const rodAB = (a: number[], b: number[], r: number, m: THREE.Material) => { const A = new THREE.Vector3(a[0], a[1], a[2]), B = new THREE.Vector3(b[0], b[1], b[2]), d = B.clone().sub(A), L = d.length();
    const e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion().setFromUnitVectors(Yv, d.normalize())); const c = A.clone().add(B).multiplyScalar(0.5); TP.put(new THREE.CylinderGeometry(r, r, L, 10), m, [c.x, c.y, c.z], [e.x, e.y, e.z]); };
  for (let i = 0; i < 3; i++) { const a = Math.PI / 2 + (i * 2 * Math.PI) / 3, ca = Math.cos(a), sa = Math.sin(a), top = [0.022 * ca, 0.235, 0.022 * sa], mid = [0.07 * ca, 0.125, 0.07 * sa], foot = [0.125 * ca, 0.008, 0.125 * sa];
    rodAB(top, mid, 0.008, blk); rodAB(mid, foot, 0.0055, blk); TP.cyl(0.011, 0.014, grey, mid[0], mid[1], mid[2]); TP.ball(0.009, rub, foot[0], foot[1], foot[2]);   // upper + lower section, leg lock, rubber foot
    rodAB([0.045 * ca, 0.062, 0.045 * sa], [0, 0.075, 0], 0.0035, grey); }                                                                                             // spreader to the centre column
  TP.cyl(0.026, 0.02, grey, 0, 0.24, 0, [0, 0, 0], 16); TP.cyl(0.0085, 0.2, grey, 0, 0.17, 0); TP.cyl(0.01, 0.012, blk, 0, 0.075, 0);                               // top casting, centre column, column lock
  TP.box(0.055, 0.045, 0.05, blk, 0, 0.275, 0, 0.008); TP.box(0.07, 0.012, 0.06, grey, 0, 0.302, 0, 0.003);                                                          // fluid head + quick-release plate
  rodAB([0.02, 0.28, 0.02], [0.15, 0.24, 0.07], 0.006, blk); TP.cyl(0.009, 0.04, rub, 0.15 + 0.015, 0.236, 0.075, [0, 0, Math.PI / 2 - 0.3]);                        // pan handle with grip, pointing away from the lens
  TP.box(0.1, 0.08, 0.13, mt("#2a2c33", 0.5), 0, 0.35, 0, 0.012); TP.cyl(0.034, 0.06, mt("#16171c", 0.8), -0.075, 0.35, 0, [0, 0, Math.PI / 2], 20); TP.cyl(0.026, 0.004, mt("#5a7bd6", 1), -0.106, 0.35, 0, [0, 0, Math.PI / 2], 20);   // the camera
  const tripod = TP.done(true); tripod.position.set(MIC.x, DESK.top, MIC.z); root.add(tripod);
  // chai cup on the desk (the hook's chai)
  F_.cyl(0.035, 0.075, mt(COL.cup, 0.5), 1.72, DESK.top + 0.04, -1.45, [0, 0, 0], 16, 0.04);
  F_.cyl(0.035, 0.005, mt(COL.chai), 1.72, DESK.top + 0.074, -1.45);
  const furn = F_.done(true); root.add(furn);

  // mic live light
  const micLight = new THREE.Mesh(new THREE.SphereGeometry(0.014, 10, 8), new THREE.MeshBasicMaterial({ color: "#ff2a2a", toneMapped: false })); micLight.position.set(-0.03, 0.395, -0.05); micLight.userData.noInk = true; tripod.add(micLight);

  const better = note(["+1", "BETTER"], "#ffdd00", 0.24); better.position.set(2.22, 1.1, ROOM.z0 + 0.008); better.rotation.z = 0.06; (better.material as THREE.MeshStandardMaterial).emissive = new THREE.Color("#5a4a00");
  // ---------- laptop (hinge at its back edge, screen faces -x; turns to the camera for the CTA) ----------
  const laptop = new THREE.Group(); laptop.position.set(LAPTOP.x, DESK.top, LAPTOP.z); root.add(laptop);
  const lapM = mt(COL.laptop, 0.6), base = new THREE.Mesh(new THREE.BoxGeometry(LAPTOP.d, 0.018, LAPTOP.w), lapM); base.position.y = 0.009; base.castShadow = true; laptop.add(base);
  const keys = new THREE.Mesh(new THREE.PlaneGeometry(LAPTOP.d * 0.55, LAPTOP.w * 0.85), mt("#3a3e48")); keys.rotation.x = -Math.PI / 2; keys.position.set(0.02, 0.0185, 0); keys.userData.noInk = true; laptop.add(keys);
  const lidPivot = new THREE.Group(); lidPivot.position.set(LAPTOP.d / 2, 0.018, 0); laptop.add(lidPivot);
  const lid = new THREE.Mesh(new THREE.BoxGeometry(0.012, LAPTOP.sh, LAPTOP.w), lapM); lid.position.set(0, LAPTOP.sh / 2, 0); lid.castShadow = true; lidPivot.add(lid);
  const sc = document.createElement("canvas"); sc.width = SCR.W; sc.height = SCR.H; const sg = sc.getContext("2d")!; const stex = new THREE.CanvasTexture(sc); stex.colorSpace = THREE.SRGBColorSpace; stex.anisotropy = 8;
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(LAPTOP.w * 0.9, LAPTOP.sh * 0.86), new THREE.MeshBasicMaterial({ map: stex, toneMapped: false }));
  screen.rotation.y = -Math.PI / 2; screen.position.set(-0.007, LAPTOP.sh / 2, 0); screen.userData.noInk = true; lidPivot.add(screen);
  root.add(better);

  // ---------- the chai cup tower (grows to the ceiling) ----------
  const cupGeo = new THREE.CylinderGeometry(0.08, 0.06, TOWER.cupH * 0.96, 16), cupM = mt(COL.cup, 0.4), handleGeo = new THREE.TorusGeometry(0.026, 0.008, 6, 12);
  const cups: THREE.Group[] = [];
  for (let i = 0; i < 26; i++) { const g = new THREE.Group(), c = new THREE.Mesh(cupGeo, cupM), hd = new THREE.Mesh(handleGeo, cupM); hd.position.x = 0.08; c.castShadow = true; g.add(c, hd);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.081, 0.081, 0.012, 16), mt("#c86a3a")); rim.position.y = TOWER.cupH * 0.42; g.add(rim);
    g.position.set(TOWER.x + 0.012 * Math.sin(i * 2.3), TOWER.cupH * (i + 0.5), TOWER.z + 0.012 * Math.cos(i * 1.7)); g.rotation.y = i * 1.9; cups.push(g); }
  const tower = new THREE.Group(); cups.forEach((c) => tower.add(c)); root.add(tower);

  // ---------- ceiling fan ----------
  const fan = new THREE.Group(); fan.position.set(FAN.x, FAN.y, FAN.z); root.add(fan);
  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, ROOM.h - FAN.y), mt(COL.metal, 0.5)); rod.position.y = (ROOM.h - FAN.y) / 2; rod.castShadow = true; fan.add(rod);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.09, 0.09, 20), mt("#f4f1ea", 0.4)); hub.castShadow = true; fan.add(hub);
  const blades = new THREE.Group(); fan.add(blades);
  for (let i = 0; i < 3; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(FAN.R, 0.015, 0.13), mt("#f4f1ea", 0.3)); b.geometry.translate(FAN.R / 2 + 0.08, 0, 0); b.rotation.y = (i * 2 * Math.PI) / 3; b.castShadow = true; blades.add(b); }

  // ---------- alarm clock on the side table ----------
  const clock = new THREE.Group(); clock.position.set(SIDE_TABLE.x, SIDE_TABLE.h, SIDE_TABLE.z); root.add(clock);
  const cb = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.05, 24), mt(COL.red, 0.5)); cb.rotation.x = Math.PI / 2; cb.position.y = 0.1; clock.add(cb);
  for (const s of [-1, 1]) { const bell = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8, 0, 7, 0, 1.6), mt("#e9c34a", 0.7)); bell.position.set(s * 0.06, 0.19, 0); bell.rotation.z = -s * 0.5; clock.add(bell); }
  for (const s of [-1, 1]) { const lg = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.05), mt(COL.metal)); lg.position.set(s * 0.05, 0.025, 0); lg.rotation.z = s * 0.4; clock.add(lg); }
  const fc = document.createElement("canvas"); fc.width = fc.height = 256; { const g = fc.getContext("2d")!; g.fillStyle = "#fffdf6"; g.fillRect(0, 0, 256, 256); g.fillStyle = "#1d1a22";
    for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; g.beginPath(); g.arc(128 + 104 * Math.sin(a), 128 - 104 * Math.cos(a), i % 3 ? 5 : 9, 0, 7); g.fill(); }
    g.font = "900 54px Arial Black, Arial"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("5:00", 128, 176);
    g.lineCap = "round"; g.strokeStyle = "#1d1a22"; g.lineWidth = 12; g.beginPath(); g.moveTo(128, 118); g.lineTo(128 + 50 * Math.sin(5 / 6 * Math.PI), 118 - 50 * Math.cos(5 / 6 * Math.PI)); g.stroke();
    g.lineWidth = 8; g.beginPath(); g.moveTo(128, 118); g.lineTo(128, 46); g.stroke(); g.fillStyle = "#e8382c"; g.beginPath(); g.arc(128, 118, 10, 0, 7); g.fill(); }
  const ftex = new THREE.CanvasTexture(fc); ftex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.Mesh(new THREE.CircleGeometry(0.068, 40), new THREE.MeshBasicMaterial({ map: ftex, toneMapped: false })); face.position.set(0, 0.1, 0.0262); face.userData.noInk = true; clock.add(face);
  const bezel = new THREE.Mesh(new THREE.TorusGeometry(0.072, 0.008, 8, 40), mt("#d8d8de", 0.8)); bezel.position.set(0, 0.1, 0.026); clock.add(bezel);

  // ---------- wall signs: sticky notes, thumbnails, +1 BETTER ----------
  const wallZ = z0 + 0.005;
  const notes = [note(["UPLOAD", "DAILY"], "#ffe45c"), note(["WORK", "HARD"], "#ff9ec2"), note(["GOAL", "100K"], "#8ff0b4", 0.26)];
  notes[2].position.set(2.22, 1.9, wallZ); notes[0].position.set(2.2, 1.62, wallZ); notes[0].rotation.z = 0.06; notes[1].position.set(2.23, 1.38, wallZ); notes[1].rotation.z = -0.08;
  notes.forEach((n) => root.add(n));
  
  const THUMB_COLS = ["#3f7ee8", "#f2994a", "#9b51e0", "#27ae60", "#eb5757"];
  /** a small drawing inside each thumbnail's white circle: a face, a camera, mountains, a play button, a laptop */
  const PICS: ((g: CanvasRenderingContext2D, x: number, y: number, r: number) => void)[] = [
    (g, x, y, r) => { g.fillStyle = "#f3d9b8"; g.beginPath(); g.arc(x, y + r * 0.08, r * 0.62, 0, 7); g.fill(); g.fillStyle = "#191314"; g.beginPath(); g.arc(x, y - r * 0.08, r * 0.64, Math.PI * 1.05, Math.PI * 1.95); g.fill(); g.fillStyle = "#1d1a22"; g.beginPath(); g.arc(x - r * 0.22, y + r * 0.1, r * 0.08, 0, 7); g.arc(x + r * 0.22, y + r * 0.1, r * 0.08, 0, 7); g.fill(); g.strokeStyle = "#1d1a22"; g.lineWidth = r * 0.08; g.beginPath(); g.arc(x, y + r * 0.25, r * 0.2, 0.2, Math.PI - 0.2); g.stroke(); },
    (g, x, y, r) => { g.fillStyle = "#2a2c33"; g.beginPath(); g.roundRect(x - r * 0.62, y - r * 0.35, r * 1.0, r * 0.75, r * 0.1); g.fill(); g.beginPath(); g.moveTo(x + r * 0.4, y - r * 0.2); g.lineTo(x + r * 0.68, y - r * 0.38); g.lineTo(x + r * 0.68, y + r * 0.38); g.lineTo(x + r * 0.4, y + r * 0.2); g.fill(); g.fillStyle = "#e62117"; g.beginPath(); g.arc(x - r * 0.4, y - r * 0.18, r * 0.09, 0, 7); g.fill(); },
    (g, x, y, r) => { g.fillStyle = "#7cc35b"; g.beginPath(); g.moveTo(x - r * 0.75, y + r * 0.4); g.lineTo(x - r * 0.2, y - r * 0.35); g.lineTo(x + r * 0.15, y + r * 0.1); g.lineTo(x + r * 0.4, y - r * 0.15); g.lineTo(x + r * 0.75, y + r * 0.4); g.fill(); g.fillStyle = "#ffc93c"; g.beginPath(); g.arc(x + r * 0.35, y - r * 0.45, r * 0.16, 0, 7); g.fill(); },
    (g, x, y, r) => { g.fillStyle = "#e62117"; g.beginPath(); g.roundRect(x - r * 0.6, y - r * 0.42, r * 1.2, r * 0.84, r * 0.25); g.fill(); g.fillStyle = "#fff"; g.beginPath(); g.moveTo(x - r * 0.15, y - r * 0.22); g.lineTo(x - r * 0.15, y + r * 0.22); g.lineTo(x + r * 0.25, y); g.fill(); },
    (g, x, y, r) => { g.fillStyle = "#3a3e48"; g.beginPath(); g.roundRect(x - r * 0.55, y - r * 0.42, r * 1.1, r * 0.66, r * 0.06); g.fill(); g.fillStyle = "#8fd3ff"; g.fillRect(x - r * 0.46, y - r * 0.34, r * 0.92, r * 0.5); g.fillStyle = "#9aa0aa"; g.fillRect(x - r * 0.7, y + r * 0.26, r * 1.4, r * 0.12); },
  ];
  const thumbs = THUMB_COLS.map((c, i) => { const plain = card(0.5, 0.28, (g, W, H) => { g.fillStyle = c; g.fillRect(0, 0, W, H); g.fillStyle = "#fff"; g.beginPath(); g.arc(W * 0.26, H * 0.5, H * 0.34, 0, 7); g.fill();
      PICS[i](g, W * 0.26, H * 0.5, H * 0.3);
      // the title always fits inside the card (measured, scaled down if needed)
      const label = `VIDEO ${i + 1}`, maxW = W * 0.44; let fs = H * 0.22; g.font = `900 ${fs}px Arial Black, Arial`; const w0 = g.measureText(label).width; if (w0 > maxW) { fs *= maxW / w0; g.font = `900 ${fs}px Arial Black, Arial`; }
      g.fillStyle = "#ffffff"; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText(label, W * 0.5, H * 0.5); g.strokeStyle = "#fff"; g.lineWidth = 6; g.strokeRect(3, 3, W - 6, H - 6); }, 512);
    plain.position.set(-1.7 + (i % 3) * 0.56 + (i >= 3 ? 0.28 : 0), 1.86 - Math.floor(i / 3) * 0.36, wallZ); plain.rotation.z = 0.05 * Math.sin(i * 3); root.add(plain); return plain; });
  const crosses = thumbs.map((t) => { const x = card(0.3, 0.3, (g, W, H) => { g.strokeStyle = "#e8231f"; g.lineWidth = W * 0.12; g.lineCap = "round"; g.beginPath(); g.moveTo(W * 0.15, H * 0.15); g.lineTo(W * 0.85, H * 0.85); g.moveTo(W * 0.85, H * 0.15); g.lineTo(W * 0.15, H * 0.85); g.stroke(); }, 256, false);
    (x.material as THREE.MeshBasicMaterial).transparent = true; x.position.copy(t.position); x.position.x -= 0.12; x.position.z += 0.003; x.scale.setScalar(0.75); root.add(x); return x; });   // the cross sits on the picture, the title stays readable

  // ---------- comment bubbles over the phone (line 9) ----------
  const bubbles = [["Same boring start", "#ffffff"], ["Skipped in 3 sec", "#ffffff"], ["Get to the point!", "#ffffff"]].map(([s, c]) => { const b = card(0.32, 0.09, (g, W, H) => { g.fillStyle = c; g.beginPath(); g.roundRect(4, 4, W - 8, H - 8, H * 0.4); g.fill();
      g.fillStyle = "#e62117"; g.beginPath(); g.arc(H * 0.5, H * 0.5, H * 0.26, 0, 7); g.fill(); g.fillStyle = "#1d1a22"; g.font = `800 ${H * 0.38}px Arial`; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText(s, H * 0.95, H * 0.52); }, 512, false);
    (b.material as THREE.MeshBasicMaterial).transparent = true; b.visible = false; root.add(b); return b; });
  // ---------- dumbbell by the mic ----------
  const bell = new THREE.Group(); bell.position.set(DUMBBELL.x, DESK.top + 0.035, DUMBBELL.z); root.add(bell);
  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.2), mt(COL.metal, 0.7)); bar.rotation.x = Math.PI / 2; bell.add(bar);
  const plates = [-1, 1].map((s) => { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.03, 20), mt("#2b2e36", 0.4)); p.rotation.x = Math.PI / 2; p.position.z = s * 0.08; p.castShadow = true; bell.add(p); return p; });

  // ---------- steam over the chai (pure function of F) ----------
  const steamM = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.35, depthWrite: false });
  const steam = [0, 1, 2].map(() => { const s = new THREE.Mesh(new THREE.SphereGeometry(0.018, 10, 8), steamM); s.userData.noInk = true; root.add(s); return s; });

  root.traverse((o) => { if ((o as THREE.Mesh).isMesh) (o as THREE.Mesh).receiveShadow = true; });
  inkOutline(root, { width: 0.012, min: 1.6, max: 5 });
  scene.add(root);
  const chars = new THREE.Group(); chars.scale.setScalar(D_SCALE); scene.add(chars);

  return { root, L, chars, laptop,
    load: async () => { await L.load(skyUrls(staticFile)); await texturesReady(); },
    update: (F: number, cam: THREE.PerspectiveCamera) => {
      const hm = hourAt(F), e = L.blend(hm.a, hm.b, hm.k), dark = darkAt(F);
      const night = (hm.a === "night" ? 1 - hm.k : 0) + (hm.b === "night" ? hm.k : 0);
      const outside = outsideAt(F); L.light.fit(cam, outside ? 36 : 9, outside ? 16 : 4); scene.userData.camera = cam;
      { const fg = scene.fog as THREE.Fog; fg.near = 45; fg.far = 420; }   // haze only far away (the mountains); none indoors
      hinge.rotation.y = -1.25 * doorOpenAt(F); hall.visible = !outside;
      const cp = camPropAt(F); tripod.visible = cp.visible; tripod.position.set(MIC.x - 0.45 * (1 - cp.k), DESK.top + 0.32 * (1 - cp.k), MIC.z - 0.2 * (1 - cp.k));
      const sa = sunArcAt(F); sun.position.set(90 * Math.cos(Math.PI * sa), -6 + 70 * Math.sin(Math.PI * sa), 160); sun.visible = F >= 335 && F < 428 && sa < 0.98;
      moon.position.set(-40, 55, 170); moon.visible = F >= 388 && F < 428;
      // indoor: the bounce light follows the hour; the desk lamp and the screen glow come on at night; 2 a.m. = dark
      inner.intensity = (0.95 - 0.65 * night) * (1 - 0.6 * dark); inner.color.set(new THREE.Color("#fff3dc").lerp(new THREE.Color("#7d8fd8"), night));
      L.light.sky.intensity *= 1 - 0.45 * night; L.light.sun.intensity *= 1 - 0.4 * night;
      L.light.sun.intensity *= 1 - 0.8 * dark; L.light.sky.intensity *= 1 - 0.65 * dark; scene.environmentIntensity *= 1 - 0.7 * dark;
      lamp.intensity = 2.4 * night * (1 - 0.5 * dark) * (F >= 146 && F < 245 ? 0.15 : 1); lamp.distance = 3.2;
      // laptop: lid, turn, screen
      const shut = lidShutAt(F), turn = laptopTurnAt(F); lidPivot.rotation.z = 0.32 + (Math.PI / 2 - 0.3) * shut; laptop.rotation.y = 1.32 * turn;
      drawScreen(sg, F); stex.needsUpdate = true; screen.visible = shut < 0.5;
      const sp = new THREE.Vector3(-0.15, 0.16, 0).applyMatrix4(laptop.matrixWorld); laptop.updateMatrixWorld(true); glow.position.copy(sp);
      glow.intensity = screenAt(F) === "off" ? 0 : 0.7 * night;
      // tower, fan, dumbbell, clock, notes, crosses, mic, steam
      const n = towerCups(F), wob = 0;
      const drop = cupDrop(F); cups.forEach((c, i) => { c.visible = i < n; c.position.set(TOWER.x + 0.012 * Math.sin(i * 2.3), TOWER.cupH * (i + 0.5) + (i === n - 1 ? drop : 0), TOWER.z + 0.012 * Math.cos(i * 1.7)); c.rotation.set(0, i * 1.9, 0);
        // the fan knocks the tower over: each cup flies off (seeded direction, gravity), spins, lands on its side and stays on the floor
        const s0 = cupFallStart(i, 25); if (F >= s0 && i < n) { const h = (k: number) => { const x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - Math.floor(x); };
          const t = (F - s0) / 30, y0 = TOWER.cupH * (i + 0.5), a = Math.PI * (0.15 + 0.7 * h(1)), vh = 0.5 + 0.9 * h(2) + 0.04 * i, vy = 0.3 + 0.5 * h(3);
          const tl = (vy + Math.sqrt(vy * vy + 2 * 9.8 * Math.max(0, y0 - 0.06))) / 9.8, tt = Math.min(t, tl), slide = Math.max(0, Math.min(t - tl, 0.25));
          const dx = Math.cos(a) * (vh * tt + 0.3 * vh * slide), dz = Math.sin(a) * (vh * tt + 0.3 * vh * slide);
          c.position.set(Math.min(2.25, Math.max(-2.25, c.position.x + dx)), t < tl ? y0 + vy * t - 4.9 * t * t : 0.06 + 0.04 * Math.max(0, Math.sin(Math.min(1, (t - tl) / 0.2) * Math.PI)) * (1 - Math.min(1, (t - tl) / 0.2)), Math.min(2.8, Math.max(-2.1, c.position.z + dz)));
          const spin = (3 + 5 * h(4)) * tt; c.rotation.set(t < tl ? spin : Math.PI / 2, i * 1.9 + 2 * h(5) * tt, t < tl ? 0.6 * spin : 0); } });
      fan.rotation.z = F >= 764 && F < 776 ? 0.05 * Math.sin((F - 764) * 2.2) * (1 - (F - 764) / 12) : 0; tower.rotation.z = wob; tower.position.x = 0;
      blades.rotation.y = fanAngle(F);
      bell.visible = false;   // no dumbbell on the desk: he lifts a real barbell in the gym beat const ds = 1.0; plates.forEach((p) => p.scale.set(dumbbellSize(F) * ds, 1, dumbbellSize(F) * ds));
      clock.rotation.z = alarmRing(F) ? 0.12 * Math.sin(F * 2.1) : 0; clock.position.y = SIDE_TABLE.h + (alarmRing(F) ? 0.01 * Math.abs(Math.sin(F * 1.3)) : 0);
      better.visible = betterNoteAt(F); better.scale.setScalar(Math.max(0.001, betterPop(F)));
      bubbles.forEach((b, i) => { const l = bubbleAt(F, i); b.visible = false; b.position.set(1.18 - 0.04 * l, 1.26 + 0.28 * l + i * 0.1, -0.84 + 0.03 * i); (b.material as THREE.MeshBasicMaterial).opacity = Math.min(1, 4 * l, 4 * (1 - l)); b.lookAt(cam.position); }); const cr = thumbsCrossAt(F); crosses.forEach((c, i) => { c.visible = cr > 0.01 + i * 0.12; c.scale.setScalar(0.75 * (0.6 + 0.4 * Math.min(1, cr * 1.5))); });
      micLight.visible = micLive(F) && Math.floor(F / 20) % 3 !== 0;
      steam.forEach((s, i) => { const t = ((F + i * 17) % 50) / 50; s.position.set(1.72 + 0.02 * Math.sin(F * 0.15 + i), DESK.top + 0.1 + 0.18 * t, -1.45 + 0.015 * Math.cos(F * 0.12 + i)); s.scale.setScalar(0.6 + 1.6 * t); });
      steamM.opacity = F >= 262 && F < 283 ? 0.6 : 0.3 * (1 - dark);
      INK.color.set("#2a1608").lerp(new THREE.Color("#070b1e"), Math.max(night * 0.8, dark));
      // the character light: day colours, night blue, almost black at 2 a.m.
      const c = new THREE.Color(e.character.color).lerp(new THREE.Color("#1b2238"), 0.82 * dark), a = new THREE.Color(e.character.ambient).lerp(new THREE.Color("#0c1020"), 0.85 * dark);
      return { ...e, night, dark, character: { ...e.character, color: `#${c.getHexString()}`, ambient: `#${a.getHexString()}` } };
    },
    siteLight: (group: THREE.Object3D, e: { character: { color: string; ambient: string } }, lamps: Lamp[] = []) => { applySiteLight(group, { color: e.character.color, ambient: e.character.ambient, lamps }); },
  };
};
export type Room = ReturnType<typeof mountRoom>;
