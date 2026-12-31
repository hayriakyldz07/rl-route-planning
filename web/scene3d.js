// The 3D view of the maze: walls, value tiles and the greedy route are all blocks.
// Drawing only. app.js decides what to show; the learning code (routeplan.js) knows nothing of it.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { RoundedBoxGeometry } from "./vendor/RoundedBoxGeometry.js";

const WALL_H = 0.7, FLOOR_H = 0.1, VALUE_H = 0.42, ROUTE_H = 0.26;
const HOME = { azimuth: 0.32, polar: 0.72 };
const TOP = { azimuth: 0, polar: 0.001 };
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)");

const HIDDEN = new THREE.Matrix4().makeScale(0, 0, 0);

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const easeOut = (t) => 1 - (1 - t) ** 3;
/** Falls, then two small bounces: a block landing. */
function land(t) {
  if (t < 0.6) return (t / 0.6) ** 2;
  if (t < 0.85) return 1 - 0.09 * (1 - ((t - 0.725) / 0.125) ** 2);
  return 1 - 0.02 * (1 - ((t - 0.925) / 0.075) ** 2);
}

/** A unit block standing on y = 0, so scaling y grows it upwards. */
function block(width, radius) {
  return new RoundedBoxGeometry(width, 1, width, 2, radius).translate(0, 0.5, 0);
}

function letterSprite(letter, background) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  g.fillStyle = background;
  g.beginPath();
  g.arc(64, 64, 58, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = "#ffffff";
  g.font = "700 80px system-ui, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(letter, 64, 69);
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false }));
}

function makeAgent() {
  const agent = new THREE.Group();
  const body = new THREE.Mesh(new RoundedBoxGeometry(0.5, 0.5, 0.5, 3, 0.12).translate(0, 0.25, 0),
    new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.4 }));
  body.castShadow = true;
  agent.add(body);
  const eye = new THREE.SphereGeometry(0.055, 12, 10);
  const ink = new THREE.MeshBasicMaterial({ color: "#191919" });
  for (const x of [-0.11, 0.11]) {
    const e = new THREE.Mesh(eye, ink);
    e.position.set(x, 0.31, 0.24);
    agent.add(e);
  }
  return agent;
}

