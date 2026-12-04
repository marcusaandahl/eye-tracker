"""Issue #32 (E7 d; PRD 08, DECISIONS 267-273): Mardanbegi & Hansen 2012's parallax predictions. Seams: the rig
helper puts the scene camera where asked relative to the eyeball; the epipolar components on known vectors; on
perfect simulated sessions the epipole sits on the true eyeball's projection, a camera offset only up gives the
same vector on every target, a forward offset makes it vary, and the error is ≈ the own error at the fitting
distance and grows faster for closer targets."""

import numpy as np
import pytest

from et_analysis import e7d
from et_core.rig_geometry import RigGeometry
from et_sim.simulator import EYE_IN_EYE_CAMERA_MM, RIG_V1, rig_with_scene_offset, simulate_session

UP_MM = 195.0


def test_rig_helper_puts_the_scene_camera_where_asked():
    for offset in [(0.0, -UP_MM, 0.0), (0.0, -UP_MM, 50.0), (10.0, -150.0, -20.0)]:
        rig = rig_with_scene_offset(RIG_V1, EYE_IN_EYE_CAMERA_MM, offset)
        eye_s = RigGeometry.from_rig(rig).eye_to_scene(EYE_IN_EYE_CAMERA_MM)
        np.testing.assert_allclose(-eye_s, offset, atol=1e-9)  # camera − eye, scene frame


def test_epipolar_components():
    e, t = np.array([100.0, 100.0]), np.array([200.0, 100.0])  # the line runs along +x through t
    ang, along, across = e7d.epipolar(e, t, np.array([2.0, 0.0]))
    assert ang == pytest.approx(0.0) and along == pytest.approx(2.0) and across == pytest.approx(0.0)
    ang, along, across = e7d.epipolar(e, t, np.array([-1.0, 0.0]))  # pointing back to the epipole: still on the line
    assert ang == pytest.approx(0.0) and along == pytest.approx(-1.0)
    ang, along, across = e7d.epipolar(e, t, np.array([0.0, 3.0]))
    assert ang == pytest.approx(90.0) and across == pytest.approx(3.0) and along == pytest.approx(0.0)


def test_projection():
    K = np.array([[600.0, 0, 320], [0, 600.0, 240], [0, 0, 1]])
    assert e7d.project(K, np.array([0.0, 0.0, 1000.0])) == pytest.approx((320.0, 240.0))
    assert e7d.project(K, np.array([100.0, -50.0, 1000.0])) == pytest.approx((380.0, 210.0))


@pytest.fixture(scope="module")
def sims(tmp_path_factory):
    out = {}
    for name, fwd in (("up", 0.0), ("fwd50", 50.0)):
        rig = rig_with_scene_offset(RIG_V1, EYE_IN_EYE_CAMERA_MM, (0.0, -UP_MM, fwd))
        folder = simulate_session(tmp_path_factory.mktemp(name) / "2026-01-01_000001_SIM1_full", order="solo_full",
                                  rig=rig, kappa_deg=(3.0, -1.0), subject="SIM1")
        out[name] = (folder, e7d.true_epipole(rig, EYE_IN_EYE_CAMERA_MM))
    return out


def test_epipole_is_the_true_eyeball_projection(sims):
    folder, true_px = sims["fwd50"]
    v = e7d.vectors(folder, e7d.SIM_METHOD, 1.0)
    assert np.hypot(*(np.asarray(v[0]["epipole_px"]) - np.asarray(true_px))) < 1.0


def _boards(folder, fit_m=1.0):
    return {r["board_m"]: r for r in e7d.board_summary(e7d.vectors(folder, e7d.SIM_METHOD, fit_m))}


def test_geometry_only_up_gives_the_same_pixel_vector_everywhere_and_forward_does_not(sims):
    """Decision 274, the exact geometry: camera only above the eye -> the same parallax in pixels on every target."""
    up, fwd = _boards(sims["up"][0]), _boards(sims["fwd50"][0])
    for board in (1.0, 2.0, 3.0):
        assert up[board]["predicted_spread_px_h"] < 0.1 and up[board]["predicted_spread_px_v"] < 0.1, up[board]
    assert max(fwd[b][f"predicted_spread_px_{a}"] for b in (2.0, 3.0) for a in "hv") >= 1.0


@pytest.mark.parametrize("case", ["up", "fwd50"])
def test_polynomial_errors_run_along_the_epipolar_lines(sims, case):
    """Decisions 274-275, the polynomial: along the lines, and what varies over a board is no more than its own error."""
    b = _boards(sims[case][0])
    own = b[1.0]  # the fitting board: no parallax, only the polynomial's own error
    for board in (2.0, 3.0):
        assert b[board]["epipolar_angle"] < 5.0, b[board]
        assert abs(b[board]["signed_v"]) > 1.0  # the parallax itself is there
        assert b[board]["variation_rms_h"] <= own["spread_h"] + 0.15, (board, "h", b[board]["variation_rms_h"], own["spread_h"])
        assert b[board]["variation_rms_v"] <= own["spread_v"] + 0.15, (board, "v", b[board]["variation_rms_v"], own["spread_v"])


def test_zero_at_the_fitting_distance_and_faster_for_closer_targets(sims):
    for fit_m, own in ((1.0, 1.15), (2.0, 1.18)):  # F29: ellipse + size, leave one out
        b = _boards(sims["up"][0], fit_m)
        assert b[fit_m]["combined"] < own
    b = _boards(sims["up"][0], 2.0)
    assert b[1.0]["combined"] > b[3.0]["combined"]
