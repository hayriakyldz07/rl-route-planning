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
SPEEDS = {"Hızlı": 0.08, "Normal": 0.25, "Yavaş": 0.6}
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
            slot.progress(done / total, text=f"Eğitiliyor… episode {done:,} / {total:,}")

    slot.progress(0.0, text="Eğitiliyor…")
    st.session_state.run = demo.train_in_memory(maze, episodes, progress=progress)
    st.session_state.run_key = key
    slot.empty()


def legend_html() -> str:
    def chip(color: str, extra: str = "") -> str:
        return f"<span class='chip' style='background:{color};{extra}'></span>"

    rows = [
        (chip("#0e3d7e"), "yüksek değer (G'ye yakın)"),
        (chip("#cce3fd"), "düşük değer (G'den uzak)"),
        (chip(demo.UNVISITED), "hiç güncellenmedi"),
        (chip("#ffffff", f"box-shadow:inset 0 0 0 3px {demo.PATH_MARK};"), "greedy yol (ε = 0)"),
        (chip(plots.CELL_WALL), "duvar"),
    ]
    return ("<div class='demo-legend' style='line-height:1.9'>"
            + "<br>".join(f"{c}{t}" for c, t in rows) + "</div>")


def frame_caption(run: demo.DemoRun, snap: demo.Snapshot) -> str:
    mask = demo.updated_mask(run.grid_map, snap.q, run.q_init)
    updated = sum(bool(mask[cell]) for cell in demo._shown_cells(run.grid_map))
    total = len(demo._shown_cells(run.grid_map))
    greedy = f"**{snap.length} adım**" if snap.reached else "**hedefe varamıyor**"
    eps = f" · ε = {snap.epsilon:.2f}" if snap.epsilon is not None else ""
    return (f"Episode **{snap.episode + 1:,}** / {run.episodes:,}{eps}  \n"
            f"Greedy yol: {greedy} · BFS {run.bfs_length}  \n"
            f"Güncellenmiş hücre: {updated} / {total}")


def result_banner(run: demo.DemoRun) -> None:
    if run.outcome == "optimal":
        text = f"✅ Ajan {run.length} adım · BFS {run.bfs_length} adım — en kısa yol bulundu"
    elif run.outcome == "longer":
        text = f"⚠️ Ajan {run.length} adım · BFS {run.bfs_length} adım"
    else:
        text = f"❌ Ajan hedefe varamıyor · BFS {run.bfs_length} adım"
    st.markdown(f"<div class='demo-banner'>{text}</div>", unsafe_allow_html=True)
    st.caption(f"{run.episodes:,} episode · {run.duration_s:.1f} sn · "
               f"{run.env_steps:,} ortam adımı, yani o kadar (s, a, r, s′) geçişi toplandı")
    if run.outcome == "longer":
        st.info("**Neredeyse eşit iki yol.** Labirentte uzunlukları birbirine çok yakın iki "
                f"rota var. Ajan, az uğradığı kısa koridoru yeterince denemediği için biraz uzun "
                f"ama iyi bildiği yolu seçti ({run.length - run.bfs_length} adım fazla). Daha uzun "
                "eğitim bunu düzeltmez; ölçekleme deneyinin 5. bulgusu.")
    elif run.outcome == "loop":
        st.warning(f"Greedy politika döngüde: {run.length} adımda (`max_steps`) kesildi. Değer "
                   "dalgası henüz S'ye ulaşmadı; bu labirent için episode bütçesi yetmedi.")


