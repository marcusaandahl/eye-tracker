"""Issue #18, DECISIONS 150: on a chin rest the eyeball is fixed after the first warm-up
and each frame's gaze comes from the pupil ellipse's shape; the fixed eyeball only picks
which of the two possible directions is the right one (findings F17)."""

import numpy as np

from et_core.error import angle_between
from et_core.eye_model import EyeModel
from et_core.synthetic import SyntheticEye, gaze_direction
from test_null import FPS, GRID, lens


def warmed_up_model(eye, lens_):
    model = EyeModel(lens_, refraction=False)
    t = 0.0
    for yaw, pitch in np.random.default_rng(0).uniform(-20, 20, size=(5 * FPS, 2)):
        model.update(eye.ellipse(gaze_direction(yaw, pitch), lens_), t)
        t += 1 / FPS
    return model, t


def grid_errors(model, eye, lens_, t):
    gaze, centres = [], []
    for yaw, pitch in GRID:
        truth = gaze_direction(yaw, pitch)
        for _ in range(FPS // 2):
            est = model.update(eye.ellipse(truth, lens_), t)
            t += 1 / FPS
        gaze.append(angle_between(est.gaze_direction, truth))
        centres.append(est.eyeball_centre_mm)
    return max(gaze), np.array(centres)


def test_a_fixed_eyeball_still_recovers_the_perfect_eye():
    eye = SyntheticEye(centre_mm=(0.0, 0.0, 50.0))
    model, t = warmed_up_model(eye, lens())
    model.fix_eyeball()
    gaze, centres = grid_errors(model, eye, lens(), t)
    assert gaze < 0.1
    assert np.abs(centres - eye.centre_mm).max() < 0.5


def test_after_fixing_the_eyeball_stays_put_and_the_gaze_holds_when_the_eye_shifts():
    """Like sitting back in the chin rest a little off: the eye moves 3 mm down."""
    model, t = warmed_up_model(SyntheticEye(centre_mm=(0.0, 0.0, 50.0)), lens())
    model.fix_eyeball()
    fixed = model.update(SyntheticEye(centre_mm=(0.0, 0.0, 50.0)).ellipse(gaze_direction(0, 0), lens()), t).eyeball_centre_mm

    gaze, centres = grid_errors(model, SyntheticEye(centre_mm=(0.0, 3.0, 50.0)), lens(), t + 1)
    assert np.abs(centres - fixed).max() < 1e-9
    assert gaze < 1.0
