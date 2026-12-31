// The demo page (same flow as dashboard/pages/1_🎬_Demo.py): pick size and loops, generate a
// maze, train in the browser, then play the snapshots and show the film strip.
import {
  SIZES, LOOPS, DEMO_EPISODES, MAZE_SEED_RANGE, makeMaze, shortestPathLength, freeCells,
  Trainer, filmFrames, updatedMask, maxQ, valueNorm,
} from "./routeplan.js";

const $ = (id) => document.getElementById(id);
const PATH_MARK = "#f47230", UNVISITED = "#dcdcdc", WALL = "#474747", FREE = "#f1f1f1";
const RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]; // plots.SEQ_BLUE

const state = { size: 15, loop: 0.05, seed: 1, run: null, runKey: null, playing: false };

// --- colours ---------------------------------------------------------------------------------------

const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const RAMP_RGB = RAMP.map(hexRgb);
function ramp(t) {
  t = Math.min(1, Math.max(0, t)) * (RAMP.length - 1);
  const i = Math.min(RAMP.length - 2, Math.floor(t)), f = t - i;
  const [a, b] = [RAMP_RGB[i], RAMP_RGB[i + 1]];
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",")})`;
}

// --- grid ------------------------------------------------------------------------------------------

/** Cell size that fits the grid in its column and, on wide screens, in the window height. */
function cellSize(n, box) {
  const gap = n > 15 ? 1 : 3;
  const width = box.clientWidth || 600;
  const top = box.getBoundingClientRect().top + window.scrollY;
  const height = window.innerWidth > 900 ? Math.max(240, window.innerHeight - Math.min(top, 330) - 24) : width;
  const fit = Math.floor((Math.min(width, height) - gap * (n - 1)) / n);
  return { size: Math.max(8, Math.min(56, fit)), gap };
}

function drawGrid(el, maze, { q = null, path = null, norm = null, size, gap }) {
  const n = maze.w;
  const onPath = new Set(path || []);
  const mask = q ? updatedMask(maze, q) : null;
  const ring = Math.max(2, Math.floor(size / 8));
  el.style.gridTemplateColumns = `repeat(${n}, ${size}px)`;
  el.style.gridAutoRows = `${size}px`;
  el.style.gap = `${gap}px`;
  el.style.fontSize = `${Math.max(9, size / 2)}px`;
  const html = [];
  for (let s = 0; s < maze.nCells; s++) {
    const r = Math.floor(s / n), c = s % n;
    let bg = FREE, fg = "#191919", text = "", title = `(${r},${c})`, extra = "";
    if (maze.walls[s]) {
      bg = WALL; title = "";
    } else if (s !== maze.goal && q) {
      const o = s * 4;
      title += `  ↑${q[o].toFixed(2)} →${q[o + 1].toFixed(2)} ↓${q[o + 2].toFixed(2)} ←${q[o + 3].toFixed(2)}`;
      if (mask[s]) {
        const shade = (maxQ(q, s) - norm.vmin) / (norm.vmax - norm.vmin);
        bg = ramp(shade);
        fg = shade > 0.55 ? "#ffffff" : "#191919";
      } else {
        bg = UNVISITED; text = "·"; title += "  (never updated)";
      }
    }
    if (onPath.has(s) && !maze.walls[s]) extra = `box-shadow:inset 0 0 0 ${ring}px ${PATH_MARK};`;
    if (s === maze.start) text = "<b>S</b>";
    if (s === maze.goal) {
      bg = "#ffffff"; fg = "#191919"; text = "<b>G</b>";
      extra += "outline:2px solid #191919;outline-offset:-2px;";
    }
    html.push(`<div title="${title}" style="background:${bg};color:${fg};${extra}">${text}</div>`);
  }
  el.innerHTML = html.join("");
}

// --- controls --------------------------------------------------------------------------------------

function segmented(el, options, current, onPick) {
  el.innerHTML = "";
  for (const [label, value] of options) {
    const b = document.createElement("button");
    b.textContent = label;
    b.setAttribute("aria-pressed", String(value === current));
    b.addEventListener("click", () => onPick(value));
    el.appendChild(b);
  }
}

function renderControls() {
  segmented($("size"), SIZES.map((n) => [`${n}×${n}`, n]), state.size, (v) => { state.size = v; changed(); });
  segmented($("loops"), Object.entries(LOOPS), state.loop, (v) => { state.loop = v; changed(); });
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
  renderControls();
  writeHash();
  const maze = makeMaze(state.size, state.loop, state.seed);
  state.maze = maze;
  $("info").innerHTML = `<b>Maze #${state.seed}</b> · ${state.size}×${state.size} · BFS shortest path ` +
    `<b>${shortestPathLength(maze)} steps</b> · free cells ${freeCells(maze)} · training ${episodesFor().toLocaleString("en")} episodes`;
  if (state.run && state.runKey === key()) return showRun();
  ["result", "anim-controls", "film-box"].forEach((id) => $(id).classList.add("hidden"));
  $("idle-hint").classList.remove("hidden");
  drawGrid($("grid"), maze, cellSize(maze.w, $("grid-box")));
}

