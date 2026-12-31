// Builds docs/sunum/sunum.pptx (Phase 3, step 8): 16 English slides with speaker notes for the two
// presenters (Mustafa: 0–6 min, Hayri: 6–15 min).
//
// Not a project dependency (spec decision #21): needs Node and pptxgenjs installed anywhere,
// plus the theme helper of the pptx skill (writes the colours into the deck's theme):
//   npm install pptxgenjs                      # in any folder, e.g. a scratch folder
//   set NODE_PATH=<that folder>\node_modules
//   set PPTX_THEME_HELPER=<path to apply_theme.js>
//   node docs/sunum/build_deck.js [output.pptx]   # default: docs/sunum/sunum.pptx
// Images come from docs/sunum/img/ (export_figures.py), the comparison chart's numbers from
// the algo_compare CSV. The deck can be edited in PowerPoint afterwards; rebuilding overwrites it.

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const IMG = (name) => path.join(HERE, "img", name);
const OUT = process.argv[2] ? path.resolve(process.argv[2]) : path.join(HERE, "sunum.pptx");
const CSV = path.join(HERE, "..", "experiments", "data", "2026-12-24-algoritma-karsilastirma.csv");

const THEME = {
  name: "Rota",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "191919", lt1: "FFFFFF", dk2: "13233F", lt2: "F1F4F8",
    accent1: "257DE0", // Q-learning, values (blue)
    accent2: "F47230", // SARSA, greedy path, the motif (orange)
    accent3: "0E3D7E", // high value (dark blue)
    accent4: "8C8C8C", // random agent (grey)
    accent5: "666666", // secondary ink
    accent6: "A3262A", // cliff ink
    hlink: "257DE0", folHlink: "1B64BE",
  },
};
const HEX = THEME.colors;

// Pixel sizes of the figures, for placing them without distortion.
const DIMS = {
  "algo-karsilastirma.png": [1950, 690], "deger-yayilmasi-15x15.gif": [750, 817],
  "deger-yayilmasi-15x15-son.png": [750, 817], "film-seridi-15x15.png": [2040, 1200],
  "harita-seti.png": [2250, 540], "labirent-15x15.png": [750, 765], "olcekleme.png": [1350, 750],
  "sarsa-cokus-politika.png": [1800, 990], "sarsa-cokus.png": [1650, 840],
  "ucurum-yollar.png": [1950, 480],
};

// --- data for the native comparison charts -------------------------------------------------------

