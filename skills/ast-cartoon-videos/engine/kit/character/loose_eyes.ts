// character · loose eyes (blind view gag): a pair of white eyes acting on their own over black. Drawn on a canvas, on a plane that faces the camera.
import * as THREE from "three";

/** open 0-1 · size = scale · cut 0-1 = upper lid coming down · cutAng (rad, + = angry: drops on the inside) · pupil = offset −1..1 (null = no pupil)
 *  · pupilSize = pupil size (1 = normal) · arc 0-1 = closed in an arc (relief) · sep = separation in D */
export interface LooseEyes { open: number; size?: number; cut?: number; cutAng?: number; pupil?: [number, number] | null; pupilSize?: number; arc?: number; sep?: number }
export const EYES_W = 0.9, EYES_H = 0.45;   // D covered by the plane

export function drawLooseEyes(o: LooseEyes): HTMLCanvasElement {
  const W = 432, H = 216, c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d")!, k = W / EYES_W;
  x.translate(W / 2, H / 2); x.scale(k, k); x.lineCap = "round";
  const size = o.size ?? 1, sep = o.sep ?? 0.3, rx = 0.092 * size, ry = 0.112 * size * Math.max(o.open, 0.05), arc = o.arc ?? 0;
  for (const side of [-1, 1]) {
    x.save(); x.translate((side * sep) / 2, 0);
    if (arc > 0.5) { x.strokeStyle = "#F6F3EA"; x.lineWidth = 0.026; x.beginPath(); x.moveTo(-rx, -0.01); x.quadraticCurveTo(0, 0.07 * size, rx, -0.01); x.stroke(); x.restore(); continue; }
    const ang = -side * (o.cutAng ?? 0);
    x.save(); x.rotate(ang); x.beginPath(); x.rect(-1, -ry + 2 * ry * (o.cut ?? 0) - Math.abs(Math.sin(ang)) * rx * 0.5, 2, 2); x.clip(); x.rotate(-ang);
    x.fillStyle = "#F6F3EA"; x.beginPath(); x.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2); x.fill();
    if (o.pupil !== null) { const p = o.pupil ?? [0, 0], r = 0.03 * size * (o.pupilSize ?? 1); x.fillStyle = "#0A080C"; x.beginPath(); x.ellipse(p[0] * rx * 0.55, p[1] * ry * 0.5, r, Math.min(r, ry * 0.8), 0, 0, Math.PI * 2); x.fill(); }
    x.restore(); x.restore();
  }
  return c;
}
/** Plane of EYES_W × EYES_H D with the eyes; the caller places it and faces it to the camera (rotation order YXZ). Dispose through userData.trash. */
export function makeLooseEyes(o: LooseEyes): THREE.Mesh {
  const t = new THREE.CanvasTexture(drawLooseEyes(o)); t.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.MeshBasicMaterial({ map: t, transparent: true, toneMapped: false, depthWrite: false }), geo = new THREE.PlaneGeometry(EYES_W, EYES_H);
  const m = new THREE.Mesh(geo, mat); m.rotation.order = "YXZ"; m.userData.trash = [t, mat, geo]; return m;
}
