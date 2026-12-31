// The demo page (same flow as dashboard/pages/1_🎬_Demo.py): pick size and loops, generate a
// maze, train in the browser, then replay the snapshots in 3D and show the film strip.
import {
  SIZES, LOOPS, DEMO_EPISODES, MAZE_SEED_RANGE, makeMaze, shortestPathLength, freeCells,
  Trainer, filmFrames, updatedMask, maxQ, valueNorm,
} from "./routeplan.js";

const $ = (id) => document.getElementById(id);
const ROUTE = "#f47230", UNVISITED = "#dcdcdc", GOAL = "#1f9d55", TRAIL = "#ffc629", WALL = "#434a5a", FREE = "#f1f1f1";
const RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]; // plots.SEQ_BLUE
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)");

const state = { size: 15, loop: 0.05, seed: 1, maze: null, run: null, runKey: null, playing: null, training: null, q: null };
let scene = null; // stays null without WebGL: the flat grid is drawn instead

const num = (x) => x.toLocaleString("en");
const show = (id, on) => $(id).classList.toggle("hidden", !on);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// --- colours ---------------------------------------------------------------------------------------

const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const RAMP_RGB = RAMP.map(hexRgb);
function ramp(t) {
  t = Math.min(1, Math.max(0, t)) * (RAMP.length - 1);
  const i = Math.min(RAMP.length - 2, Math.floor(t)), f = t - i;
  const [a, b] = [RAMP_RGB[i], RAMP_RGB[i + 1]];
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",")})`;
}

/** Colour and height of every free cell: { color, level }, level = null for flat cells. */
function tileStyle(maze, q, norm) {
  const mask = q ? updatedMask(maze, q) : null;
  return (s) => {
    if (s === maze.goal) return { color: GOAL, level: 1 };
    if (!q) return { color: FREE, level: null };
    if (!mask[s]) return { color: UNVISITED, level: null };
    const level = (maxQ(q, s) - norm.vmin) / (norm.vmax - norm.vmin);
    return { color: ramp(level), level };
  };
}

// --- flat grid (film strip, and the main view without WebGL) ----------------------------------------

function drawGrid(el, maze, { q = null, path = null, norm = null, size, gap }) {
  const onPath = new Set(path || []), style = tileStyle(maze, q, norm);
  el.style.gridTemplateColumns = `repeat(${maze.w}, ${size}px)`;
  el.style.gridAutoRows = `${size}px`;
  el.style.gap = `${gap}px`;
  el.style.fontSize = `${Math.max(7, size * 0.6)}px`;
  const html = [];
  for (let s = 0; s < maze.nCells; s++) {
    let bg = maze.walls[s] ? WALL : style(s).color, text = "", extra = "";
    if (onPath.has(s) && s !== maze.goal) bg = ROUTE;
    if (s === maze.start) text = "<b>S</b>";
    if (s === maze.goal) {
      text = "<b>G</b>";
      extra = "color:#fff;";
    }
    html.push(`<span style="background:${bg};${extra}">${text}</span>`);
  }
  el.innerHTML = html.join("");
}

/** Draws the main view, in 3D or flat. */
function draw({ q = null, path = null, norm = null, build = false, walk = false, attempt = null } = {}) {
  state.q = q;
  if (scene) return scene.setFrame({ tiles: tileStyle(state.maze, q, norm), path, build, walk, attempt });
  attempt?.onStep(attempt.path.length - 1, true); // the flat grid has no replay
  const n = state.maze.w, gap = n > 15 ? 1 : 3, box = $("scene");
  const size = Math.max(6, Math.min(56, Math.floor((Math.min(box.clientWidth, box.clientHeight) - 40 - gap * (n - 1)) / n)));
  drawGrid($("grid"), state.maze, { q, path, norm, size, gap });
}

function hover(s, x, y) {
  show("tip", s !== null);
  if (s === null) return;
  const { maze, q } = state, tip = $("tip");
  let text = `row ${Math.floor(s / maze.w)}, column ${s % maze.w}`;
  if (s === maze.goal) text += "\nGoal";
  else if (q) {
    const v = [0, 1, 2, 3].map((a) => q[s * 4 + a].toFixed(2));
    text += updatedMask(maze, q)[s] ? `\nQ  ↑ ${v[0]}   → ${v[1]}\n     ↓ ${v[2]}   ← ${v[3]}` : "\nnever updated";
  }
  tip.textContent = text;
  tip.style.left = `${Math.max(4, Math.min(x + 16, $("scene").clientWidth - tip.offsetWidth - 8))}px`;
  tip.style.top = `${Math.max(8, y - tip.offsetHeight - 12)}px`;
}

// --- controls --------------------------------------------------------------------------------------

function segmented(el, options, onPick) {
  for (const [label, value] of options) {
    const b = document.createElement("button");
    b.textContent = label;
    b.dataset.value = value;
    b.addEventListener("click", () => onPick(value));
    el.appendChild(b);
  }
}

function renderControls() {
  for (const [id, current] of [["size", state.size], ["loops", state.loop]]) {
    for (const b of $(id).children) b.setAttribute("aria-pressed", String(Number(b.dataset.value) === current));
  }
  $("seed").value = state.seed;
}

const key = () => `${state.size}|${state.loop}|${state.seed}`;
const episodesFor = () => DEMO_EPISODES[`${state.size}|${state.loop}`];

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const size = Number(p.get("size")), loop = Number(p.get("loops")), seed = Number(p.get("maze"));
  if (SIZES.includes(size)) state.size = size;
  if (Object.values(LOOPS).includes(loop) && p.has("loops")) state.loop = loop;
  if (Number.isInteger(seed) && seed >= MAZE_SEED_RANGE[0] && seed <= MAZE_SEED_RANGE[1]) state.seed = seed;
}

function writeHash() {
  history.replaceState(null, "", `#size=${state.size}&loops=${state.loop}&maze=${state.seed}`);
}