function compareData() {
  const [head, ...lines] = fs.readFileSync(CSV, "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  const rows = lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
  const pick = (s, a) => rows.filter((r) => r.setting === s && r.algorithm === a);
  const optimal = (s, a) => Math.round(100 * pick(s, a).filter((r) => r.final_optimal === "True").length / pick(s, a).length);
  const success = (s, a) => Math.round(100 * pick(s, a).reduce((t, r) => t + Number(r.success_last), 0) / pick(s, a).length);
  return {
    optimal: ["q_learning", "sarsa"].map((a) => ({ a, values: ["maze-15", "maze-31"].map((s) => optimal(s, a)) })),
    success: ["random", "q_learning", "sarsa"].map((a) => ({ a, values: ["maze-15", "maze-31", "cliff"].map((s) => success(s, a)) })),
  };
}

// --- deck --------------------------------------------------------------------------------------------

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "Can an agent that does not know the map learn the shortest path?";
pres.subject = "Grid route planning with tabular Q-learning and SARSA";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;
const M = 0.6; // side margin

const motifLine = (color) => ({ color, width: 2.5 });
const noFill = { color: "FFFFFF", transparency: 100 };

pres.defineSlideMaster({
  title: "BASLIK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M + 0.2, y: 1.35, w: 7.3, h: 2.7, fontSize: 40, bold: true, color: C.background1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M + 0.2, y: 4.25, w: 7.3, h: 1.0, fontSize: 20, color: C.background2, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "ICERIK",
  background: { color: HEX.lt1 },
  objects: [
    { rect: { x: M, y: 0.56, w: 0.3, h: 0.3, fill: noFill, line: motifLine(HEX.accent2) } },
    { placeholder: { options: { name: "title", type: "title", x: M + 0.5, y: 0.33, w: W - 2 * M - 0.5, h: 0.76, fontSize: 32, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "An agent without a map · route planning with RL", options: { x: M, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.accent5, align: "right" },
});
pres.defineSlideMaster({
  title: "KOYU",
  background: { color: HEX.dk2 },
  objects: [
    { rect: { x: M, y: 0.56, w: 0.3, h: 0.3, fill: noFill, line: motifLine(HEX.accent2) } },
    { placeholder: { options: { name: "title", type: "title", x: M + 0.5, y: 0.33, w: W - 2 * M - 0.5, h: 0.76, fontSize: 32, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.lt2, align: "right" },
});

// --- helpers -----------------------------------------------------------------------------------------

let objCount = 0;
const name = (kind) => `${kind}-${++objCount}`;

function img(slide, file, x, y, opts = {}) {
  const [pw, ph] = DIMS[file];
  const h = opts.h ?? (opts.w * ph) / pw;
  const w = opts.w ?? (opts.h * pw) / ph;
  slide.addImage({ path: IMG(file), x, y, w, h, altText: opts.alt, objectName: name("gorsel") });
  return { x, y, w, h };
}

function text(slide, value, opts) {
  slide.addText(value, { isTextBox: true, margin: 0, valign: "top", fontSize: 16, color: C.text1, objectName: name("metin"), ...opts });
}

// The motif: an orange-outlined square, the greedy path's mark in every figure and in the demo.
function motif(slide, x, y, s = 0.26, color = HEX.accent2) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w: s, h: s, fill: { ...noFill }, line: { color, width: 2.25 }, objectName: name("motif") });
}

// A row: motif + bold heading + explanation.
function row(slide, x, y, w, head, body, opts = {}) {
  motif(slide, x, y + 0.06);
  text(slide, head, { x: x + 0.45, y, w: w - 0.45, h: 0.38, fontSize: 18, bold: true, color: C.text2 });
  text(slide, body, { x: x + 0.45, y: y + 0.4, w: w - 0.45, h: opts.h ?? 0.75, fontSize: 15 });
}

// A card on a light tint: big figure + label.
function stat(slide, x, y, w, h, big, label, opts = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill ?? C.background2 }, line: { color: opts.fill ?? C.background2, width: 0.5 }, objectName: name("kart") });
  text(slide, big, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.8, fontSize: opts.bigSize ?? 36, bold: true, fontFace: THEME.headFontFace, color: opts.color ?? C.text2 });
  text(slide, label, { x: x + 0.25, y: y + 1.0, w: w - 0.5, h: h - 1.15, fontSize: 15, color: C.text1 });
}

function legend(slide, x, y, items) {
  let cx = x;
  for (const [label, color] of items) {
    slide.addShape(pres.shapes.RECTANGLE, { x: cx, y: y + 0.07, w: 0.22, h: 0.22, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(slide, label, { x: cx + 0.32, y, w: 1.9, h: 0.36, fontSize: 15, valign: "middle" });
    cx += 0.32 + label.length * 0.1 + 0.45;
  }
}

function caption(slide, value, x, y, w) {
  text(slide, value, { x, y, w, h: 0.32, fontSize: 12, color: C.accent5 });
}

// The learned values on a white card, right-aligned to the margin (title and closing slides).
function valueCard(slide) {
  const h = 4.4, pad = 0.15;
  const w = (h * DIMS["deger-yayilmasi-15x15-son.png"][0]) / DIMS["deger-yayilmasi-15x15-son.png"][1];
  const x = W - M - w - 2 * pad, y = 1.3;
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: w + 2 * pad, h: h + 2 * pad, rectRadius: 0.1, fill: { color: C.background1 }, line: { color: C.background1, width: 0.5 }, objectName: name("kart") });
  img(slide, "deger-yayilmasi-15x15-son.png", x + pad, y + pad, { h, alt: "Learned values on a 15x15 maze and the 60-step shortest path" });
}

// The title-slide path: S, a few outlined cells, G.
function pathRow(slide, x, y) {
  const s = 0.34, gap = 0.12;
  for (let i = 0; i < 8; i++) {
    const cx = x + i * (s + gap);
    motif(slide, cx, y, s);
    if (i === 0 || i === 7) {
      text(slide, i === 0 ? "S" : "G", { x: cx, y, w: s, h: s, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle" });
    }
  }
}

const SECTIONS = ["Problem and data", "Method", "Demo and results", "Discussion", "Closing"];
let section = null;
function slide(masterName, sectionTitle) {
  if (sectionTitle !== section) {
    pres.addSection({ title: sectionTitle });
    section = sectionTitle;
  }
  return pres.addSlide({ masterName, sectionTitle });
}

// --- slides ------------------------------------------------------------------------------------------

function build() {
  const data = compareData();

  // 1 · title
  let s = slide("BASLIK", SECTIONS[0]);
  s.addText("Can an agent that does not know the map learn the shortest path?", { placeholder: "title" });
  s.addText("Grid route planning with tabular Q-learning and SARSA\nMachine Learning course · Mustafa & Hayri", { placeholder: "body" });
  pathRow(s, M + 0.2, 5.55);
  valueCard(s);
  s.addNotes("MUSTAFA · 0:00 (opening, ~15 s)\nHi, I'm Mustafa, and this is Hayri. Our question: can an agent that does not know the map learn the shortest path just by trying? The picture on the right is a preview of the answer: the values the agent learned and the path it found.");

  // 2 · problem
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Shortest path from S to G, without the map", { placeholder: "title" });
  row(s, M, 1.45, 6.4, "The agent cannot see the map", "It learns where the walls and G are only by trying. Four moves at every step: up, right, down, left.");
  row(s, M, 2.85, 6.4, "BFS is the referee, not a rival", "With the map, BFS finds the exact shortest path (Moore, 1959). We compare the learned path with it.");
  row(s, M, 4.25, 6.4, "Why it matters", "Routing when the model is unknown: robots in unknown spaces, game agents, packet routing in networks (Q-routing; Boyan and Littman, 1994).", { h: 1.1 });
  const maze = img(s, "labirent-15x15.png", 7.55, 1.3, { h: 5.25, alt: "Demo maze: 15x15, S top left, G bottom right" });
  caption(s, "Demo maze #1 · 15×15 · BFS: 60 steps", maze.x, maze.y + maze.h + 0.08, maze.w);
  s.addNotes("MUSTAFA · 0:00–1:00\nHere is a maze, and we want the shortest path from S to G. If we knew the map this would be easy: BFS solves it in milliseconds. But our agent cannot see the map. It makes a move and gets a number back, nothing else.\nThis is a small model of every routing problem where the model is unknown: robots, game agents, network routing. BFS is not our rival, it is our referee: we check the agent's path against the exact correct answer.");

  // 3 · reward
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("We tell the agent its goal only through reward", { placeholder: "title" });
  const cw = (W - 2 * M - 3 * 0.3) / 4;
  [["+1", "reaching the goal"], ["−0.01", "every step"], ["−0.1", "bumping into a wall (stays put)"], ["−1", "falling off the cliff (back to S)"]]
    .forEach(([big, label], i) => stat(s, M + i * (cw + 0.3), 1.45, cw, 1.75, big, label, { bigSize: 40, color: i === 0 ? C.accent3 : C.text2 }));
  text(s, "Return of a k-step path", { x: M, y: 3.6, w: 6, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  text(s, "G(k) = 2·γ^(k−1) − 1     (γ = 0.99)", { x: M, y: 4.05, w: 6.4, h: 0.6, fontSize: 26, fontFace: THEME.headFontFace, color: C.text1 });
  text(s, "Strictly decreasing in k: maximising the return = finding the shortest path.", { x: M, y: 4.8, w: 6.2, h: 0.75, fontSize: 16 });
  text(s, "State: cell · Action: 4 moves · Transitions: deterministic · Episode ends at G or after 4·H·W steps", { x: M, y: 5.75, w: 6.2, h: 0.7, fontSize: 14, color: C.accent5 });
  [["60 steps", "+0.11"], ["116 steps", "−0.37"], ["never arriving", "≈ −1"]].forEach(([k, v], i) => {
    const y = 3.65 + i * 0.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.4, y, w: 5.33, h: 0.78, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    text(s, k, { x: 7.65, y, w: 2.6, h: 0.78, fontSize: 18, valign: "middle" });
    text(s, v, { x: 10.3, y, w: 2.2, h: 0.78, fontSize: 24, bold: true, fontFace: THEME.headFontFace, align: "right", valign: "middle", color: i === 2 ? C.accent2 : C.text2 });
  });
  s.addNotes("MUSTAFA · 1:00–2:00\nThe only way to tell the agent what we want is the reward: +1 at the goal, a small penalty for every step, a bigger one for hitting a wall. With this reward the return of a k-step path is 2·γ^(k−1) − 1, and it strictly decreases as the path gets longer. So collecting the most reward is the same as finding the shortest path.\nKeep the three numbers on the right in mind: even a 116-step path is better than never arriving (≈ −1), but the gap shrinks as paths get longer. This will matter in the results.");

  // 4 · data set
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Data: environments and the agent's experience", { placeholder: "title" });
  img(s, "harita-seti.png", M, 1.3, { w: W - 2 * M, alt: "Five maps of the project: 4x4, 8x8, 15x15 and 31x31 maze, 4x12 cliff" });
  const sw = (W - 2 * M - 2 * 0.3) / 3;
  stat(s, M, 4.3, sw, 1.95, "6 maps", "hand-written, generated, and the cliff (Sutton & Barto, Ex. 6.6); endless mazes from seeds");
  stat(s, M + sw + 0.3, 4.3, sw, 1.95, "~1 M", "(s, a, r, s′) transitions: the data collected by one 31×31 training run");
  stat(s, M + 2 * (sw + 0.3), 4.3, sw, 1.95, "664 M", "transitions in our two big experiments: 420 training runs");
  caption(s, "Unlike supervised learning: there are no labels, and the agent's own policy collects the data. A worse policy means worse data.", M, 6.45, W - 2 * M);
  s.addNotes("MUSTAFA · 2:00–3:00\nIn RL there is no ready-made data table. Our data has two layers. The first is the environments: small hand-written maps, mazes generated from a seed, and the cliff map from Sutton and Barto's textbook. The same seed always gives the same maze.\nThe second is experience: at every step the agent records 'I was here, I did this, I got this, I ended up there'. One training run on a 31×31 maze collects about a million of these records.\nThe key difference: the agent collects this data with its own decisions. The better it plays, the better its data; if it plays badly, the data gets worse too. We will see the consequence of that shortly.");

  // 5 · preprocessing
  s = slide("ICERIK", SECTIONS[0]);
  s.addText("Preprocessing: supervised concepts mapped to RL", { placeholder: "title" });
  const head = (t) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: HEX.lt2 } } });
  const hl = { fill: { color: "FDEBE0" } };
  const rows = [
    [head("Concept"), head("In our project"), head("Effect in tabular Q")],
    ["Bad data", "parse_map rejects a broken map (also if G is unreachable)", "No wasted training"],
    ["Encoding", "State = r·W + c (a single number)", "Just the row index of the table"],
    [{ text: "Scaling", options: { bold: true, ...hl } }, { text: "Rewards were designed in [−1, +1] from the start", options: hl }, { text: "No effect: reward × c → every Q × c, same best move", options: hl }],
    ["Feature selection", "State = position (the goal is fixed)", "The number of states stays H·W"],
    ["Data collection plan", "ε schedule: 1.0 → 0.05 over 70% of training", "The most influential choice: sets the episode count"],
  ];
  s.addTable(rows, { x: M, y: 1.4, w: W - 2 * M, colW: [2.4, 5.0, W - 2 * M - 7.4], fontSize: 16, color: HEX.dk1, rowH: 0.62, valign: "middle", margin: [0.06, 0.15, 0.06, 0.15], border: { type: "solid", pt: 1, color: "E7E7E7" }, objectName: name("tablo") });
  row(s, M, 5.55, W - 2 * M, "It is different in DQN", "With a neural network instead of a Q-table, encoding (the network input) and reward scale (gradient size) would be critical.", { h: 0.5 });
  s.addNotes("MUSTAFA · 3:00–4:00\nEvery preprocessing step has a counterpart in our project, but some of them work differently than in supervised learning. Bad data: we reject a broken map, for example one where G cannot be reached, before training. Encoding: every cell is a single number.\nTo be honest about scaling: our rewards were designed between −1 and +1 from the start. And in this method scaling would have no effect anyway: if we multiplied every reward by 10, every Q value would be 10 times larger but the best move would not change. In DQN, with a neural network, it would be critical.\nThe choice that matters most for us is the ε schedule: how long the agent keeps exploring randomly.\n(If asked: the argument for scale invariance is in report §3.)");

  // 6 · value wave
  s = slide("ICERIK", SECTIONS[1]);
  s.addText("Value spreads from G; the path appears at once", { placeholder: "title" });
  const gif = img(s, "deger-yayilmasi-15x15.gif", M, 1.3, { h: 5.25, alt: "Animation: values spreading from G to S on a 15x15 maze" });
  caption(s, "15×15 · 800 episodes · dark = high value · orange = greedy path", gif.x, gif.y + gif.h + 0.08, gif.w + 1);
  const rx = 6.2, rw = W - M - rx;
  row(s, rx, 1.45, rw, "Q-table", "One estimate per (cell, move): what do I gain with this move from here? All 0 at the start.");
  row(s, rx, 2.7, rw, "A correction at every step", "The estimate is updated with the reward received and the next cell's value.", { h: 0.45 });
  row(s, rx, 3.65, rw, "The value wave", "G's +1 is carried back from neighbour to neighbour. When the wave reaches S the shortest path appears: in 45 of 45 demo runs the first path found was already the shortest.", { h: 1.1 });
  row(s, rx, 4.9, rw, "ε-greedy (ε: 1.0 → 0.05)", "With probability ε a random move (exploration), otherwise the best known move.", { h: 0.45 });
  s.addNotes("MUSTAFA · 4:00–5:00\nOur agent keeps one number for every cell and every move: 'if I make this move from here, what do I gain?'. At the start they are all zero. When the agent first finds G, the cell right next to G gains value, then the one next to that... The value spreads like a wave from G towards S; in the animation, dark blue is that value.\nThe moment the wave reaches S, the shortest path appears. The agent does not find a long path and then shorten it: in all 45 demo trainings we measured, the first path it found was already the shortest.\n(The animation plays in slideshow mode. If the live demo fails, this slide is the backup.)");

  // 7 · two methods
  s = slide("ICERIK", SECTIONS[1]);
  s.addText("Two methods, one difference: how they value the future", { placeholder: "title" });
  const kw = (W - 2 * M - 0.4) / 2;
  [
    ["Q-learning", "off-policy", HEX.accent1, "target = r + γ · max Q(s′, ·)", "“What if I always made the best move from now on?”", "Leaves exploration out of its values: learns what would happen with the best play (Watkins, 1989)."],
    ["SARSA", "on-policy", HEX.accent2, "target = r + γ · Q(s′, a′)", "“The way I actually play, random moves included?”", "a′ is the move it will really make. Puts the cost of exploring into its values (Rummery and Niranjan, 1994)."],
  ].forEach(([title, kind, color, formula, quote, body], i) => {
    const x = M + i * (kw + 0.4);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.45, w: kw, h: 3.45, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    s.addShape(pres.shapes.RECTANGLE, { x: x + 0.35, y: 1.78, w: 0.3, h: 0.3, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(s, [{ text: title, options: { bold: true, color: C.text2 } }, { text: `  ${kind}`, options: { color: C.accent5, fontSize: 18 } }], { x: x + 0.8, y: 1.7, w: kw - 1.1, h: 0.5, fontSize: 26, fontFace: THEME.headFontFace });
    text(s, formula, { x: x + 0.35, y: 2.45, w: kw - 0.7, h: 0.55, fontSize: 22, fontFace: THEME.headFontFace });
    text(s, quote, { x: x + 0.35, y: 3.15, w: kw - 0.7, h: 0.75, fontSize: 18, italic: true, color: C.text2 });
    text(s, body, { x: x + 0.35, y: 3.9, w: kw - 0.7, h: 0.8, fontSize: 15 });
  });
  row(s, M, 5.3, W - 2 * M, "Baselines (not models)", "Random agent = lower bound (ε = 1, never learns) · BFS = upper bound (knows the map) · 20 runs per setting · α = 0.1, γ = 0.99", { h: 0.5 });
  s.addNotes("MUSTAFA · 5:00–6:00\nWe used two methods, and there is exactly one difference between them: how they compute the value of the next cell. Q-learning learns 'what would happen if I always made the best move from now on'. SARSA learns 'the way I actually play', random tries included.\nWe added two baselines to the comparison, but they are not models: the random agent, which never learns, is the lower bound; BFS, which knows the map, is the upper bound. You will soon see how big a difference this small detail makes in the results.\n→ Hand-over: 'Hayri will now show you the live demo.'");

  // 8 · live demo
  s = slide("KOYU", SECTIONS[2]);
  s.addText("Live demo", { placeholder: "title" });
  const dw = (W - 2 * M - 2 * 0.35) / 3;
  [
    ["1", "New maze", "Pick a size and loop level; a random maze is generated. The screen shows its number and the BFS length."],
    ["2", "Find the shortest route", "The agent trains right in the browser: 15×15 in a blink, 31×31\u00A0≈\u00A00.3\u00A0s (1.3\u00A0M steps)."],
    ["3", "Play", "The value-spreading animation, the phases of learning, and the result: Agent X steps · BFS Y steps."],
  ].forEach(([n, title, body], i) => {
    const x = M + i * (dw + 0.35);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: dw, h: 3.6, rectRadius: 0.08, fill: { color: "1E3456" }, line: { color: "1E3456", width: 0.5 }, objectName: name("kart") });
    motif(s, x + 0.35, 1.95, 0.5);
    text(s, n, { x: x + 0.35, y: 1.95, w: 0.5, h: 0.5, fontSize: 22, bold: true, align: "center", valign: "middle", color: C.background1 });
    text(s, title, { x: x + 0.35, y: 2.7, w: dw - 0.7, h: 0.5, fontSize: 24, bold: true, fontFace: THEME.headFontFace, color: C.background1 });
    text(s, body, { x: x + 0.35, y: 3.35, w: dw - 0.7, h: 1.6, fontSize: 17, color: C.background2 });
  });
  text(s, "The web page reproduces our Python training bit for bit: same mazes, same results.", { x: M, y: 5.65, w: W - 2 * M, h: 0.45, fontSize: 18, italic: true, color: C.background2 });
  s.addNotes("HAYRI · 6:00–9:00 (live demo)\nSetup: open https://hayriakyldz07.github.io/rl-route-planning/ (static page, works offline once loaded; local backup: streamlit run streamlit_app.py, same results). Browser full screen (F11).\n1) 15×15, Few loops, Maze #1 → 'Find the shortest route' (~1 s) → Play → film strip.\nSay: 'I generate a random maze and train the agent, right here in the browser. That was instant: 800 tries, about a hundred and fifty thousand steps. Let me play it: at first the agent is lost, the grey cells were never visited. The blue value spreads out from G... and here it reaches G for the first time. Notice: the first path it finds is already the shortest one. Result: agent 60 steps, BFS 60 steps.'\n2) 31×31, Single path → train (~0.3 s): 'That was 4,000 tries and 1.3 million steps.' Agent 140 steps · BFS 140 steps.\nBACKUP: if the demo does not open, use the animation on slide 6 and the film strip on the next slide.");

  // 9 · film strip
  s = slide("ICERIK", SECTIONS[2]);
  s.addText("What we saw: the phases of learning", { placeholder: "title" });
  const fw = 5.55 * 2040 / 1200;
  img(s, "film-seridi-15x15.png", (W - fw) / 2, 1.3, { h: 5.55, alt: "Film strip: lost, values spreading, first arrival, broke, stays optimal, final" });
  s.addNotes("HAYRI · 9:00–9:30\nA summary of what we saw in the demo. At first the agent is lost. The value spreads from G, but the path does not reach S yet. At episode 361 it arrives for the first time, and the first path is already 60 steps, the shortest. But it still makes many random moves, so at 381 the path breaks once. From 421 on it stays optimal.\n(If the demo did not work, this slide replaces it.)");

  // 10 · comparison (native charts)
  s = slide("ICERIK", SECTIONS[2]);
  s.addText("Q-learning finds the shortest path in every run", { placeholder: "title" });
  legend(s, M, 1.3, [["Random agent", HEX.accent4], ["Q-learning", HEX.accent1], ["SARSA", HEX.accent2]]);
  const chartBase = () => ({
    barDir: "col", barGrouping: "clustered", barGapWidthPct: 70,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 14, dataLabelColor: HEX.dk1, dataLabelFormatCode: "0", dataLabelFontFace: "+mn-lt",
    valAxisMinVal: 0, valAxisMaxVal: 110, valAxisMajorUnit: 25, valAxisLabelFontSize: 12, valAxisLabelColor: HEX.accent5, valAxisLabelFontFace: "+mn-lt", valAxisLineShow: false,
    catAxisLabelFontSize: 15, catAxisLabelColor: HEX.dk1, catAxisLabelFontFace: "+mn-lt", catAxisLineShow: true,
    valGridLine: { color: "E7E7E7", size: 1 }, catGridLine: { style: "none" },
    showLegend: false, showTitle: true, titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt", titleAlign: "left",
  });
  const label = { q_learning: "Q-learning", sarsa: "SARSA", random: "Random agent" };
  const color = { q_learning: HEX.accent1, sarsa: HEX.accent2, random: HEX.accent4 };
  s.addChart(pres.charts.BAR, data.optimal.map(({ a, values }) => ({ name: label[a], labels: ["15×15", "31×31"], values })),
    { ...chartBase(), x: M, y: 1.8, w: 4.9, h: 4.55, title: "Greedy path = BFS after training (% of runs)", chartColors: data.optimal.map(({ a }) => color[a]), objectName: name("grafik") });
  s.addChart(pres.charts.BAR, data.success.map(({ a, values }) => ({ name: label[a], labels: ["15×15", "31×31", "Cliff"], values })),
    { ...chartBase(), x: M + 5.2, y: 1.8, w: W - 2 * M - 5.2, h: 4.55, title: "Goal reached in the last 100 episodes (%, with exploration)", chartColors: data.success.map(({ a }) => color[a]), objectName: name("grafik") });
  caption(s, "Accuracy: greedy path (ε = 0) after training = BFS? · the random agent has no policy · 5 mazes × 4 seeds (cliff: 20 seeds)", M, 6.5, W - 2 * M);
  s.addNotes("HAYRI · 9:30–10:15\nThat was a single training run. For the comparison we ran every method 20 times: 5 different mazes × 4 seeds.\nHow we measured success: after training we let the agent play without randomness and compare its path with BFS. Since we know the correct answer exactly, this is an accuracy measure. We also measured how often the agent reached the goal during training (the chart on the right).\nThe random agent almost never reaches the goal on 31×31, even though it collects 8 times more data than Q-learning. Q-learning finds the shortest path in 20 out of 20 runs. But SARSA has a surprise: 60 and 65 on 31×31.");

  // 11 · main finding
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Main finding: SARSA collapses in long mazes", { placeholder: "title" });
  img(s, "sarsa-cokus.png", M, 1.35, { w: 8.3, alt: "Chart: on a 31x31 maze SARSA's success rate drops from 97% to 0% mid-training, Q-learning stays at 100%" });
  stat(s, 9.25, 1.45, W - M - 9.25, 1.65, "7 / 20", "31×31 runs where SARSA collapses: the greedy path never reaches G");
  stat(s, 9.25, 3.3, W - M - 9.25, 1.65, "20 / 20", "31×31 runs where Q-learning finds the shortest path");
  text(s, "We predicted “Q-learning ≈ SARSA in mazes”. We were wrong.", { x: 9.25, y: 5.2, w: W - M - 9.25, h: 0.9, fontSize: 16, italic: true, color: C.text2 });
  s.addNotes("HAYRI · 10:15–11:00\nNow the surprise. We predicted that Q-learning and SARSA would give the same result in mazes, because the exploration rate gets very small at the end. We were wrong.\nThis chart shows both methods training on a 31×31 maze. Both learn at first. SARSA climbs to 97 percent, then around episode 600 it suddenly collapses and never recovers. This is not a single case: it happens in 7 of 20 runs. On the same mazes Q-learning always succeeds.");

  // 12 · why
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Why? SARSA cannot see a distant goal", { placeholder: "title" });
  img(s, "sarsa-cokus-politika.png", M, 1.3, { w: 7.0, alt: "Two policies on the same maze: Q-learning reaches G in 132 steps, SARSA cycles between two cells near S" });
  const tx = 7.95, tw = W - M - tx;
  row(s, tx, 1.4, tw, "Never arriving ≈ −1", "With γ = 0.99. A long path also gets close to −1.", { h: 0.45 });
  row(s, tx, 2.4, tw, "Q-learning values the best path", "~130 steps → ≈ −0.47: clearly better than a loop.", { h: 0.45 });
  row(s, tx, 3.4, tw, "SARSA values the exploring path", "At ε ≈ 0.3 the random walk takes hundreds of steps → value ≈ −1, the goal is invisible.", { h: 0.75 });
  row(s, tx, 4.7, tw, "Once in a loop, the data stops", "It never reaches G again, so the values never recover.", { h: 0.45 });
  const th = (t) => ({ text: t, options: { bold: true, color: C.text2, fill: { color: HEX.lt2 } } });
  s.addTable([
    [th("Test: 2 collapse mazes × 4 seeds"), th("SARSA"), th("Q-learning")],
    ["Baseline (γ = 0.99)", "1 / 8", "8 / 8"],
    [{ text: "γ = 0.999: 10× longer horizon", options: { bold: true } }, { text: "8 / 8", options: { bold: true } }, "8 / 8"],
    [{ text: "ε decays earlier", options: { bold: true } }, { text: "8 / 8", options: { bold: true } }, "8 / 8"],
  ], { x: M, y: 5.3, w: 7.0, colW: [3.8, 1.6, 1.6], fontSize: 14, color: HEX.dk1, rowH: 0.36, valign: "middle", margin: [0.03, 0.12, 0.03, 0.12], border: { type: "solid", pt: 1, color: "E7E7E7" }, objectName: name("tablo") });
  s.addNotes("HAYRI · 11:00–12:00\nThe picture on the left shows the outcome: Q-learning goes to the goal, while SARSA moves back and forth between two cells right next to the start. Notice how pale SARSA's values are.\nWhy? Remember the numbers from slide 3: never arriving is about −1, and a long path also gets close to −1. SARSA learns 'the way I actually play'. While the agent still makes many random moves, that random walk takes hundreds of steps in a long maze. The value of a reward that far away shrinks almost to nothing, and the agent stops seeing the goal. Once it falls into a loop, no more data comes from the goal.\nWe tested this explanation: when we let the agent look further ahead (γ = 0.999) or reduced randomness earlier, all 8 runs on the two collapse mazes succeeded (only 1 of 8 with the baseline settings).");

  // 13 · cliff
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Same property, opposite result on the cliff", { placeholder: "title" });
  img(s, "ucurum-yollar.png", M, 1.3, { w: W - 2 * M, alt: "Cliff map: Q-learning along the edge in 13 steps, SARSA one row in, 15 steps" });
  const uw = (W - 2 * M - 2 * 0.3) / 3;
  stat(s, M, 4.5, uw, 1.6, "0.066 / 0.352", "falls per episode (SARSA / Q): 5× fewer", { bigSize: 30 });
  stat(s, M + uw + 0.3, 4.5, uw, 1.6, "15 / 13 steps", "SARSA walks one row away from the edge", { bigSize: 30 });
  stat(s, M + 2 * (uw + 0.3), 4.5, uw, 1.6, "0.744 / 0.473", "mean return over training (SARSA / Q)", { bigSize: 30 });
  text(s, "On-policy values the way it explores; off-policy values what would happen with the best play.", { x: M, y: 6.3, w: W - 2 * M, h: 0.5, fontSize: 18, italic: true, color: C.text2 });
  s.addNotes("HAYRI · 12:00–12:45\nHere is the interesting part: the same property makes SARSA win on the cliff. Falling off the cliff costs −1 and sends you back to the start. SARSA takes into account that a random step could drop it off the cliff, so it walks one row in: 2 steps longer, but it falls 5 times less during training. Q-learning correctly concludes 'if I play perfectly, the edge is shortest', but it falls while walking along that edge during training.\nIn one sentence: on-policy values the way it explores; off-policy values what would happen with the best play.");

  // 14 · which is better
  s = slide("ICERIK", SECTIONS[3]);
  s.addText("Which model is better? It depends on the measure", { placeholder: "title" });
  [
    ["Shortest path after training", "our goal", "Q-learning", HEX.accent1, "optimal in 40 / 40 maze runs"],
    ["Few mistakes during training", "real robot, cliff", "SARSA", HEX.accent2, "5× fewer falls on the cliff"],
    ["Reliability with long paths", "large maze", "Q-learning", HEX.accent1, "SARSA collapsed in 7 / 20 runs on 31×31"],
  ].forEach(([goal, sub, winner, color, why], i) => {
    const y = 1.5 + i * 1.3;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y, w: W - 2 * M, h: 1.1, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
    text(s, goal, { x: M + 0.35, y: y + 0.17, w: 5.2, h: 0.45, fontSize: 19, bold: true, color: C.text2 });
    text(s, sub, { x: M + 0.35, y: y + 0.6, w: 5.2, h: 0.35, fontSize: 14, color: C.accent5 });
    s.addShape(pres.shapes.RECTANGLE, { x: 6.0, y: y + 0.4, w: 0.3, h: 0.3, fill: { color }, line: { color, width: 0.5 }, objectName: name("lejant") });
    text(s, winner, { x: 6.45, y: y + 0.2, w: 2.3, h: 0.7, fontSize: 22, bold: true, fontFace: THEME.headFontFace, valign: "middle" });
    text(s, why, { x: 8.85, y: y + 0.2, w: W - M - 9.1, h: 0.7, fontSize: 16, valign: "middle" });
  });
  text(s, "For our problem, Q-learning: the environment is deterministic and exploration is switched off after training. The demo uses Q-learning too.", { x: M, y: 5.6, w: W - 2 * M, h: 0.8, fontSize: 18, color: C.text2 });
  s.addNotes("HAYRI · 12:45–13:15\nSo the answer to 'which one is better' depends on the environment and on what we measure. If we want to know the shortest path after training, which is our goal, Q-learning. If mistakes during training are costly, for example with a real robot, SARSA. And in environments with long paths, Q-learning is more reliable.\nFor our problem Q-learning is better: the environment is deterministic and exploration is switched off once training ends.");

  // 15 · limits
  s = slide("ICERIK", SECTIONS[4]);
  s.addText("Limitations and next steps", { placeholder: "title" });
  const lw = 6.0;
  row(s, M, 1.4, lw, "Does not generalise to new maps", "The agent memorises the map. Add one wall and it must be retrained.", { h: 0.5 });
  row(s, M, 2.4, lw, "Path length drives the cost", "~0.1 M transitions on 15×15, ~1 M on 31×31. Right: the longer the path, the longer learning takes.", { h: 0.75 });
  row(s, M, 3.65, lw, "Sensitive to hyperparameters", "On 31×31 with 1000 episodes only 11 of 20 runs are optimal. γ's horizon made SARSA collapse.", { h: 0.75 });
  row(s, M, 4.9, lw, "With a known map, BFS always wins", "RL is valuable where the model is unknown.", { h: 0.45 });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 5.85, w: lw, h: 0.85, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2, width: 0.5 }, objectName: name("kart") });
  text(s, [{ text: "Next: ", options: { bold: true, color: C.text2 } }, { text: "DQN (a neural network instead of the Q-table, generalising across maps), Expected SARSA, slippery floors" }], { x: M + 0.25, y: 5.92, w: lw - 0.5, h: 0.72, fontSize: 15, valign: "middle" });
  img(s, "olcekleme.png", 6.95, 2.3, { w: W - M - 6.95, alt: "Scatter plot: the episode where the path stays optimal grows with the BFS path length" });
  s.addNotes("HAYRI · 13:15–14:00\nOur limitations: this agent memorises one map; add a single wall and it has to learn again. The cost grows with the map, especially with the path length: in the chart on the right, path length and learning time are almost linear. It is sensitive to settings: with the wrong episode count or exploration schedule the agent stays in a loop. And if you know the map, BFS is always better; RL is valuable where the map is unknown.\nAs a next step, replacing the table with a neural network, i.e. DQN, could let the agent generalise to different maps. That is where preprocessing (encoding, reward scale) becomes truly critical.");

  // 16 · questions
  s = slide("BASLIK", SECTIONS[4]);
  s.addText("Thank you · Questions", { placeholder: "title" });
  s.addText("An agent without the map can find the shortest path by trying.\nWhich method is better depends on what we measure.", { placeholder: "body" });
  pathRow(s, M + 0.2, 5.55);
  valueCard(s);
  text(s, "github.com/hayriakyldz07/rl-route-planning", { x: M + 0.2, y: 6.35, w: 7.3, h: 0.4, fontSize: 16, color: C.background2 });
  s.addNotes("HAYRI · 14:00–15:00 (Q&A; both answer, Mustafa takes data / preprocessing questions)\nLikely questions and short answers (details: docs/rapor.md §7.3):\n• Why not just use BFS? With a known map BFS is better; we solve the unknown-map case, and BFS is the referee.\n• What is your data set? The environments + the transitions the agent collects (~1 M per run on 31×31).\n• Did you scale the data? Rewards are in [−1, +1] by design; in tabular Q scaling does not change the policy, in DQN it would.\n• Why only two algorithms? They are the two core tabular RL methods and differ at exactly one point; we measured that difference in two environments with 20 runs each. The next candidate is Expected SARSA.\n• Can you fix SARSA in mazes? Yes: with γ = 0.999 or an earlier ε decay, 8/8.\n• Does it work on a new map? No, it must be retrained; the fix is a generalising method such as DQN.\n• Could it be luck? Every result comes from 20 runs; we report the median and the worst case together.");
}

async function main() {
  build();
  await pres.writeFile({ fileName: OUT });
  const helper = process.env.PPTX_THEME_HELPER;
  if (!helper) throw new Error("PPTX_THEME_HELPER is not set: the deck was written with Office's stock colours");
  const { applyTheme } = require(helper);
  await applyTheme(OUT, THEME);
  console.log(`written ${OUT}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
