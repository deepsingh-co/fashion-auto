// KIT · BUILDER: merges many pieces (rounded boxes, cylinders, balls, any geometry) into ONE mesh per material:
// hundreds of pieces with their own shadow cost what 6-8 meshes do. `at(p, r, s, fn)` builds a placed sub-assembly (wheel, window…).
//   const A = new Builder(); A.box(...); A.cyl(...); A.at([x, y, z], [0, ry, 0], 1, () => { A.box(...) }); parent.add(A.done());
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { roundedBox } from "./materials";

type T3 = [number, number, number];

export class Builder {
  private batches = new Map<THREE.Material, THREE.BufferGeometry[]>();
  private T = new THREE.Object3D();
  private base = new THREE.Matrix4();
  put(g: THREE.BufferGeometry, m: THREE.Material, p: T3 = [0, 0, 0], r: T3 = [0, 0, 0], s: number | T3 = 1) {
    const T = this.T; T.position.set(...p); T.rotation.set(...r); if (typeof s === "number") T.scale.setScalar(s); else T.scale.set(...s); T.updateMatrix();
    const q = g.index ? g.toNonIndexed() : g.clone();
    for (const k of Object.keys(q.attributes)) if (k !== "position" && k !== "normal" && k !== "uv") q.deleteAttribute(k);
    if (!q.attributes.normal) q.computeVertexNormals();
    if (!q.attributes.uv) q.setAttribute("uv", new THREE.Float32BufferAttribute(new Float32Array(q.attributes.position.count * 2), 2));
    q.clearGroups(); q.applyMatrix4(new THREE.Matrix4().multiplyMatrices(this.base, T.matrix));
    const l = this.batches.get(m); if (l) l.push(q); else this.batches.set(m, [q]);
    return this;
  }
  at(p: T3, r: T3, s: number | T3, fn: () => void) {
    const T = this.T, prev = this.base.clone(); T.position.set(...p); T.rotation.set(...r); if (typeof s === "number") T.scale.setScalar(s); else T.scale.set(...s); T.updateMatrix();
    this.base = prev.clone().multiply(T.matrix); fn(); this.base = prev; return this;
  }
  /** box with rounded edges (r = 0: plain box, for small or far pieces) */
  box(w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0, r = 0.02, rot: T3 = [0, 0, 0]) {
    return this.put(r > 0 ? roundedBox(w, h, d, r) : new THREE.BoxGeometry(w, h, d), m, [x, y, z], rot); }
  /** cylinder along Y (turn it with rot: [0,0,PI/2] = X axis, [PI/2,0,0] = Z axis); r2 = top radius */
  cyl(r: number, h: number, m: THREE.Material, x = 0, y = 0, z = 0, rot: T3 = [0, 0, 0], n = 16, r2?: number) {
    return this.put(new THREE.CylinderGeometry(r2 ?? r, r, h, n), m, [x, y, z], rot); }
  ball(r: number, m: THREE.Material, x = 0, y = 0, z = 0, s: T3 = [1, 1, 1]) { return this.put(new THREE.SphereGeometry(r, 14, 10), m, [x, y, z], [0, 0, 0], s); }
  done(shadow = true) {
    const g = new THREE.Group();
    this.batches.forEach((gs, m) => { const me = new THREE.Mesh(mergeGeometries(gs, false), m); me.castShadow = shadow; me.receiveShadow = true; g.add(me); });
    this.batches.clear();
    return g;
  }
}
