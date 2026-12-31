// Prints what the browser demo computes, as JSON, for tests/test_web_parity.py.
//   node web/test/parity.js '{"mazes": [[15, 0.05, 1]], "runs": [[9, 0.05, 1]]}'
import { makeMaze, generateMaze, shortestPathLength, Trainer, DEMO_EPISODES, filmFrames,
         Generator } from "../routeplan.js";

const spec = JSON.parse(process.argv[2]);
const out = { mazes: [], runs: [], draws: [] };

for (const [seed, n] of spec.draws ?? []) {
  const rng = new Generator(seed);
  out.draws.push({ random: rng.random(), integers: Array.from({ length: n }, () => rng.integers(7)) });
}
for (const [size, loop, seed] of spec.mazes ?? []) {
  out.mazes.push(generateMaze(size, seed, loop));
}
for (const [size, loop, seed] of spec.runs ?? []) {
  const maze = makeMaze(size, loop, seed);
  const t = new Trainer(maze, DEMO_EPISODES[`${size}|${loop}`]);
  while (!t.done) t.run(100);
  const run = t.result();
  const last = run.snapshots[run.snapshots.length - 1];
  out.runs.push({
    bfs: shortestPathLength(maze),
    greedy: run.greedy,
    env_steps: run.envSteps,
    snapshots: run.snapshots.map((s) => [s.episode, s.reached, s.length]),
    last_q: Array.from(last.q),
    frames: filmFrames(run.snapshots, run.bfsLength).map((f) => [f.snapshot.episode, f.label]),
  });
}
process.stdout.write(JSON.stringify(out));
