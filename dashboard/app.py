"""Read-only training dashboard.

    streamlit run dashboard/app.py

Reads runs/<id>/events.jsonl written by `python -m routeplan.train`; never starts
or changes a run. The runs folder can be overridden with ROUTEPLAN_RUNS_DIR.
"""

from __future__ import annotations

import io
import math
import os
import time
from pathlib import Path
from typing import Any, Callable

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from matplotlib.colors import to_hex

from routeplan import plots
from routeplan.env import ACTION_NAMES
from routeplan.plots import default_window, moving_average
from routeplan.runlog import (
    ABORTED, FINISHED, INVALID, RUNNING, STALLED, STARTING, RunLog, list_runs,
)

RUNS_DIR = Path(os.environ.get("ROUTEPLAN_RUNS_DIR", Path(__file__).resolve().parent.parent / "runs"))
REFRESH_SECONDS = 2
# Categorical slots for the compare tab, in fixed order (never cycled; max 8 runs).
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
STATUS_TEXT = {
    RUNNING: "🔄 Running",
    FINISHED: "✅ Finished",
    ABORTED: "⛔ Aborted",
    STALLED: "⚠️ Possibly stalled (log has not grown for 60 s)",
    STARTING: "⏳ Starting",
    INVALID: "❌ Invalid (no events.jsonl)",
}
CELL_CSS = "display:flex;align-items:center;justify-content:center;border-radius:3px;"
GREEDY_MARK = "#f47230"  # outline of the greedy path in the density view (categorical slot 2)
BIG_MAP = 15  # above this size the heatmap drops its numbers (ADR 0016)
FIG_CACHE_SIZE = 64
EMPTY_TEXT = "No runs yet — start one with `python -m routeplan.train --config ...`."

st.set_page_config(page_title="rl-route-planning", page_icon="🧭", layout="wide")


# --- data -----------------------------------------------------------------------------------------


def get_log(path: Path) -> RunLog:
    """One RunLog per run per browser session, refreshed incrementally on every rerun."""
    logs: dict[str, RunLog] = st.session_state.setdefault("logs", {})
    key = str(path)
    if key not in logs:
        logs[key] = RunLog(path)
    logs[key].refresh()
    return logs[key]


def episodes_frame(log: RunLog) -> pd.DataFrame:
    df = pd.DataFrame(log.episodes,
                      columns=["episode", "return", "steps", "epsilon", "success", "falls"])
    window = default_window(log.total_episodes or len(df))
    df["success"] = df["success"].astype(float)
    df["falls"] = df["falls"].fillna(0).astype(float)  # runs before Phase 2 step 6 have no falls
    for col in ("return", "steps", "success", "falls"):
        df[f"{col}_ma"] = moving_average(df[col].to_numpy(), window)
    return df


def snapshot_cached(log: RunLog, kind: str, episode: int, build: Callable[[], Any]) -> Any:
    """Per-session cache for things derived from one snapshot (they never change once written).

    Streamlit re-renders every tab on each refresh; without this a 31x31 run would redraw
    two matplotlib figures every 2 seconds while training.
    """
    cache: dict = st.session_state.setdefault("snap_cache", {})
    key = (str(log.path), log.start.get("started_at"), kind, episode)
    if key not in cache:
        if len(cache) >= FIG_CACHE_SIZE:
            cache.pop(next(iter(cache)))  # drop the oldest entry
        cache[key] = build()
    return cache[key]


