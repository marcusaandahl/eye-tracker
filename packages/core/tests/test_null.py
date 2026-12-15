"""Seam 4: the pye3d wrapper, through the null test (PRD 01, DECISIONS 65-66).

A perfect synthetic eye (no noise, no refraction) is drawn as exact pupil
ellipses and given to the wrapper. The gaze and eyeball centre it recovers
must match the truth (refraction off). Any remaining bias is printed: it is the floor of the
error budget (DECISIONS 38). Run with `-s` to see it. Explained in docs/components.md §7.
"""

import numpy as np
import pytest

from et_core.error import angle_between
from et_core.eye_model import EyeModel
from et_core.lens import LensCalibration
from et_core.synthetic import SyntheticEye, gaze_direction

FPS = 30
GAZE_LIMIT_DEG = 0.1
CENTRE_LIMIT_MM = 0.5
GRID = [(yaw, pitch) for pitch in (-15, 0, 15) for yaw in (-15, 0, 15)]


def lens(cx=320.0, cy=240.0) -> LensCalibration:
    K = np.array([[600.0, 0, cx], [0, 600.0, cy], [0, 0, 1]])
    return LensCalibration((640, 480), K, np.zeros(5), 0.0)


def run_null_test(lens: LensCalibration, **model_options):
    """Warm-up over ±20°, then the 3×3 grid. Returns the worst gaze error (°)
    over the grid and the worst eyeball-centre error (mm)."""
    eye = SyntheticEye(centre_mm=(0.0, 0.0, 50.0))
    model = EyeModel(lens, **model_options)
    rng = np.random.default_rng(0)
    t = 0.0
    for yaw, pitch in rng.uniform(-20, 20, size=(5 * FPS, 2)):
        model.update(eye.ellipse(gaze_direction(yaw, pitch), lens), t)
        t += 1 / FPS

    gaze_errors, centre_errors = [], []
    for yaw, pitch in GRID:
        truth = gaze_direction(yaw, pitch)
        for _ in range(FPS // 2):
            est = model.update(eye.ellipse(truth, lens), t)
            t += 1 / FPS
        assert est.warmed_up
        gaze_errors.append(angle_between(est.gaze_direction, truth))
        centre_errors.append(np.linalg.norm(np.subtract(est.eyeball_centre_mm, eye.centre_mm)))
    return max(gaze_errors), max(centre_errors)


def test_null_test_recovers_the_perfect_eye_with_refraction_off():
    gaze, centre = run_null_test(lens(), refraction=False)
    print(f"\nnull test, refraction off: worst gaze {gaze:.5f}°, eyeball centre {centre:.5f} mm")
    assert gaze < GAZE_LIMIT_DEG
    assert centre < CENTRE_LIMIT_MM


def test_refraction_on_keeps_its_measured_bias_on_a_cornea_free_eye():
    """Not a null test (DECISIONS 69): pye3d corrects for a cornea this eye
    doesn't have. Measured 2026-11-13 (research/findings.md); this pins it so
    any change shows up. The true refraction-on null test needs simulator v2."""
    gaze, centre = run_null_test(lens(), refraction=True)
    print(f"\nrefraction on, cornea-free eye: worst gaze {gaze:.4f}°, eyeball centre {centre:.4f} mm")
    assert gaze == pytest.approx(11.58, abs=0.1)
    assert centre == pytest.approx(9.27, abs=0.1)


def test_lens_centre_correction_handles_an_off_centre_lens():
    off_centre = lens(cx=335.0)  # lens centre 15 px right of the middle pixel
    gaze, centre = run_null_test(off_centre, refraction=False, lens_centre_correction=True)
    assert gaze < GAZE_LIMIT_DEG
    assert centre < CENTRE_LIMIT_MM

    gaze_off, centre_off = run_null_test(off_centre, refraction=False, lens_centre_correction=False)
    print(f"\nlens centre 15 px off, correction off: worst gaze {gaze_off:.3f}°, eyeball centre {centre_off:.3f} mm")
    assert gaze_off > 10 * GAZE_LIMIT_DEG or centre_off > 10 * CENTRE_LIMIT_MM


def test_square_pixel_correction_handles_unequal_focal_lengths():
    """pye3d has one focal length; the eye lens has fx 773.8, fy 775.8 px (findings F7, F10)."""
    lens_ = LensCalibration((640, 480), np.array([[773.8, 0, 320.0], [0, 775.8, 240.0], [0, 0, 1]]), np.zeros(5), 0.0)
    gaze, centre = run_null_test(lens_, refraction=False)
    assert gaze < 0.01 and centre < 0.01

    gaze_off, centre_off = run_null_test(lens_, refraction=False, square_pixel_correction=False)
    print(f"\\nfx/fy 773.8/775.8, square-pixel correction off: worst gaze {gaze_off:.3f}°, eyeball centre {centre_off:.3f} mm")
    assert centre_off > 0.1
