import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { createFocusPass } from './post.js';
import { chasePose, overviewPose, CHASE_TILT } from './camera.js';

// Adapted from dashsplat (Apache-2.0, Copyright 2026 Ryan Vogel), see third_party/dashsplat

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
    if (item.isInstancedMesh) item.dispose();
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
  ctx.fillStyle = '#233a46'; ctx.fillText(text, 64, 32);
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
  const merged = mergeGeometries(parts);
  parts.forEach((part) => part.dispose());
  return merged;
}

function makeWorld(v, timeline) {
  const used = new Set(timeline.flatMap((car) => car.route.slice(0, -1).map((from, i) => `${from}>${car.route[i + 1]}`)));
  const nodes = new Set(timeline.flatMap((car) => car.route));
  // Include unused alternatives only at forks that exist in this run.
  const edges = Object.entries(v.edgeCurves).filter(([key]) => {
    const [from, to] = key.split('>');
    return used.has(key) || (nodes.has('J1') && ['J1>S1', 'S1>S2', 'S2>M1', 'J1>S3', 'S3>M1'].includes(key)) ||
      (nodes.has('J2') && ['J2>S4', 'S4>S5', 'S5>M2', 'J2>S6', 'S6>M2'].includes(key));
  });
  const road = new THREE.MeshStandardMaterial({ color: 0x858b8e, roughness: 1, side: THREE.DoubleSide });
  const sideRoad = new THREE.MeshStandardMaterial({ color: 0xb6b9b7, roughness: 1, side: THREE.DoubleSide });
  const line = new THREE.MeshBasicMaterial({ color: 0xd7d9d5, side: THREE.DoubleSide });
  const dash = new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide });
  const roadSamples = [], corridors = [];
  edges.forEach(([key, curve]) => {
    const active = used.has(key), width = active ? 2.2 : 1.7;
    const points = curvePoints(curve, 64); roadSamples.push(...points); corridors.push(points);
    v.staticGroup.add(ribbon(points, width, 0.02, active ? road : sideRoad));
    for (const offset of [-width / 2 + 0.1, width / 2 - 0.1]) {
      const shifted = points.map((point, i) => {
        const a = points[Math.max(i - 1, 0)], b = points[Math.min(i + 1, points.length - 1)];
        const len = Math.hypot(b.x - a.x, b.z - a.z) || 1;
        return new THREE.Vector3(point.x - (b.z - a.z) / len * offset, 0, point.z + (b.x - a.x) / len * offset);
      });
      v.staticGroup.add(ribbon(shifted, 0.035, 0.035, line));
    }
    if (active) for (let i = 0; i < points.length - 2; i += 8) v.staticGroup.add(ribbon(points.slice(i, i + 4), 0.065, 0.04, dash));
  });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(650, 650), new THREE.MeshStandardMaterial({ color: 0xe7e3da, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.03; v.staticGroup.add(ground);
  for (const name of ['J1', 'J2', 'M1', 'M2'].filter((name) => nodes.has(name))) {
    const disc = new THREE.Mesh(new THREE.CircleGeometry(1.12, 24), road);
    disc.rotation.x = -Math.PI / 2; disc.position.copy(world(v.nodePoints[name], 0.025)); v.staticGroup.add(disc);
  }
  const bounds = new THREE.Box3().setFromPoints(roadSamples);
  v.networkBounds = bounds.clone().expandByScalar(3);
  // Hash the actual routes. Each run regenerates the same city, without map data.
  let seed = 871;
  for (const letter of timeline.map((car) => car.route.join('>')).join('|')) seed = (seed * 31 + letter.charCodeAt(0)) >>> 0;
  const random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const buildings = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.94 }), 220);
  const roofGeometry = new THREE.CylinderGeometry(0, 0.707, 1, 4); roofGeometry.rotateY(Math.PI / 4);
  const roofs = new THREE.InstancedMesh(roofGeometry, new THREE.MeshStandardMaterial({ color: 0xb7a89e, roughness: 1 }), 220);
  const palette = [0xd0c8ba, 0xc4cfd0, 0xd8c7bd, 0xc8d1bd, 0xe0d8c9, 0xb8c3ce];
  const dummy = new THREE.Object3D(), occupied = []; let placed = 0, roofCount = 0;
  function place(x, z, angle = 0) {
    const w = 1.5 + random() * 1.6, d = 1.5 + random() * 1.8, h = 0.9 + random() * 2.4;
    const radius = Math.hypot(w, d) / 2;
    // Entire footprint stays clear, including roads on the unused branches and station pads.
    if (roadSamples.some((p) => Math.hypot(p.x - x, p.z - z) < radius + 1.65) ||
        [...nodes].some((name) => world(v.nodePoints[name]).distanceTo(new THREE.Vector3(x, 0, z)) < radius + 2.4) ||
        occupied.some((p) => Math.hypot(p.x - x, p.z - z) < radius + p.radius + 0.5)) return;
    dummy.position.set(x, h / 2, z); dummy.rotation.y = angle; dummy.scale.set(w, h, d); dummy.updateMatrix();
    buildings.setMatrixAt(placed, dummy.matrix); buildings.setColorAt(placed, new THREE.Color(palette[Math.floor(random() * palette.length)]));
    occupied.push({ x, z, radius }); placed++;
    if (random() < 0.16) {
      dummy.position.y = h + 0.3; dummy.scale.set(w, 0.6, d); dummy.updateMatrix(); roofs.setMatrixAt(roofCount++, dummy.matrix);
    }
  }
  for (const points of corridors) for (let i = 3; i < points.length - 3 && placed < 160; i += 8) {
    const a = points[i - 1], b = points[i + 1], angle = Math.atan2(b.x - a.x, b.z - a.z);
    for (const side of [-1, 1]) {
      const offset = side * (4.2 + random());
      place(points[i].x + Math.cos(angle) * offset, points[i].z - Math.sin(angle) * offset, angle);
    }
  }
  const center = bounds.getCenter(new THREE.Vector3()), size = bounds.getSize(new THREE.Vector3());
  for (let tries = 0; tries < 1000 && placed < 220; tries++) {
    const angle = random() * Math.PI * 2, radius = 1.1 + random() * 0.65;
    place(center.x + Math.cos(angle) * (size.x / 2 + 10) * radius, center.z + Math.sin(angle) * (size.z / 2 + 13) * radius);
  }
  buildings.count = placed; buildings.instanceMatrix.needsUpdate = true;
  if (buildings.instanceColor) buildings.instanceColor.needsUpdate = true;
  roofs.count = roofCount; roofs.instanceMatrix.needsUpdate = true; v.staticGroup.add(buildings, roofs);
  v.stations = {};
  // Neutral station furniture. Plug counts are not supplied in the replay bundle.
  for (const name of [...nodes].filter((name) => /^S\d+$/.test(name))) {
    const group = new THREE.Group(); group.position.copy(world(v.nodePoints[name]));
    const material = new THREE.MeshStandardMaterial({ color: 0x6b9094, roughness: 0.65, emissive: 0x000000 });
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 0.12, 6), material); pad.position.y = 0.09; group.add(pad);
    const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.32, 1.1, 0.3), material); pillar.position.set(0, 0.66, -0.75); group.add(pillar);
    const sprite = label(name); sprite.position.set(0, 2.1, 0); group.add(sprite);
    v.stations[name] = material; v.staticGroup.add(group);
  }
  for (const name of ['A', 'B']) {
    const group = new THREE.Group(); group.position.copy(world(v.nodePoints[name]));
    const ring = new THREE.Mesh(new THREE.RingGeometry(1.1, 1.3, 32), new THREE.MeshBasicMaterial({ color: 0x337f99, side: THREE.DoubleSide }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.08; group.add(ring);
    const sprite = label(name); sprite.position.y = 2.5; group.add(sprite); v.staticGroup.add(group);
  }
}

function pathMaterial(color, opacity) {
  return new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(color) }, opacity: { value: opacity }, progress: { value: 0 }, fogColor: { value: new THREE.Color(0xe9e8e1) }, fogRange: { value: new THREE.Vector2(65, 230) } },
    vertexShader: `attribute float along; attribute float side; varying float pathDistance; varying float edge; varying float depth;
      void main() { pathDistance = along; edge = side; vec4 mv = modelViewMatrix * vec4(position, 1.0); depth = -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform vec3 color; uniform vec3 fogColor; uniform vec2 fogRange; uniform float opacity; uniform float progress;
      varying float pathDistance; varying float edge; varying float depth;
      void main() {
        float behind = max(0.0, progress - pathDistance);
        float alpha = opacity * exp(-behind * 0.85) * (1.0 - smoothstep(0.45, 1.0, abs(edge)));
        if (alpha < 0.004) discard;
        vec3 ink = mix(color, vec3(0.48, 0.73, 1.0), 0.15 * (1.0 - abs(edge)));
        gl_FragColor = vec4(mix(ink, fogColor, smoothstep(fogRange.x, fogRange.y, depth)), alpha);
        #include <colorspace_fragment>
      }`,
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
  });
}