def figure_png(fig: Any) -> bytes:
    """PNG at most ~1000 px wide: big-map figures are drawn at screen size, not poster size."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=min(110, 1000 / fig.get_figwidth()), facecolor=plots.SURFACE)
    return buf.getvalue()


def snapshot_greedy_path(log: RunLog, snap: dict) -> list:
    return snapshot_cached(log, "greedy", snap["episode"], lambda: log.greedy_path(snap["q"]))


# --- charts ---------------------------------------------------------------------------------------


def series_chart(df: pd.DataFrame, col: str, title: str, raw: bool = True,
                 rule: float | None = None, fmt: str = ".3f") -> alt.LayerChart:
    """One measure over episodes: faint raw line, solid moving average, hover readout."""
    y = f"{col}_ma" if raw else col
    base = alt.Chart(df).encode(x=alt.X("episode:Q", title="Episode"))
    hover = alt.selection_point(fields=["episode"], nearest=True, on="pointerover",
                                empty=False, clear="pointerout")
    layers = []
    if raw:
        layers.append(base.mark_line(color=plots.SERIES_FAINT, strokeWidth=1)
                      .encode(y=alt.Y(f"{col}:Q", title=title)))
    layers.append(base.mark_line(color=plots.SERIES, strokeWidth=2)
                  .encode(y=alt.Y(f"{y}:Q", title=title)))
    if rule is not None:
        layers.append(alt.Chart(pd.DataFrame({"v": [rule]}))
                      .mark_rule(color=plots.INK_2, strokeWidth=1).encode(y="v:Q"))
    tooltip = [alt.Tooltip("episode:Q", title="episode")]
    if raw:
        tooltip += [alt.Tooltip(f"{col}:Q", title="bu episode", format=fmt),
                    alt.Tooltip(f"{y}:Q", title="ortalama", format=fmt)]
    else:
        tooltip.append(alt.Tooltip(f"{col}:Q", title=title, format=fmt))
    layers.append(base.mark_rule(color=plots.AXIS_LINE)
                  .encode(opacity=alt.condition(hover, alt.value(1), alt.value(0)), tooltip=tooltip)
                  .add_params(hover))
    return alt.layer(*layers).properties(height=220)


def snapshot_frame(log: RunLog) -> pd.DataFrame:
    """Greedy length per snapshot (Phase 2 runs only; empty for older runs)."""
    rows = [
        {"episode": s["episode"], "greedy": s["greedy_length"],
         "status": "reached goal" if s["greedy_reached_goal"] else "did not reach goal"}
        for s in log.snapshots if "greedy_length" in s
    ]
    return pd.DataFrame(rows, columns=["episode", "greedy", "status"])


def greedy_chart(df: pd.DataFrame, bfs_length: int) -> alt.LayerChart:
    """Greedy path length at each snapshot vs the BFS optimum, log scale.

    Snapshots whose greedy rollout never reached G sit at max_steps (it was cut there).
    """
    states = ["reached goal", "did not reach goal"]
    y = alt.Y("greedy:Q", title="Greedy path (steps, log scale)", scale=alt.Scale(type="log"))
    base = alt.Chart(df).encode(x=alt.X("episode:Q", title="Episode"), y=y)
    line = base.mark_line(color=plots.SERIES_FAINT, strokeWidth=1.5)
    points = base.mark_point(size=60, filled=True, opacity=1).encode(
        color=alt.Color("status:N", title=None,
                        scale=alt.Scale(domain=states, range=[plots.SERIES, plots.INK_2])),
        shape=alt.Shape("status:N", title=None, scale=alt.Scale(domain=states, range=["circle", "cross"])),
        tooltip=[alt.Tooltip("episode:Q"), alt.Tooltip("greedy:Q", title="greedy steps"),
                 alt.Tooltip("status:N", title="result")],
    )
    bfs = pd.DataFrame({"v": [bfs_length], "t": [f"BFS = {bfs_length}"]})
    rule = alt.Chart(bfs).mark_rule(color=plots.INK_2, strokeWidth=1).encode(y="v:Q")
    label = alt.Chart(bfs).mark_text(align="left", dx=4, dy=-6, color=plots.INK_2).encode(
        y="v:Q", x=alt.value(0), text="t:N")
    return alt.layer(line, rule, label, points).properties(height=220)


def assign_colors(selected: list[str]) -> dict[str, str]:
    """A run keeps its color while it stays selected (removing one never repaints others)."""
    slots: dict[str, int] = st.session_state.setdefault("color_slots", {})
    for name in list(slots):
        if name not in selected:
            del slots[name]
    for name in selected:
        if name not in slots:
            slots[name] = min(set(range(len(PALETTE))) - set(slots.values()))
    return {name: PALETTE[slots[name]] for name in selected}


# --- grid replay ------------------------------------------------------------------------------------


def cell_px(log: RunLog) -> int:
    """Cell size that keeps the grid around 480 px wide (ADR 0016)."""
    m = log.grid_map
    return max(14, min(64, 480 // max(m.height, m.width)))


def grid_html(log: RunLog, cells: list[str]) -> str:
    m, size = log.grid_map, cell_px(log)
    gap = 3 if size >= 24 else 2
    return (
        f"<div style='display:grid;grid-template-columns:repeat({m.width},{size}px);"
        f"grid-auto-rows:{size}px;gap:{gap}px;font-family:sans-serif;font-size:{max(9, size // 3)}px'>"
        + "".join(cells)
        + "</div>"
    )


def trajectory_html(log: RunLog, trajectory: list[list[int]], step: int) -> str:
    """The map with cells visited up to `step` shaded and the agent's current cell marked."""
    m = log.grid_map
    size = cell_px(log)
    visited: dict[tuple[int, int], int] = {}
    for r, c in trajectory[: step + 1]:
        visited[(r, c)] = visited.get((r, c), 0) + 1
    agent = tuple(trajectory[step])
    cells = []
    for r in range(m.height):
        for c in range(m.width):
            cell = (r, c)
            bg, fg, text = plots.CELL_FREE, plots.INK, ""
            if cell in m.walls:
                bg = plots.CELL_WALL
            elif cell in m.cliffs:
                bg, fg, text = plots.CELL_CLIFF, plots.CLIFF_INK, "<b>~</b>"
            elif cell in visited:
                bg = plots.CELL_PATH
                if visited[cell] > 1 and size >= 28:
                    text = f"<span style='font-size:10px;color:{plots.INK_2}'>{visited[cell]}×</span>"
            if cell == m.start:
                text = "<b>S</b>"
            if cell == m.goal:
                text = "<b>G</b>"
            if cell == agent:
                bg, fg, text = plots.SERIES, "#ffffff", "<b>A</b>"
            cells.append(f"<div style='{CELL_CSS}background:{bg};color:{fg}'>{text}</div>")
    return grid_html(log, cells)


