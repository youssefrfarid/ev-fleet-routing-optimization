import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// The replay owns time and positions. This module only renders its current states.
let view = null;
const world = ([x, y], height = 0) => new THREE.Vector3((x - 570) * 0.1, height, (y - 180) * 0.1);
const clamp = THREE.MathUtils.clamp;

function curvePoints(curve, count = 32) {
  const [a, b, c, d] = curve.map((point) => world(point));
  return new THREE.CubicBezierCurve3(a, b, c, d).getPoints(count);
}

function ribbon(points, width, height, material) {
  const vertices = [];
  const indices = [];
  points.forEach((point, index) => {
    const before = points[Math.max(0, index - 1)];
    const after = points[Math.min(points.length - 1, index + 1)];
    const dx = after.x - before.x, dz = after.z - before.z;
    const length = Math.hypot(dx, dz) || 1;
    const x = -dz / length * width / 2, z = dx / length * width / 2;
    vertices.push(point.x + x, height, point.z + z, point.x - x, height, point.z - z);
    if (index) {
      const n = index * 2;
      indices.push(n - 2, n, n - 1, n - 1, n, n + 1);
    }
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return new THREE.Mesh(geometry, material);
}

function disposeTree(group) {
  const geometries = new Set(), materials = new Set(), textures = new Set();
  group.traverse((item) => {
    if (item.geometry) geometries.add(item.geometry);
    if (item.material) for (const material of [].concat(item.material)) {
      materials.add(material);
      if (material.map) textures.add(material.map);
    }
  });
  geometries.forEach((geometry) => geometry.dispose());
  materials.forEach((material) => material.dispose());
  textures.forEach((texture) => texture.dispose());
}

function label(text) {
  const canvas = document.createElement('canvas');
  canvas.width = 128; canvas.height = 64;
  const ctx = canvas.getContext('2d');
  ctx.font = 'bold 32px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = '#f1f5f6'; ctx.fillText(text, 64, 32);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false }));
  sprite.scale.set(3, 1.5, 1);
  return sprite;
}

function carGeometry() {
  const body = new THREE.BoxGeometry(1.05, 0.42, 2.05);
  body.translate(0, 0.48, 0);
  const cabin = new THREE.BoxGeometry(0.86, 0.38, 0.95);
  cabin.translate(0, 0.87, -0.06);
  const parts = [body, cabin];
  for (const x of [-0.52, 0.52]) for (const z of [-0.67, 0.67]) {
    const wheel = new THREE.CylinderGeometry(0.23, 0.23, 0.18, 8);
    wheel.rotateZ(Math.PI / 2); wheel.translate(x, 0.24, z); parts.push(wheel);
  }
  const merged = mergeGeometries(parts);
  parts.forEach((part) => part.dispose());
  return merged;
}

function makeWorld(v) {
  const road = new THREE.MeshStandardMaterial({ color: 0x1b1d22, roughness: 1, side: THREE.DoubleSide });
  const line = new THREE.MeshBasicMaterial({ color: 0x62666a, side: THREE.DoubleSide });
  const dash = new THREE.MeshBasicMaterial({ color: 0x8c9193, side: THREE.DoubleSide });
  const roadSamples = [];
  Object.values(v.edgeCurves).forEach((curve) => {
    const points = curvePoints(curve, 64); roadSamples.push(...points);
    v.staticGroup.add(ribbon(points, 2.2, 0.02, road));
    for (const offset of [-1.01, 1.01]) {
      const shifted = points.map((point, i) => {
        const a = points[Math.max(i - 1, 0)], b = points[Math.min(i + 1, points.length - 1)];
        const len = Math.hypot(b.x - a.x, b.z - a.z) || 1;
        return new THREE.Vector3(point.x - (b.z - a.z) / len * offset, 0, point.z + (b.x - a.x) / len * offset);
      });
      v.staticGroup.add(ribbon(shifted, 0.035, 0.035, line));
    }
    for (let i = 0; i < points.length - 2; i += 8) v.staticGroup.add(ribbon(points.slice(i, i + 4), 0.06, 0.04, dash));
  });
  for (const name of ['J1', 'J2', 'M1', 'M2']) {
    const disc = new THREE.Mesh(new THREE.CircleGeometry(1.15, 24), road);
    disc.rotation.x = -Math.PI / 2; disc.position.copy(world(v.nodePoints[name], 0.025)); v.staticGroup.add(disc);
  }
  const grid = new THREE.GridHelper(150, 75, 0x242a2d, 0x171c20);
  grid.material.transparent = true; grid.material.opacity = 0.35; grid.position.y = -0.08; v.staticGroup.add(grid);
  let seed = 871;
  const random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const buildingGeometry = new THREE.BoxGeometry(1, 1, 1);
  const buildings = new THREE.InstancedMesh(buildingGeometry, new THREE.MeshStandardMaterial({ color: 0x44494b, roughness: 1 }), 100);
  const dummy = new THREE.Object3D(); let placed = 0;
  for (let tries = 0; tries < 4000 && placed < 100; tries++) {
    const x = (random() - 0.5) * 120, z = (random() - 0.5) * 54;
    if (roadSamples.some((p) => Math.hypot(p.x - x, p.z - z) < 4.5)) continue;
    const w = 1.2 + random() * 2, h = 1 + random() * 5, d = 1.2 + random() * 2;
    dummy.position.set(x, h / 2, z); dummy.scale.set(w, h, d); dummy.updateMatrix();
    buildings.setMatrixAt(placed++, dummy.matrix);
  }
  buildings.count = placed; v.staticGroup.add(buildings);
  v.stations = {};
  for (const [name, plugs] of Object.entries({ S1: 2, S2: 1, S3: 1, S4: 2, S5: 1, S6: 2 })) {
    const group = new THREE.Group(); group.position.copy(world(v.nodePoints[name]));
    const material = new THREE.MeshStandardMaterial({ color: 0x7c878a, emissive: 0x000000 });
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 0.12, 6), material); pad.position.y = 0.09; group.add(pad);
    for (let i = 0; i < plugs; i++) {
      const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.25, 1.1, 0.25), material);
      pillar.position.set((i - (plugs - 1) / 2) * 0.55, 0.66, 0); group.add(pillar);
    }
    const sprite = label(name); sprite.position.set(0, 2.1, 0); group.add(sprite);
    v.stations[name] = material; v.staticGroup.add(group);
  }
  for (const name of ['A', 'B']) {
    const group = new THREE.Group(); group.position.copy(world(v.nodePoints[name]));
    const ring = new THREE.Mesh(new THREE.RingGeometry(1.1, 1.25, 32), new THREE.MeshBasicMaterial({ color: 0xb9f5ff, side: THREE.DoubleSide }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.08; group.add(ring);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(name === 'B' ? 0.5 : 0.18, 0.5, name === 'B' ? 9 : 2, 12, 1, true), new THREE.MeshBasicMaterial({ color: 0x9bdbe5, transparent: true, opacity: 0.12, depthWrite: false, side: THREE.DoubleSide }));
    beam.position.y = name === 'B' ? 4.5 : 1; group.add(beam);
    const sprite = label(name); sprite.position.y = 2.5; group.add(sprite); v.staticGroup.add(group);
  }
}

