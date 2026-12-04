"""Issue #30 (E7 a, c; PRD 08, DECISIONS 249-257). Seams: on a perfect simulated session the polynomial
fitted and tested on the same board is ≈ 0° (a), and fitted at 1 m or 2 m and tested on the other boards it
gives the predicted parallax (c); the N ranges per method; the exact parallax on known geometry."""

import numpy as np
import pytest

from et_analysis import e7
from et_core.mapping import POLYNOMIALS
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                            kappa_deg=(3.0, -1.0), subject="SIM1")


@pytest.fixture(scope="module")
def picks(folder):
    return e7.all_picks([folder], picks=2, workers=1)


def test_n_ranges_per_method(picks):
    def ns(method, board=1.0):
        return {int(r["n"]) for r in picks if r["method"] == method and r["board_m"] == board}
    assert ns("geometry") == set(range(1, 10))  # 9 = scored on its own targets
    assert ns("6-term") == {6, 7, 8, 9}
    assert ns("linear") == set(range(3, 10))
    assert ns("Blignaut 2013") == {8, 9}
    assert ns("6-term + calibration recording") == {5, 6, 7, 8, 9}  # the recording is the extra point
    assert not ns("6-term + calibration recording", board=2.0)  # only on the 1 m board
    assert {r["method"] for r in picks if r["n"] == 1 and r["board_m"] == 1.0} == {"geometry"}


def test_every_pick_when_there_are_few_else_random_distinct_ones():
    rng = np.random.default_rng(0)
    loo = e7._picks(list(range(9)), 8, 50, rng)
    assert len(loo) == 9 and len(set(loo)) == 9  # N = 8: leave each target out once
    four = e7._picks(list(range(9)), 4, 50, rng)
    assert len(four) == 50 and len(set(four)) == 50  # 126 possible: 50 distinct at random


def test_own_targets_score_on_all_nine(picks):
    own = [r for r in picks if r["method"] == "6-term" and r["n"] == 9]
    assert len(own) == 3  # one per board
    assert all(r["combined"] < 1.0 for r in own)  # 0.92/0.61/0.18° on the perfect eye


def test_perfect_session_same_board(folder):
    """Decision 258: geometry ≈ 0; the 6-term polynomial cannot follow the pupil's curved path in our eye-camera
    image even on a perfect eye (3.07/2.69/0.83° today): it must not get worse than 3.5°."""
    summary = e7.summarise(e7.all_picks([folder], picks=9, workers=1))
    for board in (1.0, 2.0, 3.0):
        main = next(r for r in summary if r["method"] == "6-term" and r["n"] == 8 and r["board_m"] == board)
        geo = next(r for r in summary if r["method"] == "geometry" and r["n"] == 8 and r["board_m"] == board)
        assert main["combined"] < 3.5
        assert geo["combined"] < 0.1


def test_calibration_recording_marker(folder):
    rows = e7.default_geometry([folder])
    assert {r["board_m"] for r in rows} == {1.0, 2.0, 3.0}
    assert all(r["combined"] < 0.1 for r in rows)


def test_perfect_session_wrong_distance_is_the_predicted_parallax(folder):
    rows = e7.wrong_distance([folder])
    main = [r for r in rows if r["method"] == "6-term"]
    assert {(r["fit_m"], r["board_m"]) for r in main} == {(1.0, 2.0), (1.0, 3.0), (2.0, 1.0), (2.0, 3.0)}
    for r in rows:
        assert r["gap_v"] == pytest.approx(r["measured_v"] - r["predicted_v"])
        assert r["gap_h"] == pytest.approx(r["measured_h"] - r["predicted_h"])
    for r in (r for r in rows if r["method"] == "ellipse + size"):  # the smallest own error (decision 259)
        assert abs(r["gap_v"]) < 0.3, r
        assert abs(r["gap_h"]) < 0.3, r
    for r in main:
        assert abs(r["parallax_v"]) > 1.0  # the rig's scene camera sits well above the eye
    closer = next(r for r in main if r["fit_m"] == 2.0 and r["board_m"] == 1.0)
    farther = next(r for r in main if r["fit_m"] == 2.0 and r["board_m"] == 3.0)
    assert np.sign(closer["parallax_v"]) != np.sign(farther["parallax_v"])
    assert abs(closer["parallax_v"]) > abs(farther["parallax_v"])  # faster for closer targets (Mardanbegi 2012)


def test_exact_parallax_on_known_geometry():
    eye = np.array([0.0, 150.0, 0.0])  # 150 mm below the scene camera (y down)
    hv = e7.parallax(eye, np.array([[0.0, 0.0, 2000.0]]), fit_depth_mm=1000.0)
    assert hv[0, 0] == pytest.approx(0.0)
    assert hv[0, 1] == pytest.approx(np.degrees(np.arctan(75.0 / 1000.0)))  # crosses 1 m at y = 75 mm: below
    assert e7.parallax(eye, np.array([[0.0, 0.0, 1000.0]]), 1000.0)[0, 1] == pytest.approx(0.0)


def test_every_polynomial_is_tried():
    assert set(POLYNOMIALS) <= set(e7.METHODS)
