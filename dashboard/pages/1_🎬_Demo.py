"""Live demo for the presentation (Phase 3, ADR 0018).

    streamlit run dashboard/app.py   ->  "Demo" in the sidebar menu

The one page of the dashboard that trains: a maze is generated in memory, the agent is
trained in memory with the CLI's own loop, and the run is shown as one animation (max-Q
spreading out from G, greedy path on top) plus a film strip. Nothing is written to disk;
the read-only dashboard (app.py) is unchanged.
"""

from __future__ import annotations

import random
import time

import streamlit as st

from routeplan import demo, plots
from routeplan.bfs import shortest_path_length

st.set_page_config(page_title="Demo · rl-route-planning", page_icon="🎬", layout="wide",
                   initial_sidebar_state="collapsed")

# Projector-friendly: bigger widget text, and no fading of not-yet-redrawn elements while the
# script runs (during the animation everything below the grid would look greyed out).
CSS = """
<style>
.block-container {padding-top: 2rem;}
.stMarkdown p, .stCaption, label, .stRadio div {font-size: 1.1rem;}
.stButton button p, [data-testid="stWidgetLabel"] p, .stSelectbox div,
[data-testid="stExpander"] summary p {font-size: 1.15rem;}
[data-stale="true"] {opacity: 1 !important; transition: none !important;}
.demo-banner {font-size: 2rem; font-weight: 650; margin: 0.4rem 0 0.2rem 0;}
.demo-sub {font-size: 1.2rem; color: #666666; margin-bottom: 0.6rem;}
.demo-legend span.chip {display:inline-block; width:1.1em; height:1.1em; border-radius:3px;
                        vertical-align:middle; margin-right:0.35em;}
.demo-frame-label {font-weight: 650; font-size: 1.05rem; margin-bottom: 0;}
</style>
"""
SPEEDS = {"Fast": 0.08, "Normal": 0.25, "Slow": 0.6}
# Height left for the animated grid: the window minus the controls and the result lines
# above it (measured in the browser, step 4), so the goal row stays on screen.
GRID_HEIGHT = "calc(100vh - 500px)"


def size_label(n: int) -> str:
    return f"{n}×{n}"


def new_maze_seed() -> None:
    """🎲: a random maze number (callback, so it runs before the number input is drawn)."""
    st.session_state.maze_seed = random.randint(*demo.MAZE_SEED_RANGE)


