// character · debug: draws the solved skeleton (joints as dots, bones as lines) on top of the character.
// Off by default. Turn it on per character with <Character3 skeleton /> or for every character with setSkeletonDebug(true).
// It is drawn without depth test, so it shows through the body: use it to check planted feet, knee/elbow direction and arm reach.
import * as THREE from "three";
import { DIM, type Joints } from "./skeleton";

let globalDebug = false;
/** Turns the skeleton overlay on or off for every Character3 that does not set its own `skeleton` prop. */
export function setSkeletonDebug(on: boolean) { globalDebug = on; }
export function skeletonDebugDefault() { return globalDebug; }

const JOINT_COLOR = "#FFD400", BONE_COLOR = "#00E5FF", SPINE_COLOR = "#FF3DCB";

/** Builds the overlay for a character group made by buildCharacter (it reads g.userData.joints) and adds it as a child.
 *  Its geometries and materials go to g.userData.trash, so disposeCharacter() frees them too. */
export function addSkeletonOverlay(g: THREE.Object3D, jointRadius = 0.035): THREE.Group | null {
  const jt = g.userData.joints as Joints | undefined;
  if (!jt) return null;
  const trash = (g.userData.trash ??= []) as { dispose: () => void }[];
  const over = new THREE.Group(); over.name = "skeleton-debug"; over.renderOrder = 999;
  const mat = (color: string) => { const m = new THREE.LineBasicMaterial({ color, depthTest: false, depthWrite: false, transparent: true, toneMapped: false }); trash.push(m); return m; };
  const dotMat = new THREE.MeshBasicMaterial({ color: JOINT_COLOR, depthTest: false, depthWrite: false, transparent: true, toneMapped: false }); trash.push(dotMat);
  const dotGeo = new THREE.SphereGeometry(jointRadius, 10, 8); trash.push(dotGeo);

  // spine sampled along its curve, plus chin → head centre
  const spinePts: THREE.Vector3[] = [];
  for (let i = 0; i <= 12; i++) spinePts.push(jt.spine(i / 12).p);
  const shoulderMid = jt.spine(DIM.shoulderS / DIM.spineLen).p, hipMid = jt.spine(DIM.hipS / DIM.spineLen).p;
  const bones: [THREE.Vector3, THREE.Vector3][] = [
    [jt.chin, jt.head],
    [shoulderMid, jt.shoulderR], [shoulderMid, jt.shoulderL],
    [jt.shoulderR, jt.elbowR], [jt.elbowR, jt.handR],
    [jt.shoulderL, jt.elbowL], [jt.elbowL, jt.handL],
    [hipMid, jt.hipR], [hipMid, jt.hipL],
    [jt.hipR, jt.kneeR], [jt.kneeR, jt.ankleR], [jt.ankleR, jt.toeR],
    [jt.hipL, jt.kneeL], [jt.kneeL, jt.ankleL], [jt.ankleL, jt.toeL],
  ];
  const spineGeo = new THREE.BufferGeometry().setFromPoints(spinePts); trash.push(spineGeo);
  const spineLine = new THREE.Line(spineGeo, mat(SPINE_COLOR)); spineLine.renderOrder = 999; over.add(spineLine);
  const boneGeo = new THREE.BufferGeometry().setFromPoints(bones.flat()); trash.push(boneGeo);
  const boneLines = new THREE.LineSegments(boneGeo, mat(BONE_COLOR)); boneLines.renderOrder = 999; over.add(boneLines);
  const joints = [jt.head, jt.chin, shoulderMid, hipMid, spinePts[0], jt.shoulderR, jt.shoulderL, jt.elbowR, jt.elbowL, jt.handR, jt.handL, jt.hipR, jt.hipL, jt.kneeR, jt.kneeL, jt.ankleR, jt.ankleL, jt.toeR, jt.toeL];
  for (const p of joints) { const m = new THREE.Mesh(dotGeo, dotMat); m.position.copy(p); m.renderOrder = 1000; over.add(m); }
  // the character group may be scaled from the feet (style.size): the joints are in the unscaled frame, so the overlay lives inside the group
  g.add(over);
  return over;
}
