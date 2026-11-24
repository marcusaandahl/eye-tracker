"""Issue #7 (DECISIONS 126, 151): the report figures for one session, saved under its name:
error vs distance with each pipeline switch flipped, error by grid position, and the
parallax check. Checked on a simulated session, where the right answers are known."""

import csv

import numpy as np
import pytest
from et_analysis.report_figures import grid_groups, parallax_table, save_report, variant_evaluations
from et_core.gaze import GazeSettings, evaluate, track_eye
from et_sim.simulator import simulate_session

PERFECT = GazeSettings(refraction=False)  # the simulated eye has no cornea (DECISIONS 69)


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-11-18_120000_SIM_full")
    return folder, evaluate(track_eye(folder, PERFECT))


def test_grid_groups_are_the_median_of_the_centre_the_edges_and_the_corners(sim):
    _, ev = sim
    groups = grid_groups(ev)
    assert sorted(groups) == [0.5, 1.0, 2.0, 3.0]
    rows = [r for r in ev.results if r["distance_m"] == 2.0 and not r["is_calibration"]]
    err = {r["grid_pos"]: r["error_assume_1m_deg"] for r in rows}
    g = grid_groups(ev, "error_assume_1m_deg")[2.0]
    assert g["centre"] == pytest.approx(err[4])
    assert g["edges"] == pytest.approx(np.median([err[p] for p in (1, 3, 5, 7)]))
    assert g["corners"] == pytest.approx(np.median([err[p] for p in (0, 2, 6, 8)]))


def test_on_a_perfect_eye_the_assume_1m_error_is_the_parallax_b_times_1_over_d_minus_1(sim):
    """No error but parallax: the known-depth error is ~0, so the 'assume 1 m' error is
    all parallax, and must follow b × |1/d − 1/1 m| (b: eye to scene camera, across the
    line of sight)."""
    _, ev = sim
    table = {r["distance_m"]: r for r in parallax_table(ev)}
    assert table[1.0]["measured_deg"] < 0.05 and table[1.0]["predicted_deg"] == 0.0
    for d in (0.5, 2.0, 3.0):
        assert table[d]["measured_deg"] == pytest.approx(table[d]["predicted_deg"], rel=0.05), d
    for d in (2.0, 3.0):  # the small-angle formula holds beyond 1 m, not at 0.5 m
        assert table[d]["approx_deg"] == pytest.approx(table[d]["predicted_deg"], rel=0.15), d
    assert table[3.0]["measured_deg"] > table[2.0]["measured_deg"] > 0  # grows beyond 1 m, levels off
    for d in (0.5, 2.0, 3.0):  # the gaze point moves by the parallax, whatever error is already there
        assert table[d]["shift_deg"] == pytest.approx(table[d]["predicted_deg"], rel=0.05), d
    assert abs(table[3.0]["known_down_deg"]) < 0.05 and table[3.0]["assume_1m_down_deg"] != 0
    assert 150 < table[2.0]["b_mm"] < 300


def test_each_switch_is_flipped_once_against_the_default(sim):
    folder, _ = sim
    evs = variant_evaluations(folder, base=PERFECT)
    assert list(evs) == ["default", "refraction on", "lens centre off", "fixed eyeball off"]


def test_the_report_is_saved_under_the_session_name(sim, tmp_path):
    folder, _ = sim
    out = save_report(folder, tmp_path / "figures", base=PERFECT)
    assert out == tmp_path / "figures" / folder.name / "report"
    for name in ("error_vs_distance", "grid_position", "parallax", "per_target"):
        assert (out / f"{name}.png").stat().st_size > 10_000, name
    with open(out / "summary.csv") as f:
        rows = list(csv.DictReader(f))
    assert {r["variant"] for r in rows} == {"default", "refraction on", "lens centre off", "fixed eyeball off"}
    assert {float(r["distance_m"]) for r in rows} == {0.5, 1.0, 2.0, 3.0}
    assert (out / "parallax.csv").exists() and (out / "grid_position.csv").exists()