function setRun(timeline) {
  if (!view) return;
  const v = view;
  v.scene.remove(v.runGroup); disposeTree(v.runGroup);
  v.runGroup = new THREE.Group(); v.scene.add(v.runGroup); v.vehicles = [];
  timeline.forEach((vehicle, index) => {
    const color = new THREE.Color(v.vehicleColors[index % v.vehicleColors.length]);
    const group = new THREE.Group();
    const material = new THREE.MeshStandardMaterial({ color: 0xe6eeee, roughness: 0.75 });
    const car = new THREE.Mesh(carGeometry(), material); group.add(car);
    const ringMaterial = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.7, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.75, 1.05, 32), ringMaterial); ring.rotation.x = -Math.PI / 2; ring.position.y = 0.09; group.add(ring);
    v.runGroup.add(group);
    const points = [];
    vehicle.route.slice(0, -1).forEach((from, i) => {
      const curve = v.edgeCurves[`${from}>${vehicle.route[i + 1]}`];
      if (!curve) throw new Error(`Missing route edge ${from}>${vehicle.route[i + 1]}`);
      const segment = curvePoints(curve, 32); if (points.length) segment.shift(); points.push(...segment);
    });
    const pathMaterial = new THREE.MeshBasicMaterial({ color, vertexColors: true, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    const path = ribbon(points, 0.32, 0.075 + index * 0.002, pathMaterial);
    path.geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(points.length * 6), 3));
    v.runGroup.add(path);
    v.vehicles.push({ id: vehicle.vehicle_id, group, material, ringMaterial, path, points, previous: null, heading: Math.PI / 2, state: null, color });
  });
  requestDraw(v);
}

