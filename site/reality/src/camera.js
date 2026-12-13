import * as THREE from 'three';

// Adapted from dashsplat (Apache-2.0, Copyright 2026 Ryan Vogel), see third_party/dashsplat
const ELEVATION = 16.9 * Math.PI / 180;
export const CHASE_TILT = 5.3 * Math.PI / 180;

export function chasePose(target, heading, speed, aspect) {
  const forward = new THREE.Vector3(Math.sin(heading), 0, Math.cos(heading));
  const look = target.clone().addScaledVector(forward, 0.5).add(new THREE.Vector3(0, 0.5, 0));
  // A 0.735-unit body occupies about 7% of viewport width at rest.
  const distance = Math.max(4.5, 0.735 / (0.14 * Math.tan(25 * Math.PI / 180) * aspect)) *
    (1 + 0.004 * Math.min(25, Math.max(0, speed) / 3.6));
  const position = look.clone().addScaledVector(forward, -Math.cos(ELEVATION) * distance);
  position.y += Math.sin(ELEVATION) * distance;
  return { position, look };
}

export function overviewPose(bounds, width, height, safe) {
  const center = bounds.getCenter(new THREE.Vector3()); center.y = 0;
  const probe = new THREE.PerspectiveCamera(50, width / height, 0.1, 600);
  const up = new THREE.Vector3(0, 55, -83).normalize();
  const offset = new THREE.Vector3(0, 83, 55).normalize();
  const corners = [];
  for (const x of [bounds.min.x, bounds.max.x]) for (const z of [bounds.min.z, bounds.max.z]) {
    for (const y of [0, 3]) corners.push(new THREE.Vector3(x, y, z));
  }
  const safeWidth = safe.right - safe.left, safeHeight = safe.bottom - safe.top;
  const wantedX = (safe.left + safe.right) / width - 1;
  const wantedY = 1 - (safe.top + safe.bottom) / height;
  const look = center.clone(); let distance = 100;
  // Fit projected bounds, then translate in camera space to the unobstructed rectangle.
  for (let iteration = 0; iteration < 14; iteration++) {
    probe.position.copy(look).addScaledVector(offset, distance); probe.lookAt(look); probe.updateMatrixWorld();
    const projected = corners.map((point) => point.clone().project(probe));
    const minX = Math.min(...projected.map((p) => p.x)), maxX = Math.max(...projected.map((p) => p.x));
    const minY = Math.min(...projected.map((p) => p.y)), maxY = Math.max(...projected.map((p) => p.y));
    const fit = Math.max((maxX - minX) * width / (2 * safeWidth), (maxY - minY) * height / (2 * safeHeight));
    if (fit > 0.98) { distance *= fit / 0.95; continue; }
    const halfHeight = distance * Math.tan(25 * Math.PI / 180);
    look.x += ((minX + maxX) / 2 - wantedX) * halfHeight * width / height;
    look.addScaledVector(up, ((minY + maxY) / 2 - wantedY) * halfHeight);
  }
  return { position: look.clone().addScaledVector(offset, distance), look };
}
