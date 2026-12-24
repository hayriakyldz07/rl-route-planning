"""The live demo page (Phase 3, step 4) with Streamlit's headless AppTest runner."""

import pytest
from streamlit.testing.v1 import AppTest

from routeplan import demo

TIMEOUT = 60
BANNER = "class='demo-banner'"  # the result line (the CSS mentions the class name too)


@pytest.fixture
def page(project_root, tmp_path, monkeypatch):
    """The demo page, run from an empty working directory (it must write nothing)."""
    path = next((project_root / "dashboard" / "pages").glob("*Demo.py"))
    monkeypatch.chdir(tmp_path)
    at = AppTest.from_file(str(path), default_timeout=TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    yield at
    assert list(tmp_path.iterdir()) == []  # no runs/, no maps/, nothing


def markdown_text(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_first_render_shows_the_maze_and_no_result(page):
    text = markdown_text(page)
    assert "Labirent #1" in text and "15×15" in text and "BFS en kısa yol" in text
    assert "800 episode" in text
    assert BANNER not in text  # nothing trained yet


def test_new_maze_button_draws_another_maze(page):
    page.button(key="new_maze").click()
    ok(page.run())
    seed = page.session_state["maze_seed"]
    assert demo.MAZE_SEED_RANGE[0] <= seed <= demo.MAZE_SEED_RANGE[1]
    assert f"Labirent #{seed}" in markdown_text(page)


def test_training_a_small_maze_shows_the_story(page):
    page.radio(key="size").set_value(9)
    page.button(key="train").click()
    ok(page.run())
    text = markdown_text(page)
    assert "✅ Ajan" in text and "BFS" in text and "en kısa yol bulundu" in text
    assert "Film şeridi" in [s.value for s in page.subheader]
    assert "kayıp" in text and "son" in text
    assert any("ortam adımı" in c.value for c in page.caption)

    # scrub the animation to the first snapshot
    slider = page.select_slider(key=f"frame_{(9, 0.05, 1, 300)}")
    slider.set_value(0)
    ok(page.run())
    assert "Episode **1**" in markdown_text(page)


def test_changing_a_control_hides_the_old_result(page):
    page.radio(key="size").set_value(9)
    page.button(key="train").click()
    ok(page.run())
    page.radio(key="loop").set_value("Çok döngü")
    ok(page.run())
    text = markdown_text(page)
    assert BANNER not in text and "Çok döngü" not in text  # stale run hidden
    assert "Labirent #1" in text


def test_budget_failure_offers_longer_training(page, monkeypatch):
    monkeypatch.setitem(demo.DEMO_EPISODES, (9, 0.05), 3)  # far too few: greedy loops
    page.radio(key="size").set_value(9)
    page.button(key="train").click()
    ok(page.run())
    assert "❌ Ajan hedefe varamıyor" in markdown_text(page)
    assert any("döngüde" in w.value for w in page.warning)
    page.button(key="longer").click()  # 3 -> 6 episodes, still far too few
    ok(page.run())
    assert page.session_state["run"].episodes == 6


def test_play_runs_every_frame(page):
    page.radio(key="size").set_value(9)
    page.button(key="train").click()
    ok(page.run())
    page.selectbox(key="speed").set_value("Hızlı")
    page.button(key="play").click()
    ok(page.run(timeout=TIMEOUT))
    # after the animation the last frame stays on screen
    assert f"Episode **{page.session_state['run'].episodes:,}**" in markdown_text(page)


def test_outcome_tells_the_two_failures_apart():
    m = demo.make_maze(9, 0.05, 1)
    run = demo.train_in_memory(m, 300)
    assert run.outcome == "optimal"
    run.greedy = run.greedy[:1] * 5  # never reaches G
    assert run.outcome == "loop"
    run.greedy = [m.start] * (run.bfs_length + 4) + [m.goal]  # reaches G, 4 steps longer
    assert run.outcome == "longer"