function routeRibbon(points, distances, width, height, material) {
  const mesh = ribbon(points, width, height, material);
  mesh.geometry.setAttribute('along', new THREE.Float32BufferAttribute(distances.flatMap((d) => [d, d]), 1));
  mesh.geometry.setAttribute('side', new THREE.Float32BufferAttribute(points.flatMap(() => [-1, 1]), 1));
  return mesh;
}

function shadowTexture() {
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 64;
  const context = canvas.getContext('2d'), gradient = context.createRadialGradient(32, 32, 5, 32, 32, 31);
  gradient.addColorStop(0, 'rgba(30,36,40,0.35)'); gradient.addColorStop(1, 'rgba(30,36,40,0)');
  context.fillStyle = gradient; context.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(canvas);
}

function turnChevron() {
  const shape = new THREE.Shape();
  shape.moveTo(-0.38, 0.35); shape.lineTo(0, 0.7); shape.lineTo(0.38, 0.35);
  shape.lineTo(0.38, 0.1); shape.lineTo(0, 0.44); shape.lineTo(-0.38, 0.1); shape.closePath();
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), new THREE.MeshBasicMaterial({ color: 0x2879e8, side: THREE.DoubleSide }));
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

function setRun(timeline) {
  if (!view) return;
  const v = view;
  for (const name of ['runGroup', 'staticGroup']) {
    v.scene.remove(v[name]); disposeTree(v[name]); v[name] = new THREE.Group(); v.scene.add(v[name]);
  }
  v.vehicles = []; v.firstDraw = true; makeWorld(v, timeline);
  timeline.forEach((vehicle, index) => {
    const color = new THREE.Color(v.vehicleColors[index % v.vehicleColors.length]);
    const group = new THREE.Group();
    const material = new THREE.MeshStandardMaterial({ color: 0xf1f5f6, roughness: 0.25, metalness: 0.22 });
    const car = new THREE.Mesh(carGeometry(), material); car.scale.setScalar(0.7); group.add(car);
    const glass = new THREE.Mesh(new THREE.BoxGeometry(0.61, 0.17, 0.52), new THREE.MeshStandardMaterial({ color: 0x344c5b, roughness: 0.2, metalness: 0.3 }));
    glass.position.set(0, 0.65, -0.04); group.add(glass);
    const wheels = [];
    for (const x of [-0.37, 0.37]) for (const z of [-0.47, 0.47]) {
      const wheel = new THREE.CylinderGeometry(0.16, 0.16, 0.13, 8);
      wheel.rotateZ(Math.PI / 2); wheel.translate(x, 0.17, z); wheels.push(wheel);
    }
    const tires = new THREE.Mesh(mergeGeometries(wheels), new THREE.MeshStandardMaterial({ color: 0x343a3d, roughness: 0.95 }));
    wheels.forEach((wheel) => wheel.dispose()); group.add(tires);
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 2.4), new THREE.MeshBasicMaterial({ map: shadowTexture(), transparent: true, depthWrite: false }));
    shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.055; group.add(shadow);
    const ringMaterial = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.65, depthWrite: false, side: THREE.DoubleSide });
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.8, 0.85, 32), ringMaterial); ring.rotation.x = -Math.PI / 2; ring.position.y = 0.09; group.add(ring);
    v.runGroup.add(group);
    const points = [], distances = [], segments = [], turns = [];
    let distance = 0;
    vehicle.route.slice(0, -1).forEach((from, i) => {
      const to = vehicle.route[i + 1], curve = v.edgeCurves[`${from}>${to}`];
      if (!curve) throw new Error(`Missing route edge ${from}>${to}`);
      const samples = curvePoints(curve, 48), start = distance;
      samples.forEach((point, j) => {
        if (j === 0 && points.length) return;
        if (points.length) distance += points[points.length - 1].distanceTo(point);
        points.push(point); distances.push(distance);
      });
      const cumulative = [0];
      for (let j = 1; j < samples.length; j++) cumulative.push(cumulative[j - 1] + samples[j].distanceTo(samples[j - 1]));
      segments.push({ from, to, start, cumulative, curve: new THREE.CubicBezierCurve3(...curve.map((p) => world(p))) });
      if (['J1', 'J2'].includes(from)) {
        const mesh = turnChevron(); mesh.position.copy(world(v.nodePoints[from], 1.5));
        const tangent = samples[5].clone().sub(samples[0]); mesh.rotation.z = -Math.atan2(tangent.x, -tangent.z);
        v.runGroup.add(mesh); turns.push({ mesh, node: from, passedAt: Number(vehicle.departure[from] ?? vehicle.arrival[from]) });
      }
    });
    const path = routeRibbon(points, distances, 0.7, 0.075 + index * 0.003, pathMaterial(0x3b8cff, 0.85));
    const halo = routeRibbon(points, distances, 1.22, 0.07 + index * 0.003, pathMaterial(0x3b8cff, 0.2));
    const thin = routeRibbon(points, distances, 0.09, 0.065 + index * 0.003, pathMaterial(color, 0.38));
    v.runGroup.add(halo, path, thin);
    v.vehicles.push({ id: vehicle.vehicle_id, vehicle, group, material, ringMaterial, path, halo, thin, segments, turns, heading: Math.PI / 2, state: null, color });
  });
  resize(v); requestDraw(v);
}