// --- training --------------------------------------------------------------------------------------

async function train(episodes) {
  stop();
  const maze = state.maze;
  const trainer = new Trainer(maze, episodes);
  const bar = $("progress");
  bar.classList.remove("hidden");
  ["train", "new-maze", "longer"].forEach((id) => ($(id).disabled = true));
  while (!trainer.done) {
    const t0 = performance.now();
    while (!trainer.done && performance.now() - t0 < 30) trainer.run(1);
    bar.firstElementChild.style.width = `${(100 * trainer.ep) / episodes}%`;
    bar.lastElementChild.textContent = `Training… episode ${trainer.ep.toLocaleString("en")} / ${episodes.toLocaleString("en")}`;
    await new Promise((r) => setTimeout(r, 0));
  }
  state.run = trainer.result();
  state.runKey = key();
  bar.classList.add("hidden");
  ["train", "new-maze", "longer"].forEach((id) => ($(id).disabled = false));
  showRun();
}

// --- result, animation, film strip -------------------------------------------------------------------

function showRun() {
  const run = state.run;
  const { bfsLength: bfs, length } = run;
  $("idle-hint").classList.add("hidden");
  $("result").classList.remove("hidden");
  $("banner").textContent = run.outcome === "optimal"
    ? `✅ Agent ${length} steps · BFS ${bfs} steps — shortest path found`
    : run.outcome === "longer" ? `⚠️ Agent ${length} steps · BFS ${bfs} steps`
    : `❌ Agent does not reach the goal · BFS ${bfs} steps`;
  $("banner-sub").textContent = `${run.episodes.toLocaleString("en")} episodes · ${run.durationS < 0.1 ? "< 0.1" : run.durationS.toFixed(1)} s · ` +
    `${run.envSteps.toLocaleString("en")} environment steps, i.e. that many (s, a, r, s′) transitions collected`;
  $("note-longer").classList.toggle("hidden", run.outcome !== "longer");
  $("note-longer").innerHTML = `<b>Two nearly equal paths.</b> The maze has two routes of almost the same length. ` +
    `The agent rarely visited the shorter corridor, so it picked the slightly longer route it knows well ` +
    `(${length - bfs} extra steps). Longer training does not fix this.`;
  $("note-loop").classList.toggle("hidden", run.outcome !== "loop");
  $("note-loop").textContent = `The greedy policy is stuck in a loop: cut off after ${length} steps. ` +
    "The value wave has not reached S yet; the episode budget was too small for this maze.";
  $("longer").classList.toggle("hidden", run.outcome !== "loop");
  $("longer").textContent = `Train longer (${(2 * run.episodes).toLocaleString("en")} episodes)`;

  state.norm = valueNorm(run);
  const slider = $("frame");
  slider.max = run.snapshots.length - 1;
  slider.value = run.snapshots.length - 1;
  $("anim-controls").classList.remove("hidden");
  showFrame(run.snapshots.length - 1);
  drawFilm();
}