/** Any control changed: show the new maze, never a stale result. */
function changed() {
  stop();
  endTraining(); // a run in progress belongs to the previous maze
  renderControls();
  writeHash();
  const maze = state.maze = makeMaze(state.size, state.loop, state.seed);
  $("info").innerHTML = `<b>Maze #${state.seed}</b>, ${state.size}×${state.size}, ${freeCells(maze)} free cells. ` +
    `Shortest path (BFS): <b>${shortestPathLength(maze)} steps</b>. Training: ${num(episodesFor())} episodes.`;
  $("scene").setAttribute("aria-label", `Maze #${state.seed}, ${state.size} by ${state.size}`);
  if (scene) scene.setMaze(maze);
  if (state.run && state.runKey === key()) return showRun(false);
  ["result", "dock", "story", "film-box"].forEach((id) => show(id, false));
  draw();
}

// --- training --------------------------------------------------------------------------------------

function endTraining() {
  state.training = null;
  show("progress", false);
  ["train", "longer"].forEach((id) => ($(id).disabled = false));
}

async function train(episodes, { scroll = true } = {}) {
  stop();
  const trainer = new Trainer(state.maze, episodes);
  state.training = trainer;
  const bar = $("progress");
  show("progress", true);
  show("result", false);
  ["train", "longer"].forEach((id) => ($(id).disabled = true));
  let ms = 0; // learning time only, without the pauses that keep the page responsive
  while (!trainer.done) {
    const t0 = performance.now();
    while (!trainer.done && performance.now() - t0 < 30) trainer.run(1);
    ms += performance.now() - t0;
    bar.firstElementChild.style.width = `${(100 * trainer.ep) / episodes}%`;
    bar.lastElementChild.textContent = `Training, episode ${num(trainer.ep)} / ${num(episodes)}`;
    await sleep(0);
    if (state.training !== trainer) return; // cancelled by a new maze
  }
  endTraining();
  state.run = { ...trainer.result(), durationS: ms / 1000 };
  state.runKey = key();
  showRun(!REDUCED.matches);
  if (scroll && window.innerWidth <= 900) $("story").scrollIntoView({ behavior: REDUCED.matches ? "auto" : "smooth" });
}

// --- result, animation, film strip -------------------------------------------------------------------