function update(states, selectedVehicleId, timeMinutes) {
  if (!view) return;
  const v = view; v.selected = selectedVehicleId; v.time = timeMinutes;
  v.vehicles.forEach((car, index) => {
    const state = states[index]; if (!state) return;
    const position = world(state.point);
    if (car.previous && position.distanceToSquared(car.previous) > 0.000001) {
      const angle = Math.atan2(position.x - car.previous.x, position.z - car.previous.z);
      const delta = Math.atan2(Math.sin(angle - car.heading), Math.cos(angle - car.heading));
      car.heading += delta * 0.35;
    }
    car.previous = position.clone(); car.group.position.copy(position); car.group.rotation.y = car.heading; car.state = state;
    car.material.color.setHex(state.kind === 'arrived' ? 0x737b7c : 0xe6eeee);
    car.ringMaterial.color.copy(state.kind === 'waiting' ? new THREE.Color(0xffb044) : car.color);
    car.ringMaterial.opacity = state.kind === 'arrived' ? 0.16 : 0.7;
    let closest = 0, distance = Infinity;
    car.points.forEach((point, i) => { const d = point.distanceToSquared(position); if (d < distance) { distance = d; closest = i; } });
    const colors = car.path.geometry.attributes.color;
    for (let i = 0; i < car.points.length; i++) {
      const intensity = (i < closest ? 0.12 : 1) * (car.id === selectedVehicleId ? 1 : 0.25);
      colors.setXYZ(i * 2, intensity, intensity, intensity); colors.setXYZ(i * 2 + 1, intensity, intensity, intensity);
    }
    colors.needsUpdate = true;
  });
  Object.entries(v.stations).forEach(([name, material]) => {
    const charging = states.some((state) => state.node === name && state.kind === 'charging');
    const waiting = states.some((state) => state.node === name && state.kind === 'waiting');
    material.emissive.setHex(charging ? 0x00b8c7 : waiting ? 0xb86c00 : 0x000000);
  });
  if (!v.playing) { v.easeUntil = performance.now() + 800; syncLoop(v); }
  requestDraw(v);
}

