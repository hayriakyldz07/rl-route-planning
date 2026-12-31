// Browser port of the live demo's core (src/routeplan/demo.py and what it uses): maze
// generator, grid world, tabular Q-learning, snapshots and the film-strip phases.
//
// It reproduces the Python run bit for bit: numpy's SeedSequence + PCG64 bit generator,
// Generator.random / integers (Lemire) / choice(replace=False) (tail shuffle) are ported
// exactly, and the RNG is consumed in the same order as routeplan.train.train_loop. So
// "Maze #1" here is the same maze as on the slides, and the training story (first arrival,
// optimal episode, final path) is identical. tests/test_web_parity.py checks this.
//
// No DOM here: the same file runs in the browser (app.js) and in Node (web/test/parity.js).

// --- numpy SeedSequence (numpy/random/bit_generator.pyx) -----------------------------------------

const INIT_A = 0x43b0d7e5, MULT_A = 0x931e8875, INIT_B = 0x8b51f9dd, MULT_B = 0x58f38ded;
const MIX_MULT_L = 0xca01f9dd, MIX_MULT_R = 0x4973f715, POOL_SIZE = 4;

/** The four uint64 words SeedSequence(entropy).generate_state(4, np.uint64) returns. */
function seedSequenceState(entropy) {
  let hashConst = INIT_A;
  const hashmix = (value) => {
    value = (value ^ hashConst) >>> 0;
    hashConst = Math.imul(hashConst, MULT_A) >>> 0;
    value = Math.imul(value, hashConst) >>> 0;
    return (value ^ (value >>> 16)) >>> 0;
  };
  const mix = (x, y) => {
    const r = (Math.imul(MIX_MULT_L, x) - Math.imul(MIX_MULT_R, y)) >>> 0;
    return (r ^ (r >>> 16)) >>> 0;
  };
  const pool = [];
  for (let i = 0; i < POOL_SIZE; i++) pool.push(hashmix(i < entropy.length ? entropy[i] : 0));
  for (let src = 0; src < POOL_SIZE; src++) {
    for (let dst = 0; dst < POOL_SIZE; dst++) {
      if (src !== dst) pool[dst] = mix(pool[dst], hashmix(pool[src]));
    }
  }
  for (let src = POOL_SIZE; src < entropy.length; src++) {
    for (let dst = 0; dst < POOL_SIZE; dst++) pool[dst] = mix(pool[dst], hashmix(entropy[src]));
  }
  let hashB = INIT_B;
  const words = [];
  for (let i = 0; i < 8; i++) {
    let v = (pool[i % POOL_SIZE] ^ hashB) >>> 0;
    hashB = Math.imul(hashB, MULT_B) >>> 0;
    v = Math.imul(v, hashB) >>> 0;
    words.push((v ^ (v >>> 16)) >>> 0);
  }
  return [0, 1, 2, 3].map((k) => BigInt(words[2 * k]) | (BigInt(words[2 * k + 1]) << 32n));
}

// --- PCG64 (XSL-RR 128/64) and numpy's Generator ----------------------------------------------------

const M64 = (1n << 64n) - 1n;
const M128 = (1n << 128n) - 1n;
const PCG_MULT = (2549297995355413924n << 64n) + 4865540595714422341n;
const TWO32 = 4294967296;

export class Generator {
  /** np.random.default_rng(seed): `seed` is a non-negative int or a list of them. */
  constructor(seed) {
    const entropy = Array.isArray(seed) ? seed : [seed];
    const [s0, s1, i0, i1] = seedSequenceState(entropy);
    const initState = (s0 << 64n) | s1;
    const initSeq = (i0 << 64n) | i1;
    this.inc = ((initSeq << 1n) | 1n) & M128;
    this.state = 0n;
    this.step();
    this.state = (this.state + initState) & M128;
    this.step();
    this.hasU32 = false;
    this.u32 = 0;
  }

  step() {
    this.state = (this.state * PCG_MULT + this.inc) & M128;
  }

  next64() {
    this.step();
    const s = this.state;
    const x = ((s >> 64n) ^ s) & M64;
    const rot = s >> 122n;
    return ((x >> rot) | (x << ((64n - rot) & 63n))) & M64;
  }

  next32() {
    if (this.hasU32) {
      this.hasU32 = false;
      return this.u32;
    }
    const n = this.next64();
    this.hasU32 = true;
    this.u32 = Number(n >> 32n);
    return Number(n & 0xffffffffn);
  }

  /** rng.random(): a double in [0, 1). */
  random() {
    return Number(this.next64() >> 11n) / 9007199254740992;
  }

