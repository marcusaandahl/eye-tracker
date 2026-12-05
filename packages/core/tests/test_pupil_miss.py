"""Issue #45 (decisions 307, 309, 311): where pye3d's model says the pupil should appear, against where EllSeg found
it. Seams: the miss is 0 px for an exact model; pye3d's own pupil circle is carried to eyeball.csv."""

import numpy as np
import pytest

from et_core.ellipse import Ellipse
from et_core.gaze import GazeSettings, evaluate, track_eye
from et_core.pupil_miss import PYE3D_SPHERE_MM, miss_px
from et_sim.simulator import EYE_LENS, simulate_session


def test_an_exact_model_misses_by_nothing():
    K = EYE_LENS.K
    eye, gaze = np.array([3.0, 1.0, 40.0]), np.array([0.1, -0.2, -1.0])
    gaze = gaze / np.linalg.norm(gaze)
    p = K @ (eye + PYE3D_SPHERE_MM * gaze)
    seen = Ellipse((p[0] / p[2], p[1] / p[2]), 20.0, 15.0, 30.0)
    assert miss_px(eye, gaze, seen, K) == pytest.approx(0.0, abs=1e-9)
    shifted = Ellipse((seen.center[0] + 3.0, seen.center[1] - 4.0), 20.0, 15.0, 30.0)
    assert miss_px(eye, gaze, shifted, K) == pytest.approx(5.0)


@pytest.fixture(scope="module")
def tracked(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM_full", order="solo_full")
    return track_eye(folder, GazeSettings(refraction=False))


def test_pye3d_pupil_circle_is_kept(tracked):
    kept = [f for f in tracked.frames if f.eye is not None]
    assert all(np.isfinite(f.eye.pupil_centre_cam).all() and f.eye.pupil_radius_mm > 0 for f in kept)
    rows = evaluate(tracked).eyeball_rows
    assert {"pupil_x", "pupil_y", "pupil_z", "gaze_x", "gaze_y", "gaze_z", "pupil_radius_mm",
            "model_confidence"} <= set(rows[0])
