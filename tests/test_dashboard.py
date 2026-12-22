"""Dashboard smoke tests with Streamlit's headless AppTest runner."""

import json
import shutil

import pytest
from streamlit.testing.v1 import AppTest

from routeplan.train import run_training

TIMEOUT = 60


@pytest.fixture
def app_path(project_root):
    return str(project_root / "dashboard" / "app.py")


@pytest.fixture(scope="module")
def trained_runs(tmp_path_factory):
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    runs = tmp_path_factory.mktemp("runs")
    run_training(root / "configs" / "2x2.yaml", runs / "20261217-100000_2x2")
    run_training(root / "configs" / "4x4.yaml", runs / "20261217-100001_4x4")
    return runs


def start_app(app_path, runs_dir, monkeypatch):
    monkeypatch.setenv("ROUTEPLAN_RUNS_DIR", str(runs_dir))
    at = AppTest.from_file(app_path, default_timeout=TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_empty_state(app_path, tmp_path, monkeypatch):
    at = start_app(app_path, tmp_path, monkeypatch)
    assert "Henüz run yok" in at.info[0].value
    assert len(at.tabs) == 0


def test_finished_run_renders_every_tab(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    assert [t.label for t in at.tabs] == ["📈 Metrikler", "▶️ Yol oynatma", "🔢 Q", "⚖️ Karşılaştır"]
    assert at.selectbox(key="primary").value == "20261217-100001_4x4"  # newest first
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Durum"] == "✅ Bitti"
    assert metrics["Episode"] == "250 / 250"
    assert metrics["BFS en kısa yol"] == "4"
    assert metrics["Optimal mi?"] == "✅ Evet"
    assert any("greedy (ε=0) yol" in m.value and "✅ optimal" in m.value for m in at.markdown)
    assert len(at.dataframe) >= 1  # Q-table (and the compare summary)


def test_snapshot_slider_and_other_run(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    at.select_slider(key="q_20261217-100001_4x4").set_value(0).run()
    assert not at.exception
    assert any("Episode 0 sonundaki Q" in m.value for m in at.markdown)

    at.selectbox(key="primary").set_value("20261217-100000_2x2").run()
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Episode"] == "50 / 50"


def test_compare_two_runs_normalized(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    at.multiselect(key="compare").set_value(["20261217-100001_4x4", "20261217-100000_2x2"]).run()
    at.checkbox(key="cmp_norm").check().run()
    at.selectbox(key="cmp_metric").set_value("Adım (ortalama)").run()
    assert not at.exception


def test_invalid_and_running_runs(app_path, trained_runs, tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "20261217-090000_broken").mkdir()  # no events.jsonl
    # A run still in progress: copy the first lines of a finished run, no run_end.
    src = trained_runs / "20261217-100000_2x2" / "events.jsonl"
    live = runs / "20261217-110000_live"
    live.mkdir()
    lines = src.read_text(encoding="utf-8").splitlines(keepends=True)
    (live / "events.jsonl").write_text("".join(lines[:8]), encoding="utf-8")

    at = start_app(app_path, runs, monkeypatch)
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Durum"] == "🔄 Çalışıyor" and metrics["Greedy yol"] == "—"

    at.selectbox(key="primary").set_value("20261217-090000_broken").run()
    assert not at.exception
    assert "geçersiz" in at.warning[0].value


# --- Phase 2: live follow, density view, big maps, greedy chart -----------------------------------


def make_live_run(src_events, runs, name="20261217-120000_live", n_lines=None):
    """Copy the first lines of a finished run's log: a run that is still 'running'."""
    live = runs / name
    live.mkdir(parents=True)
    lines = src_events.read_text(encoding="utf-8").splitlines(keepends=True)
    keep = [ln for ln in lines if '"type": "run_end"' not in ln]
    (live / "events.jsonl").write_text("".join(keep[: n_lines or len(keep)]), encoding="utf-8")
    return live


@pytest.fixture(scope="module")
def big_run(tmp_path_factory):
    """A short 31x31 run: enough to exercise the big-map code paths quickly."""
    from pathlib import Path

    import yaml

    root = Path(__file__).resolve().parent.parent
    tmp = tmp_path_factory.mktemp("big")
    cfg = tmp / "big.yaml"
    cfg.write_text(yaml.safe_dump({"map": str(root / "maps" / "maze-31x31-s1-l05.txt"),
                                   "episodes": 20, "snapshot_every": 10}), encoding="utf-8")
    runs = tmp / "runs"
    run_training(cfg, runs / "20261217-130000_big")
    return runs


def captions(at):
    return " ".join(c.value for c in at.caption)


def test_live_follow_shows_latest_snapshot_density(app_path, trained_runs, tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    make_live_run(trained_runs / "20261217-100001_4x4" / "events.jsonl", runs)
    at = start_app(app_path, runs, monkeypatch)
    assert {m.label: m.value for m in at.metric}["Durum"] == "🔄 Çalışıyor"
    assert "Canlı takip: en son snapshot" in captions(at)
    assert "Ziyaret edilen hücre" in captions(at)  # density view, no animation
    assert not [s for s in at.select_slider if s.key.startswith(("replay_", "q_"))]
    assert not at.radio  # view choice is hidden while following

    at.toggle(key="follow").set_value(False).run()
    assert not at.exception
    assert at.select_slider(key="replay_20261217-120000_live")
    assert at.radio(key="view_20261217-120000_live").value == "Adım adım"  # small map default


def test_greedy_chart_on_phase2_run(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    text = " ".join(m.value for m in at.markdown)
    assert "Greedy politika (ε=0) her snapshot'ta" in text and "ilk kez" in text


def test_density_view_on_finished_run(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    at.radio(key="view_20261217-100001_4x4").set_value("Ziyaret yoğunluğu").run()
    assert not at.exception
    assert "Turuncu çerçeve" in captions(at)


def test_big_map_defaults(app_path, big_run, monkeypatch):
    at = start_app(app_path, big_run, monkeypatch)
    assert at.radio(key="view_20261217-130000_big").value == "Ziyaret yoğunluğu"
    assert "haritada ısı haritasına sayı yazılmaz" in captions(at)


def test_old_run_without_greedy_fields(app_path, trained_runs, tmp_path, monkeypatch):
    import json

    runs = tmp_path / "runs"
    old = runs / "20261201-000000_old"
    old.mkdir(parents=True)
    src = trained_runs / "20261217-100000_2x2" / "events.jsonl"
    out = []
    for line in src.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event["type"] == "snapshot":  # v1 snapshots had no greedy fields (run_end always did)
            event.pop("greedy_length")
            event.pop("greedy_reached_goal")
        if event["type"] == "episode":
            event.pop("falls")  # added in Phase 2 step 6
        config = event.get("config", {})
        config.pop("q_init", None)
        config.pop("algorithm", None)
        config.get("rewards", {}).pop("cliff", None)
        out.append(json.dumps(event))
    (old / "events.jsonl").write_text("\n".join(out) + "\n", encoding="utf-8")

    at = start_app(app_path, runs, monkeypatch)
    assert "Faz 2'den önceki bir run" in captions(at)
    at.selectbox(key="cmp_metric").set_value("Greedy yol uzunluğu (snapshot'larda)").run()
    assert not at.exception
    assert any("greedy ölçümü Faz 2 run'larında var" in i.value for i in at.info)
    at.selectbox(key="cmp_metric").set_value("Düşme sayısı (ortalama)").run()
    assert not at.exception  # missing falls read as 0


def test_compare_greedy_metric(app_path, trained_runs, monkeypatch):
    at = start_app(app_path, trained_runs, monkeypatch)
    at.multiselect(key="compare").set_value(["20261217-100001_4x4", "20261217-100000_2x2"]).run()
    at.selectbox(key="cmp_metric").set_value("Greedy yol uzunluğu (snapshot'larda)").run()
    at.checkbox(key="cmp_norm").check().run()
    assert not at.exception


@pytest.fixture(scope="module")
def cliff_runs(tmp_path_factory):
    """Short Q-learning and SARSA runs on the cliff map."""
    from pathlib import Path

    import yaml

    root = Path(__file__).resolve().parent.parent
    tmp = tmp_path_factory.mktemp("cliff")
    runs = tmp / "runs"
    for i, algorithm in enumerate(("q_learning", "sarsa")):
        cfg = tmp / f"{algorithm}.yaml"
        cfg.write_text(yaml.safe_dump({
            "map": str(root / "maps" / "cliff-4x12.txt"), "algorithm": algorithm,
            "episodes": 300, "snapshot_every": 50,
            "epsilon": {"start": 0.1, "end": 0.1, "decay_fraction": 1.0},
        }), encoding="utf-8")
        run_training(cfg, runs / f"20261222-10000{i}_{algorithm}")
    return runs


def test_cliff_run_shows_cliffs_and_falls(app_path, cliff_runs, monkeypatch):
    at = start_app(app_path, cliff_runs, monkeypatch)
    assert at.selectbox(key="primary").value == "20261222-100001_sarsa"
    assert any("Uçuruma düşme" in m.value and "sarsa" in m.value for m in at.markdown)
    assert "~" in "".join(h.proto.body for h in at.get("html"))  # cliff cells in the grid view

    at.radio(key="view_20261222-100001_sarsa").set_value("Adım adım").run()
    assert not at.exception
    assert "uçuruma düşüş" in captions(at)

    at.multiselect(key="compare").set_value(
        ["20261222-100000_q_learning", "20261222-100001_sarsa"]).run()
    at.selectbox(key="cmp_metric").set_value("Düşme sayısı (ortalama)").run()
    assert not at.exception
    algorithms = set(at.dataframe[-1].value["algoritma"])
    assert algorithms == {"q_learning", "sarsa"}