  /** Uniform int in [0, rng] (inclusive), numpy's buffered_bounded_lemire_uint32. */
  bounded(rng) {
    if (rng === 0) return 0;
    if (rng === 0xffffffff) return this.next32();
    const excl = rng + 1;
    let m = this.next32() * excl;
    let leftover = m % TWO32;
    if (leftover < excl) {
      const threshold = (0xffffffff - rng) % excl;
      while (leftover < threshold) {
        m = this.next32() * excl;
        leftover = m % TWO32;
      }
    }
    return Math.floor(m / TWO32);
  }

  /** rng.integers(n): uniform int in [0, n). */
  integers(n) {
    return this.bounded(n - 1);
  }

  /** rng.choice(pop, size=size, replace=False): numpy's Floyd sampling, then a shuffle.
   *  (Checked against numpy draw for draw; see tests/test_web_parity.py.) */
  choiceNoReplace(pop, size) {
    const out = [];
    const seen = new Set();
    for (let j = pop - size; j < pop; j++) {
      let v = this.bounded(j);
      if (seen.has(v)) v = j;
      seen.add(v);
      out.push(v);
    }
    for (let i = size - 1; i > 0; i--) {
      const k = this.bounded(i);
      const t = out[i];
      out[i] = out[k];
      out[k] = t;
    }
    return out;
  }
}

/** Python's round() for floats: halves go to the even neighbour. */
export function roundHalfEven(x) {
  const f = Math.floor(x);
  const d = x - f;
  if (d > 0.5) return f + 1;
  if (d < 0.5) return f;
  return f % 2 === 0 ? f : f + 1;
}

// --- maze (src/routeplan/mazegen.py) ------------------------------------------------------------

export const SIZES = [9, 15, 31];
export const LOOPS = { "Single path": 0.0, "Few loops": 0.05, "Many loops": 0.25 };
// Same table as demo.DEMO_EPISODES: 20/20 optimal per (size, loop ratio), plus a margin.
export const DEMO_EPISODES = {
  "9|0": 400, "9|0.05": 300, "9|0.25": 300,
  "15|0": 800, "15|0.05": 800, "15|0.25": 600,
  "31|0": 4000, "31|0.05": 2000, "31|0.25": 2000,
};
export const AGENT_SEED = 42;
export const N_FRAMES = 40;
export const MAZE_SEED_RANGE = [1, 9999];

const ROOM_STEPS = [[-2, 0], [0, 2], [2, 0], [0, -2]];

/** generate_maze(size, seed, loop_ratio) as map lines: '#' wall, '.' free, 'S', 'G'. */
export function generateMaze(size, seed, loopRatio) {
  const rng = new Generator(seed);
  const grid = Array.from({ length: size }, () => Array(size).fill("#"));
  grid[0][0] = ".";
  const visited = new Set(["0,0"]);
  const stack = [[0, 0]];
  while (stack.length) {
    const [r, c] = stack[stack.length - 1];
    const unvisited = [];
    for (const [dr, dc] of ROOM_STEPS) {
      const nr = r + dr, nc = c + dc;
      if (nr >= 0 && nr < size && nc >= 0 && nc < size && !visited.has(`${nr},${nc}`)) {
        unvisited.push([nr, nc]);
      }
    }
    if (!unvisited.length) {
      stack.pop();
      continue;
    }
    const [nr, nc] = unvisited[rng.integers(unvisited.length)];
    grid[(r + nr) / 2][(c + nc) / 2] = ".";
    grid[nr][nc] = ".";
    visited.add(`${nr},${nc}`);
    stack.push([nr, nc]);
  }
  const innerWalls = [];
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (grid[r][c] === "#" && r % 2 !== c % 2) innerWalls.push([r, c]);
    }
  }
  const nRemove = roundHalfEven(loopRatio * innerWalls.length);
  if (nRemove) {
    for (const i of rng.choiceNoReplace(innerWalls.length, nRemove)) {
      const [r, c] = innerWalls[i];
      grid[r][c] = ".";
    }
  }
  grid[0][0] = "S";
  grid[size - 1][size - 1] = "G";
  return grid.map((row) => row.join(""));
}

/** The grid world's map: cells are numbered state = r * w + c. */
export function parseMap(lines) {
  const h = lines.length, w = lines[0].length;
  const walls = new Uint8Array(h * w);
  let start = -1, goal = -1;
  lines.forEach((line, r) => [...line].forEach((ch, c) => {
    const s = r * w + c;
    if (ch === "#") walls[s] = 1;
    if (ch === "S") start = s;
    if (ch === "G") goal = s;
  }));
  return { lines, h, w, walls, start, goal, nCells: h * w };
}

export function makeMaze(size, loopRatio, mazeSeed) {
  return parseMap(generateMaze(size, mazeSeed, loopRatio));
}

export function freeCells(m) {
  return m.nCells - m.walls.reduce((a, b) => a + b, 0);
}

// up, right, down, left (routeplan.maps.ACTION_DELTAS)
const DELTAS = [[-1, 0], [0, 1], [1, 0], [0, -1]];