def train(maze, key: tuple, episodes: int, slot) -> None:
    """Train into session state, showing progress in `slot`.

    `slot` is an st.empty() created on every run at the same place: a progress bar that
    exists only in the training run would shift every later element by one, and Streamlit
    would then keep the old elements on screen next to the new ones.
    """
    step = max(1, episodes // 100)

    def progress(done: int, total: int) -> None:
        if done % step == 0 or done == total:
            slot.progress(done / total, text=f"Training… episode {done:,} / {total:,}")

    slot.progress(0.0, text="Training…")
    st.session_state.run = demo.train_in_memory(maze, episodes, progress=progress)
    st.session_state.run_key = key
    slot.empty()


def legend_html() -> str:
    def chip(color: str, extra: str = "") -> str:
        return f"<span class='chip' style='background:{color};{extra}'></span>"

    rows = [
        (chip("#0e3d7e"), "high value (close to G)"),
        (chip("#cce3fd"), "low value (far from G)"),
        (chip(demo.UNVISITED), "never updated"),
        (chip("#ffffff", f"box-shadow:inset 0 0 0 3px {demo.PATH_MARK};"), "greedy path (ε = 0)"),
        (chip(plots.CELL_WALL), "wall"),
    ]
    return ("<div class='demo-legend' style='line-height:1.9'>"
            + "<br>".join(f"{c}{t}" for c, t in rows) + "</div>")


def frame_caption(run: demo.DemoRun, snap: demo.Snapshot) -> str:
    mask = demo.updated_mask(run.grid_map, snap.q, run.q_init)
    updated = sum(bool(mask[cell]) for cell in demo._shown_cells(run.grid_map))
    total = len(demo._shown_cells(run.grid_map))
    greedy = f"**{snap.length} steps**" if snap.reached else "**does not reach the goal**"
    eps = f" · ε = {snap.epsilon:.2f}" if snap.epsilon is not None else ""
    return (f"Episode **{snap.episode + 1:,}** / {run.episodes:,}{eps}  \n"
            f"Greedy path: {greedy} · BFS {run.bfs_length}  \n"
            f"Updated cells: {updated} / {total}")


def result_banner(run: demo.DemoRun) -> None:
    if run.outcome == "optimal":
        text = f"✅ Agent {run.length} steps · BFS {run.bfs_length} steps — shortest path found"
    elif run.outcome == "longer":
        text = f"⚠️ Agent {run.length} steps · BFS {run.bfs_length} steps"
    else:
        text = f"❌ Agent does not reach the goal · BFS {run.bfs_length} steps"
    st.markdown(f"<div class='demo-banner'>{text}</div>", unsafe_allow_html=True)
    st.caption(f"{run.episodes:,} episodes · {run.duration_s:.1f} s · "
               f"{run.env_steps:,} environment steps, i.e. that many (s, a, r, s′) transitions collected")
    if run.outcome == "longer":
        st.info("**Two nearly equal paths.** The maze has two routes of almost the same length. "
                "The agent rarely visited the shorter corridor, so it picked the slightly longer "
                f"route it knows well ({run.length - run.bfs_length} extra steps). Longer training "
                "does not fix this (finding 5 of the scaling experiment).")
    elif run.outcome == "loop":
        st.warning(f"The greedy policy is stuck in a loop: cut off after {run.length} steps "
                   "(`max_steps`). The value wave has not reached S yet; the episode budget was "
                   "too small for this maze.")


def animation(run: demo.DemoRun, key: tuple) -> None:
    norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
    episodes = [s.episode for s in run.snapshots]
    by_episode = {s.episode: s for s in run.snapshots}
    left, right = st.columns([3, 2], gap="large")
    with right:
        st.markdown("**How to read it**")
        st.html(legend_html())
        st.caption("Colour: the Q value of the cell's best move. The scale is the same in every "
                   "frame. Hover over a cell to see its four Q values.")
        chosen = st.select_slider("Snapshot (episode)", options=episodes, value=episodes[-1],
                                  format_func=lambda e: f"{e + 1:,}", key=f"frame_{key}")
        c1, c2 = st.columns(2)
        speed = c1.selectbox("Speed", list(SPEEDS), index=1, key="speed")
        play = c2.button("▶ Play", key="play", width="stretch")
        info = st.empty()
    with left:
        grid = st.empty()

    def show(snap: demo.Snapshot) -> None:
        grid.html(demo.grid_html(run.grid_map, snap.q, snap.path, norm, run.q_init,
                                  max_height=GRID_HEIGHT))
        info.markdown(frame_caption(run, snap))

    if play:
        for snap in run.snapshots:
            show(snap)
            time.sleep(SPEEDS[speed])
    else:
        show(by_episode[chosen])


def film_strip(run: demo.DemoRun) -> None:
    frames = demo.film_frames(run.snapshots, run.bfs_length)
    if not frames:
        return
    st.subheader("Film strip")
    st.caption("The agent does not find a long path and then shorten it: the value spreads "
               "back from G, and the moment the wave reaches S the path appears at its shortest.")
    norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
    n = max(run.grid_map.height, run.grid_map.width)
    size = max(5, min(28, 190 // n))
    for col, frame in zip(st.columns(len(frames)), frames):
        snap = frame.snapshot
        with col:
            st.markdown(f"<p class='demo-frame-label'>{frame.label}</p>", unsafe_allow_html=True)
            st.caption(f"ep {snap.episode + 1:,} · "
                       + (f"{snap.length} steps" if snap.reached else "no arrival"))
            st.html(demo.grid_html(run.grid_map, snap.q, snap.path, norm, run.q_init, size=size))


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title("🎬 An agent that learns the shortest route")
    st.markdown("<div class='demo-sub'>Tabular Q-learning · reward: goal +1, step −0.01, "
                "wall bump −0.1 · the agent does not know the map, it learns by trying</div>",
                unsafe_allow_html=True)
    st.session_state.setdefault("maze_seed", 1)

    c1, c2, c3, c4 = st.columns([2, 3, 2, 2], vertical_alignment="bottom")
    size = c1.radio("Size", demo.SIZES, index=1, format_func=size_label, horizontal=True,
                    key="size")
    loop_name = c2.radio("Loops", list(demo.LOOPS), index=1, horizontal=True, key="loop",
                         help="Single path: a perfect maze. More loops open alternative routes and "
                              "shortcuts.")
    c3.button("🎲 New maze", on_click=new_maze_seed, key="new_maze", width="stretch")
    go = c4.button("▶ Find the shortest route", type="primary", key="train", width="stretch")
    with st.expander("Maze number (to rebuild a maze you rehearsed with)"):
        st.number_input("Maze number", *demo.MAZE_SEED_RANGE, step=1, key="maze_seed")

    loop = demo.LOOPS[loop_name]
    seed = int(st.session_state.maze_seed)
    maze = demo.make_maze(size, loop, seed)
    key = (size, loop, seed)
    episodes = demo.DEMO_EPISODES[(size, loop)]

    st.markdown(f"**Maze #{seed}** · {size_label(size)} · BFS shortest path "
                f"**{shortest_path_length(maze)} steps** · free cells {demo.free_cells(maze)} · "
                f"training {episodes:,} episodes")

    slot = st.empty()  # progress bar while training; always created (see train())
    run = st.session_state.get("run")
    if go:
        train(maze, key, episodes, slot)
        run = st.session_state.run
    elif run is not None and st.session_state.get("run_key") != key:
        run = None  # the controls changed since that run: never show a stale result

    if run is None:
        st.html(demo.grid_html(maze, max_height=GRID_HEIGHT))
        st.caption("▶ Find the shortest route: the agent is trained from scratch on this maze "
                   "(in memory; no files are written).")
        return

    result_banner(run)
    if run.outcome == "loop" and st.button(f"Train longer ({2 * run.episodes:,} episodes)",
                                           key="longer"):
        train(maze, key, 2 * run.episodes, slot)
        st.rerun()
    # The film strip is drawn first (into the lower container): while the animation plays,
    # everything not yet drawn in this run would otherwise still show the previous run.
    anim_box, film_box = st.container(), st.container()
    with film_box:
        film_strip(run)
    with anim_box:
        animation(run, key + (run.episodes,))


main()