function showRun(replay) {
  const run = state.run;
  const { bfsLength: bfs, length, outcome } = run;
  $("agent-steps").textContent = run.reached ? length : "–";
  $("bfs-steps").textContent = bfs;
  $("banner").dataset.outcome = outcome;
  $("banner").textContent = outcome === "optimal" ? "Shortest path found"
    : outcome === "longer" ? `${length - bfs} steps longer than the shortest path` : "The agent does not reach the goal";
  $("banner-sub").textContent = `${num(run.episodes)} episodes in ${run.durationS < 0.1 ? "< 0.1" : run.durationS.toFixed(1)} s, ` +
    `${num(run.envSteps)} environment steps, i.e. that many (s, a, r, s′) transitions collected`;
  show("note-longer", outcome === "longer");
  $("note-longer").textContent = "The maze has two routes of almost the same length. The agent rarely visited the shorter " +
    "corridor, so it picked the slightly longer route it knows well. Longer training does not fix this.";
  show("note-loop", outcome === "loop");
  $("note-loop").textContent = `The greedy policy is stuck in a loop: cut off after ${length} steps. ` +
    "The value wave has not reached S yet; the episode budget was too small for this maze.";
  show("longer", outcome === "loop");
  $("longer").textContent = `Train longer (${num(2 * run.episodes)} episodes)`;
  // While the replay runs, the result stays a surprise (on phones it would push the maze down).
  show("result", !replay || window.innerWidth <= 900);
  show("dock", true);
  show("story", true);

  state.norm = valueNorm(run);
  state.story = storyOf(run);
  const last = run.snapshots.length - 1;
  $("frame").max = last;
  $("frame").value = last;
  drawFilm();
  if (replay) play();
  else showFrame(last, { build: true });
}

/** What happened at each snapshot, in four stages (0..3) and one plain sentence. */
function storyOf(run) {
  const { snapshots, maze, bfsLength: bfs } = run;
  const first = snapshots.findIndex((s) => s.reached);
  let settled = snapshots.length;
  while (settled > 0 && snapshots[settled - 1].reached && snapshots[settled - 1].length === run.length) settled--;
  const cells = freeCells(maze) - 1;
  return snapshots.map((snap, i) => {
    // Only G gives a positive reward, so a positive value means news of G has got this far.
    let known = 0;
    for (let s = 0; s < maze.nCells; s++) if (!maze.walls[s] && s !== maze.goal && maxQ(snap.q, s) > 0) known++;
    const news = `News of G has reached <b>${known} of ${cells}</b> cells.`;
    if (snap.reached && i >= settled) {
      return [3, `The route no longer changes: <b>${snap.length} steps</b>` + (snap.length === bfs ? ", the shortest possible." : `, the shortest is ${bfs}.`)];
    }
    if (snap.reached) return [2, `${i === first ? "The values now lead all the way from S to G." : "The values lead from S to G."} Following them takes <b>${snap.length} steps</b>.`];
    if (first >= 0 && i > first) return [2, "The route broke for a moment: the agent is still exploring, and the values are still moving."];
    if (known === 0) return [0, "The agent knows nothing yet. It tries random moves and bumps into walls."];
    return [1, `${news} Each visit passes the value one cell further back, towards S.`];
  });
}

/** Mean steps per training episode, in at most 100 buckets. */
function curveOf(run) {
  const n = run.stepsLog.length, count = Math.min(100, n);
  return Array.from({ length: count }, (_, k) => {
    const part = run.stepsLog.slice(Math.floor((k * n) / count), Math.floor(((k + 1) * n) / count));
    return part.reduce((a, b) => a + b, 0) / part.length;
  });
}

