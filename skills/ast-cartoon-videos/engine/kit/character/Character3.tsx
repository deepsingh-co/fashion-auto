// character · react-three-fiber component: redraws the character every frame from the pose (a pure function of the frame).
import React, { useEffect, useLayoutEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { buildCharacter, disposeCharacter, type Env, type Style3 } from "./build";
import { addSkeletonOverlay, skeletonDebugDefault } from "./debug";
import type { Pose3, V3 } from "./skeleton";

/** skeleton: draw the solved skeleton (joints and bones) on top of the character, for debugging. Off by default (see debug.ts). */
export const Character3: React.FC<{ pose: Pose3; style: Style3; env: Env; skeleton?: boolean }> = ({ pose, style, env, skeleton }) => {
  const showSkeleton = skeleton ?? skeletonDebugDefault();
  const key = JSON.stringify([pose, style, env, showSkeleton]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const g = useMemo(() => { const c = buildCharacter(pose, style, env); if (showSkeleton) addSkeletonOverlay(c); return c; }, [key]);
  useEffect(() => () => disposeCharacter(g), [g]);
  return <SceneNode object={g} />;
};

/** Hangs a three object in the scene (without three's JSX elements, so it type-checks without extra JSX typings). */
export const SceneNode: React.FC<{ object: THREE.Object3D; pos?: V3; rot?: V3; scale?: number }> = ({ object, pos, rot, scale }) => {
  const scene = useThree((s) => s.scene), invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => { scene.add(object); invalidate(); return () => { scene.remove(object); }; }, [scene, object, invalidate]);
  useLayoutEffect(() => {
    if (pos) object.position.set(...pos); if (rot) object.rotation.set(...rot); if (scale !== undefined) object.scale.setScalar(scale);
    invalidate();
  });
  return null;
};

export const Background: React.FC<{ color: string }> = ({ color }) => {
  const scene = useThree((s) => s.scene), invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => { scene.background = new THREE.Color(color); invalidate(); }, [scene, color, invalidate]);
  return null;
};

export interface Cam3 { pos: V3; rx: number; ry: number; fov: number }

/** Camera that puts the world point `point` on pixel `pix` with a head width of `dpx` (px per D). pitch > 0 = looks down. */
export function cameraByPixel(o: { fov: number; pitch: number; azimuth?: number; point: V3; pix: [number, number]; dpx: number; W?: number; H?: number }): Cam3 {
  const W = o.W ?? 1080, H = o.H ?? 1920, fpx = H / 2 / Math.tan((o.fov * Math.PI) / 360), dist = fpx / o.dpx;
  const e = new THREE.Euler(-o.pitch, o.azimuth ?? 0, 0, "YXZ");
  const d = new THREE.Vector3((o.pix[0] - W / 2) / fpx, -(o.pix[1] - H / 2) / fpx, -1).multiplyScalar(dist).applyEuler(e);
  return { pos: [o.point[0] - d.x, o.point[1] - d.y, o.point[2] - d.z], rx: -o.pitch, ry: o.azimuth ?? 0, fov: o.fov };
}

export const Camera3: React.FC<{ cam: Cam3 }> = ({ cam }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => {
    camera.rotation.order = "YXZ"; camera.position.set(...cam.pos); camera.rotation.set(cam.rx, cam.ry, 0);
    camera.fov = cam.fov; camera.near = 0.1; camera.far = 400; camera.updateProjectionMatrix(); camera.updateMatrixWorld(); invalidate();
  }, [camera, invalidate, cam.pos[0], cam.pos[1], cam.pos[2], cam.rx, cam.ry, cam.fov]);
  return null;
};
