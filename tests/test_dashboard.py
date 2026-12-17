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