function update(states, selectedVehicleId, timeMinutes) {
  if (!view) return;
  const v = view;
  if (timeMinutes < v.time || Math.abs(timeMinutes - v.time) > 20) v.firstDraw = true;
  v.selected = selectedVehicleId; v.time = timeMinutes;
  v.vehicles.forEach((car, index) => {
    const state = states[index]; if (!state) return;
    const vehicle = car.vehicle, position = world(state.point);
    const segment = state.kind === 'driving' ? car.segments.find((part) => part.from === state.from && part.to === state.to) :
      car.segments.find((part) => part.to === state.node) || car.segments[0];
    let fraction = state.kind === 'arrived' ? 1 : 0;
    if (state.kind === 'driving') {
      const start = Number(vehicle.departure[state.from] ?? vehicle.arrival[state.from]);
      const end = Number(vehicle.arrival[state.to]);
      fraction = end > start ? clamp((timeMinutes - start) / (end - start), 0, 1) : 1;
    } else if (state.node !== vehicle.route[0]) fraction = 1;
    if (segment) {
      const tangent = segment.curve.getTangent(fraction);
      car.heading = Math.atan2(tangent.x, tangent.z);
    }
    car.group.position.copy(position); car.group.rotation.y = car.heading; car.state = state;
    car.material.color.setHex(state.kind === 'arrived' ? 0xb2bec1 : 0xf1f5f6);
    car.ringMaterial.color.setHex(state.kind === 'waiting' ? 0xc98b33 : car.color.getHex());
    car.ringMaterial.opacity = state.kind === 'arrived' ? 0.2 : 0.65;
    const selected = car.id === selectedVehicleId;
    car.path.visible = car.halo.visible = selected; car.thin.visible = !selected;
    const step = Math.min(47, Math.floor(fraction * 48)), blend = fraction * 48 - step;
    const progress = segment ? segment.start + THREE.MathUtils.lerp(segment.cumulative[step], segment.cumulative[step + 1], blend) : 0;
    for (const mesh of [car.path, car.halo, car.thin]) mesh.material.uniforms.progress.value = progress;
    car.turns.forEach((turn) => { turn.mesh.visible = selected && timeMinutes <= turn.passedAt; });
  });
  Object.entries(v.stations).forEach(([name, material]) => {
    const charging = states.some((state) => state.node === name && state.kind === 'charging');
    const waiting = states.some((state) => state.node === name && state.kind === 'waiting');
    material.emissive.setHex(charging ? 0x176c64 : waiting ? 0x644419 : 0x000000);
  });
  if (!v.playing) { v.easeUntil = performance.now() + 800; syncLoop(v); }
  requestDraw(v);
}