function draw(v, now = performance.now()) {
  if (v.lost || !v.renderer) return;
  const dt = Math.min(0.1, Math.max(0, (now - (v.lastDraw || now)) / 1000)); v.lastDraw = now;
  const followed = v.vehicles.find((car) => car.id === v.selected) || v.vehicles[0];
  const target = followed ? followed.group.position : new THREE.Vector3();
  const heading = followed?.heading ?? Math.PI / 2;
  const forward = new THREE.Vector3(Math.sin(heading), 0, Math.cos(heading));
  const overviewScale = Math.max(1, 1.5 / v.camera.aspect);
  const desired = v.mode === 'overview' ? new THREE.Vector3(0, 83 * overviewScale, 55 * overviewScale) : target.clone().addScaledVector(forward, -12).add(new THREE.Vector3(0, 8, 0));
  const look = v.mode === 'overview' ? new THREE.Vector3(0, 0, 0) : target.clone().addScaledVector(forward, 6);
  const alpha = v.firstDraw ? 1 : 1 - Math.exp(-Math.max(dt, 0.016) * 4);
  v.camera.position.lerp(desired, alpha); v.look.lerp(look, alpha); v.camera.lookAt(v.look); v.firstDraw = false;
  v.vehicles.forEach((car) => { if (car.state?.kind === 'charging') car.ringMaterial.opacity = 0.45 + 0.25 * Math.sin(now * 0.004); });
  v.renderer.render(v.scene, v.camera);
  if (!v.playing && now > v.easeUntil) syncLoop(v);
}
function syncLoop(v) {
  const active = !v.lost && v.visible && !document.hidden && (v.playing || performance.now() < v.easeUntil);
  v.renderer.setAnimationLoop(active ? (now) => draw(v, now) : null);
}
function requestDraw(v) {
  if (v.visible && !document.hidden && !v.lost) draw(v);
}
function resize(v) {
  const width = v.container.clientWidth, height = v.container.clientHeight;
  if (!width || !height) return;
  v.camera.aspect = width / height; v.camera.updateProjectionMatrix();
  v.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, v.phone ? 1.25 : 1.5));
  v.renderer.setSize(width, height, false); requestDraw(v);
}
function mount(container, { nodePoints, edgeCurves, vehicleColors }) {
  if (view) dispose();
  const phone = window.innerWidth < 768 || matchMedia('(pointer: coarse)').matches;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: !phone }); } catch (_) { return false; }
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x0b0d10); scene.fog = new THREE.Fog(0x0b0d10, 150, 280);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 600);
  const v = { container, renderer, scene, camera, nodePoints, edgeCurves, vehicleColors, phone, staticGroup: new THREE.Group(), runGroup: new THREE.Group(), vehicles: [], selected: 0, mode: 'chase', visible: true, playing: false, lost: false, firstDraw: true, look: new THREE.Vector3(), easeUntil: 0 };
  view = v; scene.add(v.staticGroup, v.runGroup);
  scene.add(new THREE.HemisphereLight(0xddebed, 0x262a30, 2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.5); sun.position.set(-20, 50, 30); scene.add(sun);
  renderer.domElement.setAttribute('role', 'img'); renderer.domElement.setAttribute('aria-label', 'Three-dimensional recorded fleet replay. Use the fleet cards to follow a vehicle.');
  container.appendChild(renderer.domElement); makeWorld(v);
  v.onResize = () => resize(v); window.addEventListener('resize', v.onResize);
  v.onVisibility = () => { v.lastDraw = 0; syncLoop(v); requestDraw(v); }; document.addEventListener('visibilitychange', v.onVisibility);
  v.onLost = (event) => { event.preventDefault(); v.lost = true; syncLoop(v); };
  v.onRestored = () => { v.lost = false; v.lastDraw = 0; resize(v); syncLoop(v); };
  renderer.domElement.addEventListener('webglcontextlost', v.onLost); renderer.domElement.addEventListener('webglcontextrestored', v.onRestored);
  if ('IntersectionObserver' in window) { v.observer = new IntersectionObserver(([entry]) => { v.visible = entry.isIntersecting; v.lastDraw = 0; syncLoop(v); requestDraw(v); }); v.observer.observe(container); }
  resize(v); return true;
}
function setMode(mode) {
  if (!view || !['chase', 'overview'].includes(mode)) return;
  view.mode = mode; view.easeUntil = performance.now() + 800; view.lastDraw = 0; syncLoop(view); requestDraw(view);
}
function setPlaying(playing) { if (!view) return; view.playing = playing; view.lastDraw = 0; syncLoop(view); requestDraw(view); }
function dispose() {
  if (!view) return;
  const v = view; v.renderer.setAnimationLoop(null); v.observer?.disconnect();
  window.removeEventListener('resize', v.onResize); document.removeEventListener('visibilitychange', v.onVisibility);
  v.renderer.domElement.removeEventListener('webglcontextlost', v.onLost); v.renderer.domElement.removeEventListener('webglcontextrestored', v.onRestored);
  disposeTree(v.scene); v.renderer.dispose(); v.renderer.domElement.remove(); view = null;
}
window.RealityView = { mount, setRun, update, setMode, setPlaying, dispose };