/** Throws when WebGL is not available; app.js then falls back to the flat grid. */
export function createScene(box, { wallColor, routeColor, goalColor, trailColor, onHover }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const canvas = renderer.domElement;
  box.prepend(canvas); // first, so the buttons and the tooltip stay on top

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 500);
  scene.add(new THREE.HemisphereLight("#ffffff", "#d5dae4", 1.75));
  const sun = new THREE.DirectionalLight("#ffffff", 1.45);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = 0.03;
  scene.add(sun, sun.target);

  // A plain wheel scrolls the page; ctrl/cmd + wheel (and trackpad pinch) zooms.
  box.addEventListener("wheel", (e) => { if (!e.ctrlKey && !e.metaKey) e.stopPropagation(); }, { capture: true });
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false;
  controls.maxPolarAngle = 1.35;
  canvas.style.touchAction = "pan-y"; // a vertical swipe still scrolls the page on phones

  let world = null, tween = null, homeDist = 20, lastT = 0, frameId = 0, onScreen = true;

  // --- camera -------------------------------------------------------------------------------------

  function placeCamera({ azimuth, polar, dist }) {
    camera.position.setFromSphericalCoords(dist, polar, azimuth);
    camera.lookAt(0, 0, 0);
    camera.updateMatrixWorld();
  }

  /** The closest distance from which the whole maze is inside the picture. */
  function fitDistance(view) {
    const half = world.n / 2 + 0.6, p = new THREE.Vector3();
    for (let dist = world.n; dist < world.n * 12; dist *= 1.03) {
      placeCamera({ ...view, dist });
      const fits = [-half, half].every((x) => [-half, half].every((z) => [0, 1].every((y) => {
        p.set(x, y, z).project(camera);
        return Math.abs(p.x) < 0.95 && Math.abs(p.y) < 0.93;
      })));
      if (fits) return dist;
    }
    return world.n * 12;
  }

  function currentView() {
    const s = new THREE.Spherical().setFromVector3(camera.position);
    return { azimuth: s.theta, polar: s.phi, dist: s.radius };
  }

  function moveTo(view, from = currentView(), ms = 900) {
    if (REDUCED.matches) {
      tween = null;
      placeCamera(view);
    } else {
      tween = { from, to: view, t: 0, ms };
    }
    wake();
  }

  function setView(name) {
    if (!world) return;
    const from = currentView(), view = name === "top" ? TOP : HOME;
    const dist = fitDistance(view);
    placeCamera(from);
    world.view = name;
    moveTo({ ...view, dist }, from);
  }

  function zoom(factor) {
    const v = currentView();
    moveTo({ ...v, dist: Math.min(homeDist * 2, Math.max(homeDist * 0.25, v.dist * factor)) }, v, 250);
  }

  controls.addEventListener("start", () => { tween = null; });
  controls.addEventListener("change", () => wake());

  // --- world --------------------------------------------------------------------------------------

  function dispose(w) {
    scene.remove(w.group);
    w.group.traverse((o) => {
      o.geometry?.dispose();
      o.material?.map?.dispose();
      o.material?.dispose();
      if (o.isInstancedMesh) o.dispose();
    });
  }

  function setMaze(maze) {
    if (world) dispose(world);
    const n = maze.w, N = maze.nCells, group = new THREE.Group();
    const cells = [], walls = [];
    for (let s = 0; s < N; s++) (maze.walls[s] ? walls : cells).push(s);

    const instanced = (geometry, material, count) => {
      const m = new THREE.InstancedMesh(geometry, material, count);
      m.castShadow = m.receiveShadow = true;
      m.frustumCulled = false;
      m.boundingSphere = new THREE.Sphere(new THREE.Vector3(), n * 2); // blocks move: keep raycasts valid
      group.add(m);
      return m;
    };
    const std = (color, roughness = 0.75) => new THREE.MeshStandardMaterial({ color, roughness });
    const wallMesh = instanced(block(0.96, 0.05), std(wallColor), walls.length);
    const tileMesh = instanced(block(0.94, 0.04), std("#ffffff"), cells.length);
    const routeMesh = instanced(block(0.78, 0.08), std(routeColor, 0.45), cells.length);
    const trailMesh = instanced(block(0.5, 0.05), std(trailColor, 0.5), cells.length);
    cells.forEach((s, i) => trailMesh.setMatrixAt(i, HIDDEN));

    const plinth = new THREE.Mesh(new RoundedBoxGeometry(n + 0.7, 0.4, n + 0.7, 3, 0.15).translate(0, -0.2, 0), std("#ffffff"));
    plinth.receiveShadow = true;
    const agent = makeAgent();
    agent.visible = false;
    const labelSize = Math.max(0.95, n / 17);
    const labels = [[maze.start, "S", wallColor], [maze.goal, "G", goalColor]].map(([cell, letter, color]) => {
      const sprite = letterSprite(letter, color);
      sprite.scale.setScalar(labelSize);
      sprite.renderOrder = 2;
      group.add(sprite);
      return { cell, sprite };
    });
    group.add(plinth, agent);
    scene.add(group);

    const slot = new Int32Array(N).fill(-1);
    cells.forEach((s, i) => (slot[s] = i));
    world = {
      maze, n, group, cells, walls, slot, wallMesh, tileMesh, routeMesh, trailMesh, agent, labels, labelSize,
      age: 0, view: "home", settled: false,
      h: new Float32Array(N), hTo: new Float32Array(N).fill(FLOOR_H),
      col: cells.map(() => new THREE.Color("#f1f1f1")), colTo: cells.map(() => new THREE.Color("#f1f1f1")),
      on: new Uint8Array(N), prog: new Float32Array(N), delay: new Float32Array(N),
      walk: null, walkT: 0, attempt: null, seen: new Uint8Array(N),
    };

    const d = n * 0.9;
    sun.position.set(-d * 0.55, d * 1.3, d * 0.45);
    Object.assign(sun.shadow.camera, { left: -d, right: d, top: d, bottom: -d, near: 0.1, far: d * 4 });
    sun.shadow.camera.updateProjectionMatrix();

    resize();
    if (!REDUCED.matches) {
      moveTo({ ...HOME, dist: homeDist }, { azimuth: HOME.azimuth + 0.5, polar: 0.95, dist: homeDist * 1.25 }, 1400);
      placeCamera(tween.from);
    }
    wake();
  }

  const X = (s) => (s % world.n) - (world.n - 1) / 2;
  const Z = (s) => Math.floor(s / world.n) - (world.n - 1) / 2;

  /**
   * One snapshot: `tiles[s]` = { color, level } (level 0..1 raises the block, null = flat).
   * `build` lays the route again from S, block by block; `walk` sends the agent along it.
   * `attempt` = { path, seconds, onStep } replays one training episode: the agent runs it and
   * leaves a trail block on every cell it visits.
   */
  function setFrame({ tiles, path = null, build = false, walk = false, attempt = null }) {
    const w = world;
    for (const s of w.cells) {
      const { color, level } = tiles(s);
      w.colTo[w.slot[s]].set(color);
      w.hTo[s] = level === null ? FLOOR_H : FLOOR_H + 0.03 + VALUE_H * clamp01(level);
    }
    const order = path ? [...new Set(path)].filter((s) => s !== w.maze.goal) : []; // G keeps its own block
    const wanted = new Set(order);
    for (const s of w.cells) {
      if (!wanted.has(s) || build) w.on[s] = 0;
      if (build) w.prog[s] = 0;
    }
    const gap = build ? Math.min(0.06, 2.4 / Math.max(1, order.length)) : 0;
    order.forEach((s, i) => {
      if (!w.on[s]) w.delay[s] = i * gap;
      w.on[s] = 1;
    });
    w.walk = walk && path && path.length > 1 ? path : null;
    w.walkT = build ? -(order.length * gap + 0.5) : 0;
    w.attempt = attempt && { ...attempt, at: 0, started: performance.now() };
    w.seen.fill(0);
    w.settled = false;
    wake();
  }

  // --- animation ----------------------------------------------------------------------------------

  const M = new THREE.Matrix4(), Q0 = new THREE.Quaternion(), P = new THREE.Vector3(), S = new THREE.Vector3();
  const put = (mesh, i, x, y, z, w, h) => mesh.setMatrixAt(i, M.compose(P.set(x, y, z), Q0, S.set(w, h, w)));

  /** Moves every block towards its target; returns true while something still moves. */
  function stepBlocks(dt) {
    const w = world, still = REDUCED.matches;
    let moving = false;
    w.age += dt;
    const k = still ? 1 : 1 - Math.exp(-dt * 10);
    // Blocks rise in a wave that starts at S.
    const rise = (s) => {
      if (still) return 1;
      const t = clamp01((w.age - (0.9 * (s % w.n + Math.floor(s / w.n))) / (2 * w.n)) / 0.5);
      if (t < 1) moving = true;
      return easeOut(t);
    };
    w.walls.forEach((s, i) => put(w.wallMesh, i, X(s), 0, Z(s), 1, Math.max(0.001, WALL_H * rise(s))));
    w.cells.forEach((s, i) => {
      const dh = w.hTo[s] - w.h[s];
      if (Math.abs(dh) > 0.002) moving = true;
      w.h[s] = Math.abs(dh) > 0.002 ? w.h[s] + dh * k : w.hTo[s];
      const a = w.col[i], b = w.colTo[i];
      if (Math.abs(a.r - b.r) + Math.abs(a.g - b.g) + Math.abs(a.b - b.b) > 0.004) {
        moving = true;
        a.lerp(b, k);
      } else a.copy(b);
      w.tileMesh.setColorAt(i, a);
      const h = Math.max(0.001, w.h[s] * rise(s));
      put(w.tileMesh, i, X(s), 0, Z(s), 1, h);

      if (w.on[s] && w.prog[s] < 1) {
        if (w.delay[s] > 0 && !still) w.delay[s] -= dt;
        else w.prog[s] = still ? 1 : Math.min(1, w.prog[s] + dt / 0.55);
        moving = true;
      } else if (!w.on[s] && w.prog[s] > 0) {
        w.prog[s] = still ? 0 : Math.max(0, w.prog[s] - dt / 0.2);
        moving = true;
      }
      const p = w.prog[s];
      const size = w.on[s] ? clamp01(p * 5) : p; // lands when added, shrinks when removed
      const y = h + (w.on[s] ? (1 - land(p)) * 3 : 0);
      put(w.routeMesh, i, X(s), y, Z(s), Math.max(0.0001, size), Math.max(0.0001, ROUTE_H * size));
    });
    for (const m of [w.wallMesh, w.tileMesh, w.routeMesh]) m.instanceMatrix.needsUpdate = true;
    w.tileMesh.instanceColor.needsUpdate = true;
    for (const { cell, sprite } of w.labels) {
      sprite.position.set(X(cell), w.h[cell] + ROUTE_H + 0.55 + w.labelSize * 0.5, Z(cell));
    }
    return moving;
  }

  const surface = (s) => world.h[s] + ROUTE_H * clamp01(world.prog[s]);

  function drawTrail() {
    const w = world;
    w.cells.forEach((s, i) => {
      if (w.seen[s] && s !== w.maze.goal) put(w.trailMesh, i, X(s), w.h[s], Z(s), 1, 0.1);
      else w.trailMesh.setMatrixAt(i, HIDDEN);
    });
    w.trailMesh.instanceMatrix.needsUpdate = true;
  }

  /** Runs a training episode in fast motion (wall-clock time, so app.js can wait for it). */
  function stepAttempt() {
    const w = world, { path, seconds, started, onStep } = w.attempt, last = path.length - 1;
    const t = REDUCED.matches ? last : Math.min(1, (performance.now() - started) / 1000 / seconds) * last;
    const i = Math.floor(t), f = t - i;
    for (let k = w.attempt.at; k <= i; k++) w.seen[path[k]] = 1;
    w.attempt.at = i;
    const a = path[i], b = path[Math.min(last, i + 1)];
    const hop = last / seconds < 40 ? 0.25 * Math.sin(Math.PI * f) : 0; // too fast to hop: glide
    w.agent.position.set(X(a) + (X(b) - X(a)) * f, w.h[a] + (w.h[b] - w.h[a]) * f + 0.1 + hop, Z(a) + (Z(b) - Z(a)) * f);
    if (a !== b) w.agent.rotation.y = Math.atan2(X(b) - X(a), Z(b) - Z(a));
    w.agent.scale.setScalar(Math.max(1, w.n / 20));
    onStep(i, i === last);
    return i < last;
  }

  /** The agent hops from block to block, cheers at G, then starts again. */
  function stepAgent(dt) {
    const w = world, path = w.walk;
    w.agent.visible = Boolean(path || w.attempt);
    if (w.attempt) return stepAttempt();
    if (!path) return false;
    const last = path.length - 1;
    if (REDUCED.matches) {
      w.agent.position.set(X(path[last]), surface(path[last]), Z(path[last]));
      return false;
    }
    w.walkT += dt;
    const hop = Math.min(0.24, Math.max(0.09, 9 / last));
    const t = Math.max(0, w.walkT) / hop;
    const i = Math.min(last, Math.floor(t)), f = i === last ? 0 : t - i;
    const a = path[i], b = path[Math.min(last, i + 1)];
    let y = surface(a) + (surface(b) - surface(a)) * f + 0.32 * Math.sin(Math.PI * f);
    if (i === last) {
      const rest = (t - last) * hop;
      y += 0.5 * Math.abs(Math.sin(rest * 5)) * Math.max(0, 1 - rest / 1.9);
      if (rest > 2.6) w.walkT = -0.4;
    }
    w.agent.position.set(X(a) + (X(b) - X(a)) * f, y, Z(a) + (Z(b) - Z(a)) * f);
    if (a !== b) {
      const target = Math.atan2(X(b) - X(a), Z(b) - Z(a)), now = w.agent.rotation.y;
      const turn = Math.atan2(Math.sin(target - now), Math.cos(target - now));
      w.agent.rotation.y = now + turn * Math.min(1, dt * 18);
    }
    const size = Math.max(1, w.n / 20); // stays visible on the 31x31 maze
    w.agent.scale.setScalar(size);
    return true;
  }

  function tick(now) {
    frameId = 0;
    const dt = Math.min(0.05, (now - lastT) / 1000);
    lastT = now;
    let busy = false;
    if (tween) {
      tween.t = Math.min(1, tween.t + (dt * 1000) / tween.ms);
      const e = easeOut(tween.t), { from, to } = tween;
      const mix = (key) => from[key] + (to[key] - from[key]) * e;
      placeCamera({ azimuth: mix("azimuth"), polar: mix("polar"), dist: mix("dist") });
      if (tween.t === 1) tween = null;
      busy = true;
    }
    if (!world.settled) {
      world.settled = !stepBlocks(dt);
      busy = true;
    }
    busy = stepAgent(dt) || busy;
    drawTrail();
    renderer.render(scene, camera);
    if (busy) wake();
  }

  /** Renders only while something moves and the picture is on screen. */
  function wake() {
    if (frameId || !world || !onScreen) return;
    if (performance.now() - lastT > 100) lastT = performance.now();
    frameId = requestAnimationFrame(tick);
  }

  function resize() {
    const width = box.clientWidth, height = box.clientHeight;
    if (!width || !height || !world) return;
    renderer.setSize(width, height);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    tween = null;
    homeDist = fitDistance(HOME);
    controls.minDistance = homeDist * 0.25;
    controls.maxDistance = homeDist * 2;
    const view = world.view === "top" ? TOP : HOME;
    placeCamera({ ...view, dist: fitDistance(view) });
    wake();
  }
  const sizeObserver = new ResizeObserver(() => {
    const size = renderer.getSize(new THREE.Vector2());
    if (size.x !== box.clientWidth || size.y !== box.clientHeight) resize();
  });
  sizeObserver.observe(box);
  const viewObserver = new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; wake(); });
  viewObserver.observe(box);

  // --- hover --------------------------------------------------------------------------------------

  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  function hover(e) {
    if (!world || (e.buttons && e.type === "pointermove")) return onHover(null);
    const r = canvas.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    mouse.set((x / r.width) * 2 - 1, 1 - (y / r.height) * 2);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects([world.tileMesh, world.routeMesh, world.trailMesh, world.wallMesh], false)[0];
    if (!hit || hit.object === world.wallMesh) return onHover(null);
    onHover(world.cells[hit.instanceId], x, y);
  }
  canvas.addEventListener("pointermove", hover);
  canvas.addEventListener("pointerdown", hover);
  canvas.addEventListener("pointerleave", () => onHover(null));

  return { setMaze, setFrame, setView, zoom };
}