function draw(v, now = performance.now(), fromLoop = false) {
  if (v.lost || !v.renderer) return;
  const started = performance.now();
  const frameMs = v.lastLoop ? now - v.lastLoop : 0;
  if (fromLoop) {
    v.lastLoop = now;
    v.slowFrames = frameMs > 20 ? v.slowFrames + 1 : 0;
    if (v.focus && v.slowFrames >= 30) { v.focus.dispose(); v.focus = null; }
  }
  const dt = Math.min(0.1, Math.max(0, (now - (v.lastDraw || now)) / 1000)); v.lastDraw = now;
  const followed = v.vehicles.find((car) => car.id === v.selected) || v.vehicles[0];
  const target = followed ? followed.group.position : new THREE.Vector3();
  const heading = followed?.heading ?? Math.PI / 2;
  const delta = Math.atan2(Math.sin(heading - v.heading), Math.cos(heading - v.heading));
  const alpha = v.firstDraw ? 1 : 1 - Math.exp(-Math.max(dt, 0.001) * 8);
  v.heading = v.firstDraw ? heading : v.heading + delta * alpha;
  v.speed = THREE.MathUtils.lerp(v.speed, followed?.state?.speed || 0, v.firstDraw ? 1 : 1 - Math.exp(-dt / 1.2));
  const pose = v.mode === 'overview' && v.overview ? v.overview : chasePose(target, v.heading, v.speed, v.camera.aspect);
  // Camera position follows replay positions directly; only yaw and pull-back need temporal smoothing.
  // This keeps rapid replay rates from leaving the car outside the frame.
  v.camera.position.copy(pose.position); v.look.copy(pose.look); v.camera.lookAt(v.look);
  if (v.mode === 'chase') v.camera.rotateX(CHASE_TILT);
  v.firstDraw = false;
  const overviewDistance = pose.position.distanceTo(pose.look);
  v.scene.fog.near = v.mode === 'overview' ? Math.max(65, overviewDistance * 0.85) : 65;
  v.scene.fog.far = v.mode === 'overview' ? overviewDistance + 180 : 230;
  v.vehicles.forEach((car) => {
    for (const mesh of [car.path, car.halo, car.thin]) mesh.material.uniforms.fogRange.value.set(v.scene.fog.near, v.scene.fog.far);
    if (car.state?.kind === 'charging') car.ringMaterial.opacity = 0.45 + 0.2 * Math.sin(now * 0.004);
    car.turns.forEach((turn, i) => { turn.mesh.position.y = 1.5 + (v.playing ? 0.12 * Math.sin(now * 0.0018 + i) : 0); });
  });
  if (v.focus) v.focus.render(v.renderer, v.scene, v.camera);
  else v.renderer.render(v.scene, v.camera);
  // Also catch expensive work when draws are driven by scrubbing instead of the animation loop.
  if (v.focus) {
    v.costlyDraws = performance.now() - started > 20 ? v.costlyDraws + 1 : 0;
    if (v.costlyDraws >= 30) { v.focus.dispose(); v.focus = null; }
  }
  if (!v.playing && now > v.easeUntil) syncLoop(v);
}