def density_html(log: RunLog, trajectory: list[list[int]], greedy: list) -> str:
    """Visits per cell in one episode (one-hue ramp, log-scaled) with the greedy path outlined."""
    m = log.grid_map
    size = cell_px(log)
    counts: dict[tuple[int, int], int] = {}
    for r, c in trajectory:
        counts[(r, c)] = counts.get((r, c), 0) + 1
    top = math.log1p(max(counts.values()))
    on_greedy = {tuple(cell) for cell in greedy}
    ring = max(2, size // 8)
    cells = []
    for r in range(m.height):
        for c in range(m.width):
            cell = (r, c)
            bg, fg, text, extra = plots.CELL_FREE, plots.INK, "", ""
            if cell in m.walls:
                bg = plots.CELL_WALL
            elif cell in m.cliffs:
                bg, fg, text = plots.CELL_CLIFF, plots.CLIFF_INK, "<b>~</b>"
            elif cell in counts:
                shade = math.log1p(counts[cell]) / top if top else 1.0
                bg = to_hex(plots.SEQ_BLUE(shade))
                fg = "#ffffff" if shade > 0.55 else plots.INK
                if size >= 28:
                    text = str(counts[cell])
            if cell in on_greedy and cell not in m.walls and cell not in m.cliffs:
                extra = f"box-shadow:inset 0 0 0 {ring}px {GREEDY_MARK};"
            if cell == m.start:
                text = "<b>S</b>"
            if cell == m.goal:
                text = "<b>G</b>"
            cells.append(f"<div style='{CELL_CSS}background:{bg};color:{fg};{extra}'>{text}</div>")
    return grid_html(log, cells)


# --- tabs -------------------------------------------------------------------------------------------


def metrics_tab(log: RunLog) -> None:
    status = log.status()
    total = log.total_episodes or 0
    done = len(log.episodes)
    cols = st.columns(5)
    cols[0].metric("Status", STATUS_TEXT[status].split(" (")[0])
    cols[1].metric("Episode", f"{done} / {total}")
    cols[2].metric("BFS shortest path", log.bfs_length)
    if log.end is not None:
        greedy = log.end["greedy_length"] if log.end.get("greedy_reached_goal", True) else "did not reach goal"
        cols[3].metric("Greedy path", greedy)
        cols[4].metric("Optimal?", "✅ Yes" if log.end["optimal"] else "❌ No")
    else:
        cols[3].metric("Greedy path", "—")
        cols[4].metric("Optimal?", "—")
    if status == STALLED:
        st.warning(STATUS_TEXT[STALLED])
    if total:
        st.progress(min(done / total, 1.0))
    if not log.episodes:
        st.info("No episodes yet.")
        return

    snaps = snapshot_frame(log)
    if snaps.empty:
        st.caption("This run has no per-snapshot greedy measurement (a run from before Phase 2).")
    else:
        optimal = snaps[(snaps["status"] == "reached goal") & (snaps["greedy"] == log.bfs_length)]
        first = f"first optimal at **episode {int(optimal['episode'].iloc[0])}**" \
            if not optimal.empty else "not optimal yet"
        st.markdown(f"**Greedy policy (ε=0) at every snapshot:** {first}. "
                    "This is the real learning signal; the steps chart below measures training behaviour with ε.")
        st.altair_chart(greedy_chart(snaps, log.bfs_length), width="stretch")

    df = episodes_frame(log)
    st.caption(f"Faint line: every episode · solid line: moving average "
               f"({default_window(total or done)} episodes). The grey line in the steps chart is the BFS length.")
    left, right = st.columns(2)
    left.altair_chart(series_chart(df, "return", "Return"), width="stretch")
    right.altair_chart(series_chart(df, "steps", "Steps", rule=log.bfs_length, fmt=".1f"),
                       width="stretch")
    left.altair_chart(series_chart(df, "success", "Success rate", fmt=".0%"),
                      width="stretch")
    right.altair_chart(series_chart(df, "epsilon", "Epsilon (ε)", raw=False),
                       width="stretch")
    if log.grid_map.cliffs:
        algorithm = log.start["config"].get("algorithm", "q_learning")
        st.markdown(f"**Cliff falls** ({algorithm}): every fall means the `rewards.cliff` penalty "
                    f"and a return to S. {int(df['falls'].sum())} falls in total.")
        left.altair_chart(series_chart(df, "falls", "Falls", fmt=".2f"),
                          width="stretch")


def snapshot_picker(log: RunLog, key: str, follow: bool) -> dict | None:
    if not log.snapshots:
        st.info("No snapshots yet.")
        return None
    options = [s["episode"] for s in log.snapshots]
    if follow:
        st.caption(f"🔴 Live follow: latest snapshot (episode {options[-1]}). "
                   "Turn off live follow in the sidebar to pick one by hand.")
        return log.snapshots[-1]
    if len(options) == 1:
        episode = options[0]
        st.caption(f"Snapshot: episode {episode}")
    else:
        episode = st.select_slider("Snapshot (episode)", options=options, value=options[-1],
                                   key=f"{key}_{log.name}")
    return log.snapshot(episode)


VIEWS = ["Visit density", "Step by step"]


def replay_tab(log: RunLog, follow: bool) -> None:
    snap = snapshot_picker(log, "replay", follow)
    if snap is None:
        return
    traj = snap["trajectory"]
    ep = log.episode(snap["episode"])
    if ep is not None:
        result = "reached goal ✅" if ep["success"] else "timed out ❌"
        fell = f" · fell off the cliff {ep['falls']} times" if ep.get("falls") else ""
        st.markdown(f"**Episode {ep['episode']}** · ε = {ep['epsilon']:.3f} · "
                    f"{ep['steps']} steps · return {ep['return']:.2f} · {result}{fell} "
                    f"· BFS: {log.bfs_length}")

    if follow:
        view = VIEWS[0]  # animation is impractical while refreshing every 2 s (ADR 0016)
    else:
        long_episode = len(traj) > 300 or max(log.grid_map.height, log.grid_map.width) > BIG_MAP
        view = st.radio("View", VIEWS, index=0 if long_episode else 1, horizontal=True,
                        key=f"view_{log.name}")

    if view == VIEWS[0]:
        greedy = snapshot_greedy_path(log, snap)
        free = log.grid_map.n_cells - len(log.grid_map.walls)
        visited = len({tuple(c) for c in traj})
        st.caption(f"Colour: how often the cell was entered in this episode (dark = often, log scale). "
                   f"Orange outline: greedy path with this snapshot's Q ({len(greedy) - 1} steps). "
                   f"Visited cells: {visited} / {free}.")
        st.html(density_html(log, traj, greedy))
        return

    st.caption("This is the behaviour during training (a random move with probability ε). "
               "Staying in the same cell = bumping into a wall/border. '3×' = the cell was entered 3 times so far."
               + (" A sudden jump to S = a fall off the cliff." if log.grid_map.cliffs else ""))
    n_steps = len(traj) - 1
    c1, c2, c3 = st.columns([4, 1, 1])
    step = c1.slider("Step", 0, n_steps, n_steps, key=f"step_{log.name}_{snap['episode']}") \
        if n_steps > 0 else 0
    speed = c2.selectbox("Speed", [0.02, 0.05, 0.15, 0.4], index=2,
                         format_func=lambda s: f"{s} s/step", key="speed")
    play = c3.button("▶ Play", key="play", width="stretch")
    frame = st.empty()
    if play:
        for i in range(n_steps + 1):
            frame.html(trajectory_html(log, traj, i) + f"<p>step {i} / {n_steps}</p>")
            time.sleep(speed)
    else:
        frame.html(trajectory_html(log, traj, step) + f"<p>step {step} / {n_steps}</p>")


def q_tab(log: RunLog, follow: bool) -> None:
    snap = snapshot_picker(log, "q", follow)
    if snap is None:
        return
    q = np.asarray(snap["q"], dtype=np.float64)
    m = log.grid_map
    path = snapshot_greedy_path(log, snap)
    reached = path[-1] == m.goal
    verdict = ("✅ optimal" if log.is_optimal(path) else "❌ not optimal") if reached \
        else "❌ does not reach the goal (loop)"
    st.markdown(f"**Greedy (ε=0) path with the Q at the end of episode {snap['episode']}:** "
                f"{len(path) - 1} steps · BFS {log.bfs_length} · {verdict}")

    big = max(m.height, m.width) > BIG_MAP
    arrows = snapshot_cached(log, "arrows", snap["episode"], lambda: figure_png(
        plots.policy_arrows(m, q, path, title="Policy arrows + greedy path", q_init=log.q_init)))
    heat = snapshot_cached(log, "heat", snap["episode"], lambda: figure_png(
        plots.q_heatmap(m, q, title="max-Q (per cell)", annotate=not big)))
    left, right = st.columns(2)
    left.image(arrows, width="stretch")
    right.image(heat, width="stretch")
    if big:
        st.caption(f"On a {m.height}x{m.width} map the heatmap has no numbers; the values are in the table below.")

    rows = []
    for r in range(m.height):
        for c in range(m.width):
            if (r, c) in m.walls or (r, c) in m.cliffs or (r, c) == m.goal:
                continue
            values = q[r * m.width + c]
            rows.append({"state": r * m.width + c, "cell": f"({r},{c})",
                         **dict(zip(ACTION_NAMES, values)),
                         "greedy": "?" if np.all(values == log.q_init)
                         else ACTION_NAMES[int(np.argmax(values))]})
    table = pd.DataFrame(rows).set_index("state")
    st.markdown("**Q-table** (walls, cliffs and the goal left out; the highest value in each row in bold)")
    st.dataframe(
        table.style.format("{:.3f}", subset=list(ACTION_NAMES))
        .highlight_max(axis=1, subset=list(ACTION_NAMES), props="font-weight: bold;"),
        width="stretch",
    )


GREEDY_METRIC = "Greedy path length (at snapshots)"
METRICS = {
    "Return (average)": ("return_ma", ".3f"),
    "Steps (average)": ("steps_ma", ".1f"),
    "Success rate (average)": ("success_ma", ".0%"),
    "Epsilon": ("epsilon", ".3f"),
    "Falls (average)": ("falls_ma", ".2f"),
    GREEDY_METRIC: ("greedy", "d"),
}


def compare_tab(logs: list[RunLog]) -> None:
    if not logs:
        st.info("Pick the runs to compare in the sidebar.")
        return
    c1, c2 = st.columns([2, 1])
    label = c1.selectbox("Measure", list(METRICS), key="cmp_metric")
    normalize = c2.checkbox("Normalise the episode axis (0–1)", key="cmp_norm",
                            help="To compare runs of different lengths on one scale.")
    col, fmt = METRICS[label]
    frames = []
    for log in logs:
        df = snapshot_frame(log) if label == GREEDY_METRIC else \
            (episodes_frame(log) if log.episodes else pd.DataFrame())
        if df.empty:
            continue
        total = log.total_episodes or (int(df["episode"].max()) + 1)
        frames.append(pd.DataFrame({
            "run": log.name,
            "x": df["episode"] / max(total - 1, 1) if normalize else df["episode"],
            "value": df[col],
        }))
    if not frames:
        st.info("The selected runs have no data for this measure"
                + (" (the greedy measurement exists in Phase 2 runs)." if label == GREEDY_METRIC else "."))
        return
    data = pd.concat(frames, ignore_index=True)
    colors = assign_colors([log.name for log in logs])
    x_title = "Fraction of training" if normalize else "Episode"
    y_scale = alt.Scale(type="log") if label == GREEDY_METRIC else alt.Undefined
    chart = (
        alt.Chart(data)
        .mark_line(strokeWidth=2, point=label == GREEDY_METRIC)
        .encode(
            x=alt.X("x:Q", title=x_title),
            y=alt.Y("value:Q", title=label, scale=y_scale),
            color=alt.Color("run:N", title="Run", scale=alt.Scale(
                domain=list(colors), range=list(colors.values()))),
            tooltip=[alt.Tooltip("run:N"), alt.Tooltip("x:Q", title=x_title, format=".3~f"),
                     alt.Tooltip("value:Q", title=label, format=fmt)],
        )
        .properties(height=380)
    )
    st.altair_chart(chart, width="stretch")
    st.dataframe(pd.DataFrame([{
        "run": log.name,
        "status": STATUS_TEXT[log.status()],
        "algorithm": log.start["config"].get("algorithm", "q_learning"),
        "episode": len(log.episodes),
        "BFS": log.bfs_length,
        "greedy": log.end["greedy_length"] if log.end else None,
        "optimal": log.end["optimal"] if log.end else None,
    } for log in logs]), hide_index=True, width="stretch")


# --- page -------------------------------------------------------------------------------------------


def main() -> None:
    st.title("🧭 rl-route-planning")
    runs = list_runs(RUNS_DIR)
    if not runs:
        st.info(EMPTY_TEXT)
        return

    by_name = {r.name: r for r in runs}
    label = {r.name: r.name if r.valid else f"{r.name} (invalid)" for r in runs}
    with st.sidebar:
        st.header("Run")
        primary = st.selectbox("Run to inspect", list(by_name), format_func=label.get,
                               key="primary")
        compare = st.multiselect("Runs to compare", list(by_name),
                                 default=[primary], format_func=label.get, max_selections=8,
                                 key="compare")
        auto = st.toggle(f"Auto refresh ({REFRESH_SECONDS} s)", value=True, key="auto",
                         help="Refreshes only while one of the selected runs is still training.")
        follow_on = st.toggle("Live follow", value=True, key="follow",
                              help="While the inspected run is training, the Replay and Q tabs "
                                   "show the latest snapshot on every refresh.")
        st.caption(f"Folder: `{RUNS_DIR}`")
        st.button("Refresh the run list")

    def live_names() -> set[str]:
        names = {primary, *compare}
        return {n for n in names
                if by_name[n].valid and get_log(by_name[n].path).status() in (RUNNING, STARTING)}

    live = auto and bool(live_names())

    def body() -> None:
        if live and not live_names():
            st.rerun()  # training just finished: full rerun switches auto-refresh off
        info = by_name[primary]
        tabs = st.tabs(["📈 Metrics", "▶️ Replay", "🔢 Q", "⚖️ Compare"])
        log = get_log(info.path) if info.valid else None
        follow = follow_on and log is not None and log.status() in (RUNNING, STARTING)
        renders = (metrics_tab, lambda lg: replay_tab(lg, follow), lambda lg: q_tab(lg, follow))
        for tab, render in zip(tabs[:3], renders):
            with tab:
                if log is None:
                    st.warning(f"`{info.name}` is invalid: `events.jsonl` not found.")
                elif log.start is None:
                    st.info("The run is starting; no `run_start` event yet.")
                else:
                    render(log)
        with tabs[3]:
            compare_tab([get_log(by_name[n].path) for n in compare
                         if by_name[n].valid and get_log(by_name[n].path).start is not None])

    st.fragment(body, run_every=REFRESH_SECONDS if live else None)()


main()
