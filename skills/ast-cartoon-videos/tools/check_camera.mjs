// ast-cartoon-videos · camera checks without rendering (run from the repo root after `npm ci` in engine/):
//   node tools/check_camera.mjs r36_never_stop
// Reads the film's layout.ts (it must export MOVES, camAt, obstaclesAt, FRAMES — the R36 template does) and reports:
//  - frames where a MOVING camera passes inside a character (closer than 0.22 m on the floor plan, at body height) → black frames
//  - the biggest camera jump between two frames (a bare cut, or a whip that is too fast)
import { execFileSync } from "node:child_process"; import { createRequire } from "node:module"; import path from "node:path"; import fs from "node:fs";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."), eng = path.join(root, "engine"), short = process.argv[2] || "r36_never_stop";
const out = path.join(eng, "out", "layout_check.cjs"); fs.mkdirSync(path.dirname(out), { recursive: true });
execFileSync(path.join(eng, "node_modules", ".bin", "esbuild"), [path.join(eng, "shorts", short, "layout.ts"), "--bundle", "--platform=node", "--format=cjs", `--outfile=${out}`, "--log-level=error"], { stdio: "inherit" });
const L = createRequire(import.meta.url)(out); const bad = [];
for (const m of L.MOVES) for (let F = m.f0; F < m.f1; F++) { const p = L.camAt(F).pos; for (const o of L.obstaclesAt(F)) { const d = Math.hypot(p[0] - o[0], p[2] - o[1]); if (d < 0.22 && p[1] > 0.2 && p[1] < 1.75) bad.push(F); } }
let mx = 0, at = 0; for (let F = 1; F < L.FRAMES; F++) { const a = L.camAt(F - 1).pos, b = L.camAt(F).pos, d = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); if (d > mx) { mx = d; at = F; } }
console.log(`moves: ${L.MOVES.length} · moving frames inside a character: ${bad.length}${bad.length ? " → " + bad.slice(0, 20).join(" ") : ""}`);
console.log(`largest camera step: ${mx.toFixed(2)} m at frame ${at} ${mx > 0.9 ? "(too fast: lengthen that move)" : ""}`);