/** The learning curve above the slider; the part already played is drawn strong. */
function drawCurve(i) {
  const run = state.run, svg = $("curve"), values = run.curve ??= curveOf(run);
  const width = svg.clientWidth || 600, height = 54, pad = 8, top = Math.max(...values);
  const x = (t) => pad + t * (width - 2 * pad), y = (v) => height - 3 - (v / top) * (height - 8);
  const at = i / (run.snapshots.length - 1);
  const k = Math.min(values.length - 1, Math.floor((run.snapshots[i].episode / run.episodes) * values.length));
  const line = values.map((v, j) => `${x(j / (values.length - 1)).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const bfsY = y(run.bfsLength).toFixed(1);
  svg.innerHTML = `<clipPath id="played"><rect x="0" y="-5" width="${x(at)}" height="${height + 10}"/></clipPath>` +
    `<line x1="${pad}" x2="${width - pad}" y1="${bfsY}" y2="${bfsY}" stroke="${GOAL}" stroke-width="1.5" stroke-dasharray="5 4"/>` +
    `<polyline points="${line}" fill="none" stroke="#c9ccd2" stroke-width="2"/>` +
    `<polyline points="${line}" fill="none" stroke="#1b64be" stroke-width="2.5" clip-path="url(#played)"/>` +
    `<circle cx="${x(at)}" cy="${y(values[k])}" r="5" fill="#1b64be"/>`;
  $("curve-now").innerHTML = `Steps per training episode, average: <b>${num(Math.round(values[k]))}</b>`;
}

/** Seconds the replay of one training episode takes: long searches look long, but stay watchable. */
const attemptSeconds = (snap) => Math.min(4.5, Math.max(1.6, snap.attempt.steps * 0.012)) * (Number($("speed").value) / 250) ** 0.6;

/** `attempt`: replay the training episode instead of showing the learned route. */
function showFrame(i, { build = false, attempt = !state.run.snapshots[i].reached } = {}) {
  const run = state.run, snap = run.snapshots[i];
  const route = snap.reached && !attempt;
  if (!state.playing) show("result", true);
  $("attempt").textContent = "";
  draw({
    q: snap.q, path: route ? snap.path : null, norm: state.norm, build: build && route, walk: route && !state.playing,
    attempt: attempt ? {
      path: snap.attempt.path, seconds: attemptSeconds(snap),
      onStep: (step, end) => {
        $("attempt").innerHTML = `<b>${num(step)} steps</b>` + (!end ? `attempt no. ${num(snap.episode + 1)}` : snap.attempt.success ? "reached G" : "gave up, out of steps");
      },
    } : null,
  });
  const [stage, text] = state.story[i];
  [...$("steps").children].forEach((li, k) => {
    li.className = k === stage ? "now" : k < stage ? "done" : "";
    if (k === stage) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  });
  $("story-line").innerHTML = text;
  drawCurve(i);
  const mask = updatedMask(run.maze, snap.q);
  let shown = 0, updated = 0;
  for (let s = 0; s < run.maze.nCells; s++) {
    if (run.maze.walls[s] || s === run.maze.goal) continue;
    shown++;
    updated += mask[s];
  }
  $("frame-info").innerHTML = `Episode <b>${num(snap.episode + 1)}</b> / ${num(run.episodes)}, random moves ε = ${snap.epsilon.toFixed(2)}. Updated cells: ${updated} / ${shown}`;
}

function drawFilm() {
  const run = state.run, film = $("film");
  const frames = filmFrames(run.snapshots, run.bfsLength);
  film.innerHTML = "";
  show("film-box", true); // visible first, or clientWidth is 0
  const n = run.maze.w;
  // All frames in one row when they stay readable (>= 5 px cells), otherwise wrap.
  const width = film.clientWidth || 1000;
  const oneRow = Math.floor((width - 18 * (frames.length - 1)) / frames.length / n) - 1;
  const per = oneRow >= 5 ? frames.length : Math.min(width < 600 ? 2 : 3, frames.length);
  const size = Math.max(3, Math.min(28, Math.floor((width - 18 * (per - 1)) / per / n) - 1));
  for (const { snapshot: s, label } of frames) {
    const b = document.createElement("button");
    b.style.width = `${n * size + (n - 1)}px`; // long phase labels wrap instead of widening
    b.innerHTML = `<span class="cap">${label}<small>ep ${num(s.episode + 1)}, ${s.reached ? `${s.length} steps` : "does not reach G"}</small></span>`;
    const g = document.createElement("span");
    g.className = "grid";
    drawGrid(g, run.maze, { q: s.q, path: s.reached ? s.path : null, norm: state.norm, size, gap: 1 });
    b.appendChild(g);
    b.addEventListener("click", () => {
      stop();
      const i = run.snapshots.indexOf(s);
      $("frame").value = i;
      showFrame(i, { build: true });
      $("story").scrollIntoView({ behavior: REDUCED.matches ? "auto" : "smooth" });
    });
    film.appendChild(b);
  }
}

function stop() {
  state.playing = null;
  $("play").textContent = "Play";
}

/**
 * Replays the learning. At the film strip's key moments it stops and shows the real training
 * attempt; the snapshots in between pass quickly. At the end the route is laid block by block.
 */
async function play() {
  const run = state.run, slider = $("frame"), last = run.snapshots.length - 1;
  const keys = new Set(filmFrames(run.snapshots, run.bfsLength).map((f) => run.snapshots.indexOf(f.snapshot)));
  const token = state.playing = {};
  $("play").textContent = "Pause";
  for (let i = Number(slider.value) >= last ? 0 : Number(slider.value); i < last; i++) {
    const pace = Number($("speed").value);
    slider.value = i;
    if (keys.has(i)) {
      showFrame(i, { attempt: true });
      await sleep(attemptSeconds(run.snapshots[i]) * 1000 + pace * 3);
      if (state.playing !== token) return;
      if (run.snapshots[i].reached) {
        showFrame(i, { build: true, attempt: false });
        await sleep(3000);
      }
    } else {
      showFrame(i, { attempt: false });
      await sleep(pace * 0.6);
    }
    if (state.playing !== token) return;
  }
  stop();
  slider.value = last;
  showFrame(last, { build: true });
}

// --- wiring ----------------------------------------------------------------------------------------

segmented($("size"), SIZES.map((n) => [`${n}×${n}`, n]), (v) => { state.size = v; changed(); });
segmented($("loops"), Object.entries(LOOPS), (v) => { state.loop = v; changed(); });
$("new-maze").addEventListener("click", () => {
  state.seed = MAZE_SEED_RANGE[0] + Math.floor(Math.random() * (MAZE_SEED_RANGE[1] - MAZE_SEED_RANGE[0] + 1));
  changed();
});
$("seed").addEventListener("change", (e) => {
  const v = Math.round(Number(e.target.value));
  if (Number.isFinite(v)) state.seed = Math.min(MAZE_SEED_RANGE[1], Math.max(MAZE_SEED_RANGE[0], v));
  changed();
});
$("train").addEventListener("click", () => train(episodesFor()));
$("longer").addEventListener("click", () => train(2 * state.run.episodes));
$("frame").addEventListener("input", (e) => { stop(); showFrame(Number(e.target.value)); });
$("play").addEventListener("click", () => {
  if (!state.playing) return play();
  stop();
  showFrame(Number($("frame").value)); // paused on a finished route: the agent walks it
});
$("view-home").addEventListener("click", () => scene.setView("home"));
$("view-top").addEventListener("click", () => scene.setView("top"));
$("zoom-in").addEventListener("click", () => scene.zoom(0.8));
$("zoom-out").addEventListener("click", () => scene.zoom(1.25));

let resizeTimer, lastWidth = window.innerWidth;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    const hasRun = state.run && state.runKey === key() && !state.training;
    if (hasRun) drawCurve(Number($("frame").value));
    if (hasRun && window.innerWidth !== lastWidth) drawFilm();
    lastWidth = window.innerWidth;
    if (scene) return; // the 3D view follows its box by itself
    if (hasRun) showFrame(Number($("frame").value)); else draw();
  }, 150);
});

readHash();
try {
  const { createScene } = await import("./scene3d.js");
  scene = createScene($("scene"), { wallColor: WALL, routeColor: ROUTE, goalColor: GOAL, trailColor: TRAIL, onHover: hover });
} catch (err) {
  console.warn("3D view not available, using the flat grid:", err);
  show("flat", true);
  ["views", "hint"].forEach((id) => show(id, false));
}
changed();

// The page opens by itself into the learning replay, once the maze has risen. Any control used
// before that cancels it; with reduced motion nothing starts on its own.
if (!REDUCED.matches) {
  const cancel = () => clearTimeout(autoStart);
  const autoStart = setTimeout(() => {
    ["pointerdown", "keydown"].forEach((type) => document.removeEventListener(type, cancel, true));
    train(episodesFor(), { scroll: false });
  }, 1800);
  ["pointerdown", "keydown"].forEach((type) => document.addEventListener(type, cancel, { capture: true, once: true }));
}