function syncLoop(v) {
  const active = !v.lost && v.visible && !document.hidden && (v.playing || performance.now() < v.easeUntil);
  if (active === v.loopActive) return;
  v.loopActive = active; v.lastLoop = 0;
  v.renderer.setAnimationLoop(active ? (now) => draw(v, now, true) : null);
}
function requestDraw(v) {
  if (v.visible && !document.hidden && !v.lost && !v.loopActive) draw(v);
}
function resize(v) {
  const width = v.container.clientWidth, height = v.container.clientHeight;
  if (!width || !height) return;
  v.phone = window.innerWidth <= 700 || matchMedia('(pointer: coarse)').matches;
  if (v.phone && v.focus) { v.focus.dispose(); v.focus = null; }
  v.camera.aspect = width / height; v.camera.updateProjectionMatrix();
  v.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, v.phone ? 1.25 : 1.5));
  v.renderer.setSize(width, height, false);
  if (v.focus) v.focus.resize(Math.round(width * v.renderer.getPixelRatio()), Math.round(height * v.renderer.getPixelRatio()));
  if (v.networkBounds) {
    const frame = v.container.getBoundingClientRect();
    const heroTop = v.container.closest('.hero').querySelector('.hero-top');
    const header = heroTop.getBoundingClientRect();
    const hud = v.container.closest('.map-frame').querySelector('.reality-hud').getBoundingClientRect();
    const bottom = hud.height ? hud.top - frame.top - 18 : height - 85;
    let safe = { left: 30, right: width - 30, top: 28, bottom };
    if (header.bottom > frame.top && header.top < frame.bottom) {
      const title = heroTop.firstElementChild.getBoundingClientRect();
      const metrics = heroTop.lastElementChild.getBoundingClientRect();
      const below = { ...safe, top: header.bottom - frame.top + 16 };
      const beside = { ...safe, left: title.right - frame.left + 16, top: metrics.bottom - frame.top + 16 };
      const network = v.networkBounds.getSize(new THREE.Vector3());
      const score = (rect) => Math.min((rect.right - rect.left) / network.x, (rect.bottom - rect.top) / (network.z * 0.84 + 5));
      safe = score(below) >= score(beside) ? below : beside;
    }
    v.overview = overviewPose(v.networkBounds, width, height, safe);
  }
  v.firstDraw = true; requestDraw(v);
}
function mount(container, { nodePoints, edgeCurves, vehicleColors }) {
  if (view) dispose();
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  const phone = window.innerWidth <= 700 || matchMedia('(pointer: coarse)').matches;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: !phone }); } catch (_) { return false; }
  const scene = new THREE.Scene();
  const sky = document.createElement('canvas'); sky.width = 2; sky.height = 128;
  const context = sky.getContext('2d'), gradient = context.createLinearGradient(0, 0, 0, 128);
  gradient.addColorStop(0, '#bed5e5'); gradient.addColorStop(0.3, '#e9e8e1'); gradient.addColorStop(1, '#e9e8e1');
  context.fillStyle = gradient; context.fillRect(0, 0, 2, 128);
  scene.background = new THREE.CanvasTexture(sky); scene.background.colorSpace = THREE.SRGBColorSpace;
  scene.fog = new THREE.Fog(0xe9e8e1, 65, 230);
  const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 600);
  const v = { container, renderer, scene, camera, nodePoints, edgeCurves, vehicleColors, phone, staticGroup: new THREE.Group(), runGroup: new THREE.Group(), vehicles: [], selected: 0, mode: 'chase', visible: true, playing: false, lost: false, firstDraw: true, look: new THREE.Vector3(), easeUntil: 0, heading: Math.PI / 2, speed: 0, time: 0, slowFrames: 0, costlyDraws: 0, loopActive: false, focus: phone ? null : createFocusPass() };
  view = v; scene.add(v.staticGroup, v.runGroup);
  scene.add(new THREE.HemisphereLight(0xe3efff, 0xb1a390, 2.1));
  const sun = new THREE.DirectionalLight(0xffefd5, 2.2); sun.position.set(-20, 50, 30); scene.add(sun);
  renderer.domElement.setAttribute('role', 'img'); renderer.domElement.setAttribute('aria-label', 'Three-dimensional recorded fleet replay. Use the fleet cards to follow a vehicle.');
  container.appendChild(renderer.domElement);
  v.onResize = () => resize(v); window.addEventListener('resize', v.onResize);
  v.onVisibility = () => { v.lastDraw = 0; syncLoop(v); requestDraw(v); }; document.addEventListener('visibilitychange', v.onVisibility);
  v.onLost = (event) => { event.preventDefault(); v.lost = true; container.closest('.hero').classList.add('reality-context-lost'); syncLoop(v); };
  v.onRestored = () => { v.lost = false; container.closest('.hero').classList.remove('reality-context-lost'); v.lastDraw = 0; resize(v); syncLoop(v); };
  renderer.domElement.addEventListener('webglcontextlost', v.onLost); renderer.domElement.addEventListener('webglcontextrestored', v.onRestored);
  if ('IntersectionObserver' in window) { v.observer = new IntersectionObserver(([entry]) => { v.visible = entry.isIntersecting; v.lastDraw = 0; syncLoop(v); requestDraw(v); }); v.observer.observe(container); }
  if ('ResizeObserver' in window) {
    v.resizeObserver = new ResizeObserver(() => resize(v));
    for (const element of [container, container.closest('.hero').querySelector('.hero-top'), container.closest('.map-frame').querySelector('.reality-hud')]) v.resizeObserver.observe(element);
  }
  resize(v); return true;
}
function setMode(mode) {
  if (!view || !['chase', 'overview'].includes(mode)) return;
  view.mode = mode; resize(view); view.easeUntil = performance.now() + 800; view.lastDraw = 0; syncLoop(view); requestDraw(view);
}
function setPlaying(playing) { if (!view) return; view.playing = playing; view.lastDraw = 0; syncLoop(view); requestDraw(view); }
function dispose() {
  if (!view) return;
  const v = view; v.renderer.setAnimationLoop(null); v.observer?.disconnect(); v.resizeObserver?.disconnect();
  window.removeEventListener('resize', v.onResize); document.removeEventListener('visibilitychange', v.onVisibility);
  v.renderer.domElement.removeEventListener('webglcontextlost', v.onLost); v.renderer.domElement.removeEventListener('webglcontextrestored', v.onRestored);
  v.focus?.dispose(); v.scene.background?.dispose(); disposeTree(v.scene);
  v.container.closest('.hero').classList.remove('reality-context-lost'); v.renderer.dispose(); v.renderer.domElement.remove(); view = null;
}
window.RealityView = { mount, setRun, update, setMode, setPlaying, dispose };