/** Target cell of a move, or `s` itself when blocked (wall or grid edge). */
function move(m, s, a) {
  const r = Math.floor(s / m.w) + DELTAS[a][0];
  const c = (s % m.w) + DELTAS[a][1];
  if (r < 0 || r >= m.h || c < 0 || c >= m.w) return s;
  const t = r * m.w + c;
  return m.walls[t] ? s : t;
}

export function shortestPathLength(m) {
  const dist = new Int32Array(m.nCells).fill(-1);
  dist[m.start] = 0;
  const queue = [m.start];
  for (let i = 0; i < queue.length; i++) {
    const s = queue[i];
    if (s === m.goal) return dist[s];
    for (let a = 0; a < 4; a++) {
      const t = move(m, s, a);
      if (t !== s && dist[t] < 0) {
        dist[t] = dist[s] + 1;
        queue.push(t);
      }
    }
  }
  return null;
}

// --- agent and training (agent.py, env.py, train.train_loop, demo.train_in_memory) --------------

// The maze configs' defaults (train.DEFAULTS).
const ALPHA = 0.1, GAMMA = 0.99, Q_INIT = 0.0, MAX_STEPS_FACTOR = 4;
const EPS = { start: 1.0, end: 0.05, decayFraction: 0.7 };
const REWARD = { goal: 1.0, step: -0.01, wall: -0.1 };

function greedyAction(q, s, rng) {
  const o = s * 4;
  const best = Math.max(q[o], q[o + 1], q[o + 2], q[o + 3]);
  const ties = [];
  for (let a = 0; a < 4; a++) if (q[o + a] === best) ties.push(a);
  return ties.length === 1 ? ties[0] : ties[rng.integers(ties.length)];
}

function act(q, s, epsilon, rng) {
  if (rng.random() < epsilon) return rng.integers(4);
  return greedyAction(q, s, rng);
}

/** One episode from S; with `learn` the Q-learning update runs after every step. */
function runEpisode(m, q, epsilon, rng, learn, track) {
  const maxSteps = MAX_STEPS_FACTOR * m.nCells;
  let s = m.start, steps = 0;
  const path = track ? [s] : null;
  for (;;) {
    const a = act(q, s, epsilon, rng);
    const t = move(m, s, a);
    let reward, terminated = false;
    if (t === s) {
      reward = REWARD.wall;
    } else if (t === m.goal) {
      reward = REWARD.goal;
      terminated = true;
    } else {
      reward = REWARD.step;
    }
    steps++;
    const truncated = !terminated && steps >= maxSteps;
    if (learn) {
      const o = t * 4;
      const future = terminated ? 0.0 : GAMMA * Math.max(q[o], q[o + 1], q[o + 2], q[o + 3]);
      const td = reward + future - q[s * 4 + a];
      q[s * 4 + a] += ALPHA * td;
    }
    s = t;
    if (track) path.push(s);
    if (terminated || truncated) return { steps, success: terminated, path };
  }
}

export function greedyPath(m, q, rng) {
  return runEpisode(m, q, 0.0, rng, false, true).path;
}

export function epsilonSchedule(nEpisodes) {
  const decay = (EPS.end / EPS.start) ** (1.0 / (EPS.decayFraction * nEpisodes));
  return (ep) => Math.max(EPS.end, EPS.start * decay ** ep);
}

/**
 * demo.train_in_memory, run in slices so the page stays responsive:
 *   const t = new Trainer(maze, episodes); while (!t.done) t.run(50); const run = t.result();
 */
export class Trainer {
  constructor(maze, episodes, seed = AGENT_SEED) {
    this.maze = maze;
    this.episodes = episodes;
    this.seed = seed;
    this.snapshotEvery = Math.max(1, Math.floor(episodes / N_FRAMES));
    this.q = new Float64Array(maze.nCells * 4).fill(Q_INIT);
    this.rng = new Generator(seed);
    this.schedule = epsilonSchedule(episodes);
    this.ep = 0;
    this.envSteps = 0;
    this.rawSnapshots = [];
    this.stepsLog = []; // steps of every training episode, for the learning curve
    this.started = performance.now();
  }

  get done() {
    return this.ep >= this.episodes;
  }

  /** Train up to `n` more episodes. */
  run(n) {
    const stop = Math.min(this.episodes, this.ep + n);
    for (; this.ep < stop; this.ep++) {
      const ep = this.ep;
      const epsilon = this.schedule(ep);
      const snap = ep % this.snapshotEvery === 0 || ep === this.episodes - 1;
      // Tracking the path does not touch the RNG, so the run stays identical to Python's.
      const res = runEpisode(this.maze, this.q, epsilon, this.rng, true, snap);
      this.envSteps += res.steps;
      this.stepsLog.push(res.steps);
      if (snap) {
        this.rawSnapshots.push({ episode: ep, q: this.q.slice(), epsilon,
                                 attempt: { path: res.path, steps: res.steps, success: res.success } });
      }
    }
  }

