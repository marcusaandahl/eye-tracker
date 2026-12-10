"""Issue #43 (decisions 247, 421, Q355): E1 with the original and the final pipeline side by side.
Seams: the rows per pipeline, each pipeline's own settings, the figure's panels, the runner."""

import pytest

from et_analysis import e1
from et_analysis import experiments as ex
from et_sim.people import simulate_people


@pytest.fixture(scope="module")
def people(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    folders = simulate_people(root, n=2)
    parts = ex.load_participants(root / "participants.json")
    return folders, parts


@pytest.fixture(scope="module")
def run(people):
    folders, parts = people
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    return sessions, e1.run_both(sessions, parts)


def test_every_row_says_its_pipeline_and_both_have_every_level(run):
    _, result = run
    assert {r["pipeline"] for r in result.rows} == {"original", "final"}
    for p in ("original", "final"):
        levels = {r["level"] for r in result.rows if r["pipeline"] == p}
        assert {"session", "person", "pooled"} <= levels


def test_each_pipeline_loads_the_sessions_with_its_own_settings(people, monkeypatch):
    folders, parts = people
    asked: list[str | None] = []
    real = ex.default_settings

    def spy(folder, pipeline=None):
        asked.append(pipeline)
        return real(folder, pipeline)

    monkeypatch.setattr(ex, "default_settings", spy)
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    asked.clear()
    e1.run_both(sessions, parts)
    assert asked.count("original") == len(folders) and asked.count("final") == len(folders)


def test_simulated_sessions_give_the_same_numbers_on_both(run):
    # simulated sessions keep their own settings on either pipeline (decision 417)
    _, result = run
    def key(r):
        return (r["level"], r["subject"], r["session"], r["distance_m"])
    orig = {key(r): r["median_deg"] for r in result.rows if r["pipeline"] == "original"}
    final = {key(r): r["median_deg"] for r in result.rows if r["pipeline"] == "final"}
    assert orig == pytest.approx(final)


def test_figure_has_original_final_both_and_failures_panels(run):
    sessions, result = run
    titles = [a.text for a in result.figure.layout.annotations]
    for t in ("Original pipeline", "Final pipeline", "Both pipelines, pooled", "Failures per person"):
        assert any(x.startswith(t) for x in titles), t
    bars = [t for t in result.figure.data if t.type == "bar"]
    assert {b.name for b in bars} == {"original", "final"}
    subjects = {s.subject for s in sessions}
    assert all(set(b.x) == subjects for b in bars)


def test_title_sits_above_the_legend(run):
    _, result = run
    lay = result.figure.layout
    assert lay.title.yref == "container" and lay.title.yanchor == "top"
    assert lay.margin.t >= 150


def test_runs_through_the_runner(people, tmp_path):
    folders, parts = people
    ex.load_experiments()
    out = ex.run_experiment("E1-both", folders, parts, figures_root=tmp_path)
    assert (out / "figure.png").exists() and (out / "results.csv").exists()
    assert "original" in (out / "results.csv").read_text()
