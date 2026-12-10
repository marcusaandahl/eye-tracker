"""Issue #21 (E1, DECISIONS 190-193): total error per person, distance and grid position.
Seams: the results table's levels, failures over the line, the figure's traces."""

import csv

import pytest

from et_analysis import e1
from et_analysis import experiments as ex
from et_sim.people import simulate_people


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    folders = simulate_people(root, n=3)
    again = simulate_people(root / "again", n=1, seed=5)[0]  # SIM1 again: a second session, as recorded later
    folders.append(again.rename(root / "2026-01-02_000001_SIM1_full"))
    parts = ex.load_participants(root / "participants.json")
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    return sessions, e1.run(sessions, parts)


def test_failures_are_targets_over_the_line():
    assert e1.failures([1.0, 9.9, 10.1, 84.0, float("nan")]) == 2


def test_results_have_session_person_and_pooled_rows(run):
    sessions, result = run
    levels = [r["level"] for r in result.rows]
    assert levels.count("session") == 4 * 3  # 4 sessions × 3 boards
    assert levels.count("person") == 3 * 3  # SIM1 (two sessions), SIM2, SIM3
    assert levels.count("pooled") == 3 and levels.count("pooled without dark iris") == 3
    for r in result.rows:
        assert r["median_deg"] < 0.1 and r["failures"] == 0


def test_person_rows_count_their_sessions(run):
    _, result = run
    sim1 = [r for r in result.rows if r["level"] == "person" and r["subject"] == "SIM1"]
    assert all(r["sessions"] == 2 for r in sim1)


def test_figure_labels_every_line(run):
    _, result = run
    names = {t.name for t in result.figure.data}
    assert {"SIM1", "SIM2", "SIM3 (dark iris)", "pooled (everyone)", "pooled without dark iris"} <= names
    assert {"centre", "edges", "corners"} <= names
    assert "10°" in result.about and "median" in result.about


def test_runs_through_the_runner(run, tmp_path):
    sessions, _ = run
    out = ex.run_experiment("E1", [s.folder for s in sessions], ex.Participants({"SIM3": {"dark_iris": True}}),
                            tmp_path / "figures")
    assert {r["level"] for r in csv.DictReader(open(out / "results.csv"))} >= {"session", "person", "pooled"}


def test_signed_errors_are_in_every_row_and_zero_for_perfect_eyes(run):
    _, result = run
    for r in result.rows:
        assert abs(r["signed_h_deg"]) < 0.1 and abs(r["signed_v_deg"]) < 0.1, r


def test_bias_map_has_every_target_and_a_panel_per_board(run):
    sessions, result = run
    bias = e1.grid_bias(sessions)
    assert len(bias) == 27  # 3 boards × 9 grid positions
    for right, up, gaze_right, gaze_up in bias.values():
        assert abs(gaze_right - right) < 0.1 and abs(gaze_up - up) < 0.1  # a perfect eye lands on the target
    titles = " ".join(a.text for a in result.figure.layout.annotations if a.text)
    assert all(f"Bias map, {d} m board" in titles for d in (1, 2, 3))


def test_the_title_sits_above_the_legend(run):
    lay = run[1].figure.layout
    assert lay.title.yref == "container" and lay.title.yanchor == "top"
