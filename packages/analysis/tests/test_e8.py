"""Issue #24 (E8, DECISIONS 203-205): parallax. Seams: the least-squares fit on known
numbers, and on perfect simulated people (shift = prediction, known depth ≈ 0°, the fit
gives back the rig's b with no offset); the figure's three panels."""

import numpy as np
import pytest

from et_analysis import e8
from et_analysis import experiments as ex
from et_sim.people import simulate_people


def test_fit_recovers_offset_and_b_from_exact_numbers():
    b_mm, c_deg = 150.0, -2.0
    depths = np.array([1000.0, 2000.0, 3000.0])
    errors = c_deg + np.degrees(b_mm * (1 / 1000.0 - 1 / depths))
    fit = e8.fit_parallax(depths, errors)
    assert fit.b_mm == pytest.approx(b_mm, rel=1e-6)
    assert fit.c_deg == pytest.approx(c_deg, abs=1e-9)
    assert fit.rms_deg == pytest.approx(0, abs=1e-9)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    folders = simulate_people(root, n=2)
    parts = ex.load_participants(root / "participants.json")
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    return sessions, e8.run(sessions, parts)


def test_simulated_people_behave_as_the_geometry_says(run):
    _, result = run
    boards = [r for r in result.rows if r["level"] == "session"]
    assert {r["distance_m"] for r in boards} == {1.0, 2.0, 3.0}
    for r in boards:
        assert r["shift_deg"] == pytest.approx(r["predicted_deg"], abs=0.1)
        assert abs(r["known_down_deg"]) < 0.1


def test_the_fit_gives_back_the_rig_b_and_no_offset(run):
    _, result = run
    fits = [r for r in result.rows if r["level"] == "fit, session"]
    assert len(fits) == 2
    for r in fits:
        assert r["b_fit_mm"] == pytest.approx(r["b_measured_mm"], rel=0.15)
        assert abs(r["c_fit_deg"]) < 0.2
    assert [r for r in result.rows if r["level"] == "fit, pooled"]


def test_figure_has_three_labelled_panels(run):
    _, result = run
    titles = " ".join(a.text for a in result.figure.layout.annotations)
    assert "assuming 1 m" in titles and "above" in titles and "explain" in titles  # each panel asks its question
    captions = " ".join(a.text for a in result.figure.layout.annotations)
    assert "1/(1 m) − 1/d" in captions and "b ≈ 16 cm" in captions  # where the formula comes from


def test_horizontal_is_reported_and_fitted_beside_vertical(run):
    _, result = run
    for r in result.rows:
        if r["level"] == "session":
            assert abs(r["known_right_deg"]) < 0.1  # no horizontal error at known depth for a perfect eye
        if r["level"].startswith("fit"):  # rig v1's camera sits 29.5 mm to the side: the fit explains it, no offset
            assert "b_fit_h_mm" in r and abs(r["c_fit_h_deg"]) < 0.3 and r["rms_h_deg"] < 0.2