def animation(run: demo.DemoRun, key: tuple) -> None:
    norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
    episodes = [s.episode for s in run.snapshots]
    by_episode = {s.episode: s for s in run.snapshots}
    left, right = st.columns([3, 2], gap="large")
    with right:
        st.markdown("**Nasıl okunur**")
        st.html(legend_html())
        st.caption("Renk: hücrenin en iyi hamlesinin Q değeri. Ölçek bütün karelerde aynı. "
                   "Hücrenin üzerine gelince dört Q değeri görünür.")
        chosen = st.select_slider("Snapshot (episode)", options=episodes, value=episodes[-1],
                                  format_func=lambda e: f"{e + 1:,}", key=f"frame_{key}")
        c1, c2 = st.columns(2)
        speed = c1.selectbox("Hız", list(SPEEDS), index=1, key="speed")
        play = c2.button("▶ Oynat", key="play", width="stretch")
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
    st.subheader("Film şeridi")
    st.caption("Ajan uzun bir yol bulup kısaltmıyor: değer G'den geriye yayılıyor, dalga S'ye "
               "ulaştığı anda yol en kısa hâliyle ortaya çıkıyor.")
    norm = demo.value_norm(run.snapshots, run.grid_map, run.q_init)
    n = max(run.grid_map.height, run.grid_map.width)
    size = max(5, min(28, 190 // n))
    for col, frame in zip(st.columns(len(frames)), frames):
        snap = frame.snapshot
        with col:
            st.markdown(f"<p class='demo-frame-label'>{frame.label}</p>", unsafe_allow_html=True)
            st.caption(f"ep {snap.episode + 1:,} · "
                       + (f"{snap.length} adım" if snap.reached else "varamıyor"))
            st.html(demo.grid_html(run.grid_map, snap.q, snap.path, norm, run.q_init, size=size))


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title("🎬 En kısa rotayı öğrenen ajan")
    st.markdown("<div class='demo-sub'>Tabular Q-learning · ödül: hedef +1, adım −0.01, "
                "duvara çarpma −0.1 · ajan haritayı bilmiyor, deneyerek öğreniyor</div>",
                unsafe_allow_html=True)
    st.session_state.setdefault("maze_seed", 1)

    c1, c2, c3, c4 = st.columns([2, 3, 2, 2], vertical_alignment="bottom")
    size = c1.radio("Boyut", demo.SIZES, index=1, format_func=size_label, horizontal=True,
                    key="size")
    loop_name = c2.radio("Döngü", list(demo.LOOPS), index=1, horizontal=True, key="loop",
                         help="Tek yol: mükemmel labirent. Döngü arttıkça alternatif rotalar ve "
                              "kısa yollar açılır.")
    c3.button("🎲 Ortam oluştur", on_click=new_maze_seed, key="new_maze", width="stretch")
    go = c4.button("▶ En kısa rotayı bul", type="primary", key="train", width="stretch")
    with st.expander("Labirent no (prova edilen bir labirenti tekrar kurmak için)"):
        st.number_input("Labirent no", *demo.MAZE_SEED_RANGE, step=1, key="maze_seed")

    loop = demo.LOOPS[loop_name]
    seed = int(st.session_state.maze_seed)
    maze = demo.make_maze(size, loop, seed)
    key = (size, loop, seed)
    episodes = demo.DEMO_EPISODES[(size, loop)]

    st.markdown(f"**Labirent #{seed}** · {size_label(size)} · BFS en kısa yol "
                f"**{shortest_path_length(maze)} adım** · serbest hücre {demo.free_cells(maze)} · "
                f"eğitim {episodes:,} episode")

    slot = st.empty()  # progress bar while training; always created (see train())
    run = st.session_state.get("run")
    if go:
        train(maze, key, episodes, slot)
        run = st.session_state.run
    elif run is not None and st.session_state.get("run_key") != key:
        run = None  # the controls changed since that run: never show a stale result

    if run is None:
        st.html(demo.grid_html(maze, max_height=GRID_HEIGHT))
        st.caption("▶ En kısa rotayı bul: ajan bu labirentte sıfırdan eğitilir "
                   "(bellekte; hiçbir dosya yazılmaz).")
        return

    result_banner(run)
    if run.outcome == "loop" and st.button(f"Daha uzun eğit ({2 * run.episodes:,} episode)",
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