  result() {
    const m = this.maze;
    // train_loop's last act: the final greedy rollout with the agent's own RNG.
    const greedy = greedyPath(m, this.q, this.rng);
    const snapshots = this.rawSnapshots.map(({ episode, q, epsilon, attempt }) => {
      const path = greedyPath(m, q, new Generator([this.seed, 2, episode]));
      return { episode, q, path, epsilon, attempt, reached: path[path.length - 1] === m.goal,
               length: path.length - 1 };
    });
    const bfsLength = shortestPathLength(m);
    const reached = greedy[greedy.length - 1] === m.goal;
    const length = greedy.length - 1;
    const outcome = reached && length === bfsLength ? "optimal" : reached ? "longer" : "loop";
    return {
      maze: m, episodes: this.episodes, bfsLength, snapshots, greedy, reached, length, outcome,
      envSteps: this.envSteps, stepsLog: this.stepsLog, durationS: (performance.now() - this.started) / 1000,
    };
  }
}

// --- film strip and colour scale (demo.film_frames, demo.value_norm) ------------------------------

export function filmFrames(snapshots, bfsLength, minFrames = 3) {
  const n = snapshots.length;
  if (!n) return [];
  const optimal = snapshots.map((s) => s.reached && s.length === bfsLength);
  const firstReach = snapshots.findIndex((s) => s.reached);
  const firstOpt = optimal.findIndex((o) => o);
  const picks = [[0, "lost"]];
  const beforeEnd = firstReach >= 0 ? firstReach : n;
  const beforeLen = Math.max(0, beforeEnd - 1);
  if (beforeLen >= 2) {
    for (const frac of [1 / 3, 2 / 3]) picks.push([1 + Math.floor(frac * beforeLen), "values spreading"]);
  }
  if (firstReach >= 0) {
    picks.push([firstReach, "first arrival"]);
    const end = firstOpt >= 0 ? firstOpt : n;
    const long = [];
    for (let i = firstReach + 1; i < end; i++) {
      if (snapshots[i].reached && snapshots[i].length > bfsLength) long.push(i);
    }
    if (long.length) picks.push([long[Math.floor(long.length / 2)], "longer path"]);
    for (let i = firstReach + 1; i < n; i++) {
      if (!snapshots[i].reached) {
        picks.push([i, "broke"]);
        break;
      }
    }
  }
  if (firstOpt >= 0) {
    picks.push([firstOpt, "first optimal"]);
    for (let i = 0; i < n; i++) {
      if (optimal.slice(i).every(Boolean)) {
        picks.push([i, "stays optimal"]);
        break;
      }
    }
  }
  picks.push([n - 1, "final"]);
  const labels = new Map();
  for (const [i, label] of picks) {
    if (!labels.has(i)) labels.set(i, []);
    if (!labels.get(i).includes(label)) labels.get(i).push(label);
  }
  if (labels.size < minFrames) {
    for (let k = 0; k < minFrames; k++) {
      const i = roundHalfEven(((n - 1) * k) / (minFrames - 1));
      if (!labels.has(i)) labels.set(i, ["between"]);
    }
  }
  return [...labels.keys()].sort((a, b) => a - b)
    .map((i) => ({ snapshot: snapshots[i], label: labels.get(i).join(" · ") }));
}

/** True where the cell's Q-row was updated at least once. */
export function updatedMask(m, q) {
  const mask = new Uint8Array(m.nCells);
  for (let s = 0; s < m.nCells; s++) {
    const o = s * 4;
    mask[s] = q[o] !== Q_INIT || q[o + 1] !== Q_INIT || q[o + 2] !== Q_INIT || q[o + 3] !== Q_INIT;
  }
  return mask;
}

export function maxQ(q, s) {
  const o = s * 4;
  return Math.max(q[o], q[o + 1], q[o + 2], q[o + 3]);
}

/** One colour scale for every frame: the range of the last snapshot's updated cells. */
export function valueNorm(run) {
  const m = run.maze;
  const last = run.snapshots[run.snapshots.length - 1];
  const mask = updatedMask(m, last.q);
  let vmin = Infinity, vmax = -Infinity;
  for (let s = 0; s < m.nCells; s++) {
    if (m.walls[s] || s === m.goal || !mask[s]) continue;
    const v = maxQ(last.q, s);
    vmin = Math.min(vmin, v);
    vmax = Math.max(vmax, v);
  }
  if (!Number.isFinite(vmin)) return { vmin: 0, vmax: 1 };
  if (vmax - vmin < 1e-12) vmax = vmin + 1e-12;
  return { vmin, vmax };
}
