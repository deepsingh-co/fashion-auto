// Pirate ship example · CHECKS WITHOUT RENDERING: the camera path and every contact of the shot, measured on all 300 frames in about a second.
//   npm run check        (= esbuild bundles this file for node, then runs it)
// Exit code 0 = all PASS, 1 = something FAILS. It only reports: fix the numbers in layout.ts / acting.ts and run it again.
import * as THREE from "three";
import { checkCamera } from "../../checkers/camera_check";
import { checkContacts, lathe, capsuleAir, type P3 } from "../../checkers/contacts";
import { solvePose, type Pose3, type V3 } from "../../kit/character/skeleton";
import { shipCam, FRAMES, HEIGHT, BARREL, barrelRadius, barrelLid, D_SCALE, MAST_AT, MAST_R } from "./layout";
import { captainPose, deckhandPose, HAND_R } from "./acting";
import { CAPTAIN, DECKHAND } from "./cast";

if (process.argv.includes("--help") || process.argv.includes("-h")) {
  console.log(`checks.ts: measures the pirate ship shot without rendering it.
  CAMERA  : cuts, still frames, roll, field of view and pace of the camera path (layout.ts shipCam)
  CONTACTS: the captain's hand on the barrel lid, planted feet on the deck, and air between bodies, barrels and the mast
Usage: npm run check   (exit 0 = all PASS, 1 = something FAILS)`);
  process.exit(0);
}

const m = (p: V3 | THREE.Vector3): P3 => (Array.isArray(p) ? [p[0] * D_SCALE, p[1] * D_SCALE, p[2] * D_SCALE] : [p.x * D_SCALE, p.y * D_SCALE, p.z * D_SCALE]);
/** the solved skeleton at frame F (the same solver and the same view direction the renderer uses: the camera rides in deck space, so deck-local = shipCam) */
const joints = (pose: Pose3, F: number) => { const c = shipCam(F).pos.map((v) => v / D_SCALE);
  return solvePose(pose, new THREE.Vector3(c[0] - pose.hips[0], c[1] - pose.hips[1] - 1.5, c[2] - pose.hips[2]).normalize()); };
/** a character's body seen from above: an upright capsule from the shirt hem to the top of the head (m) */
const body = (pose: Pose3, width = 1) => ({ x: pose.hips[0] * D_SCALE, z: pose.hips[2] * D_SCALE, y0: pose.hips[1] * D_SCALE, y1: (pose.hips[1] + 2.2) * D_SCALE, r: 0.365 * width * D_SCALE });
const barrelBody = { x: BARREL.at[0], z: BARREL.at[1], y0: 0, y1: BARREL.height, r: barrelRadius(BARREL.height / 2) };
const mast = { x: MAST_AT[0], z: MAST_AT[1], y0: 0, y1: 12, r: MAST_R };
const ANKLE = 0.034 * D_SCALE;

const cam = checkCamera({ frames: FRAMES, height: HEIGHT, shot: shipCam, cuts: [], limits: { maxCuts: 0 } });
const con = checkContacts({ frames: FRAMES,
  touches: [{ name: "captain's left hand on the barrel lid", point: (F) => m(joints(captainPose(F), F).handL), radius: HAND_R,
    surface: lathe([BARREL.at[0], 0, BARREL.at[1]], barrelLid(), (h) => barrelRadius(h)) }],
  feet: [
    { name: "captain right foot", foot: (F) => m(captainPose(F).footR.p), ground: ANKLE },
    { name: "captain left foot", foot: (F) => m(captainPose(F).footL.p), ground: ANKLE },
    { name: "deckhand right foot", foot: (F) => m(deckhandPose(F).footR.p), ground: ANKLE },
    { name: "deckhand left foot", foot: (F) => m(deckhandPose(F).footL.p), ground: ANKLE },
  ],
  clear: [
    { name: "captain ↔ barrel", air: (F) => capsuleAir(body(captainPose(F), CAPTAIN.style.width), barrelBody) },
    { name: "deckhand ↔ captain", air: (F) => capsuleAir(body(deckhandPose(F), DECKHAND.style.width), body(captainPose(F), CAPTAIN.style.width)), minAir: 0.1 },
    { name: "deckhand ↔ barrel", air: (F) => capsuleAir(body(deckhandPose(F), DECKHAND.style.width), barrelBody) },
    { name: "deckhand ↔ mast", air: (F) => capsuleAir(body(deckhandPose(F), DECKHAND.style.width), mast) },
  ] });

console.log(["CAMERA", ...cam.lines, "", "CONTACTS", ...con.lines, "", `RESULT: ${cam.pass && con.pass ? "PASS" : "FAIL"}`].join("\n"));
process.exit(cam.pass && con.pass ? 0 : 1);