function showFrame(i) {
  const run = state.run, snap = run.snapshots[i];
  drawGrid($("grid"), run.maze, { q: snap.q, path: snap.path, norm: state.norm, ...cellSize(run.maze.w, $("grid-box")) });
  const mask = updatedMask(run.maze, snap.q);
  let shown = 0, updated = 0;
  for (let s = 0; s < run.maze.nCells; s++) {
    if (run.maze.walls[s] || s === run.maze.goal) continue;
    shown++;
    updated += mask[s];
  }
  const greedy = snap.reached ? `<b>${snap.length} steps</b>` : "<b>does not reach the goal</b>";
  $("frame-info").innerHTML = `Episode <b>${(snap.episode + 1).toLocaleString("en")}</b> / ${run.episodes.toLocaleString("en")} · ε = ${snap.epsilon.toFixed(2)}<br>` +
    `Greedy path: ${greedy} · BFS ${run.bfsLength}<br>Updated cells: ${updated} / ${shown}`;
}

function drawFilm() {
  const run = state.run, film = $("film");
  const frames = filmFrames(run.snapshots, run.bfsLength);
  film.innerHTML = "";
  $("film-box").classList.remove("hidden"); // visible first, or clientWidth is 0
  const n = run.maze.w;
  // All frames in one row when they stay readable (>= 5 px cells), otherwise wrap.
  const width = film.clientWidth || 1000;
  const oneRow = Math.floor((width - 18 * (frames.length - 1)) / frames.length / n) - 1;
  const per = oneRow >= 5 ? frames.length : Math.min(3, frames.length);
  const size = Math.max(4, Math.min(28, Math.floor((width - 18 * (per - 1)) / per / n) - 1));
  for (const { snapshot: s, label } of frames) {
    const fig = document.createElement("figure");
    fig.style.width = `${n * size + (n - 1)}px`; // long phase labels wrap instead of widening
    fig.innerHTML = `<figcaption>${label}<small>ep ${(s.episode + 1).toLocaleString("en")} · ${s.reached ? `${s.length} steps` : "does not reach G"}</small></figcaption>`;
    const g = document.createElement("div");
    g.className = "grid";
    drawGrid(g, run.maze, { q: s.q, path: s.path, norm: state.norm, size, gap: 1 });
    g.style.fontSize = `${Math.max(7, size * 0.6)}px`;
    fig.appendChild(g);
    film.appendChild(fig);
  }
  $("film-box").classList.remove("hidden");
}

function stop() {
  state.playing = false;
  $("play").textContent = "▶ Play";
}

async function play() {
  if (state.playing) return stop();
  const run = state.run;
  state.playing = true;
  $("play").textContent = "⏸ Pause";
  const slider = $("frame");
  let i = Number(slider.value) >= run.snapshots.length - 1 ? 0 : Number(slider.value);
  for (; i < run.snapshots.length && state.playing && state.run === run; i++) {
    slider.value = i;
    showFrame(i);
    await new Promise((r) => setTimeout(r, Number($("speed").value)));
  }
  stop();
}

// --- wiring ----------------------------------------------------------------------------------------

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
$("play").addEventListener("click", play);
let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (state.run && state.runKey === key()) { showFrame(Number($("frame").value)); drawFilm(); } else changed();
  }, 150);
});

$("legend").innerHTML = [
  ["#0e3d7e", "", "high value (close to G)"],
  ["#cce3fd", "", "low value (far from G)"],
  [UNVISITED, "", "never updated"],
  ["#ffffff", `box-shadow:inset 0 0 0 3px ${PATH_MARK};`, "greedy path (ε = 0)"],
  [WALL, "", "wall"],
].map(([c, x, t]) => `<span class="chip" style="background:${c};${x}"></span>${t}`).join("<br>");

readHash();
changed();
