"""Issue #4 seam 3: kappa, the visual-axis null test (DECISIONS 100, 104).

A synthetic eye has a known kappa: its optical axis (what pye3d sees) is its line
of sight minus kappa. Fitting kappa on the calibration target must give it back,
and applying it to the other targets must give their true lines of sight.
"""

import numpy as np
import pytest

from et_core.error import angle_between
from et_core.kappa import Kappa, direction, fick_angles

EYE = np.array([30.0, 0.0, -60.0])  # eyeball centre, rig frame (mm)
TARGETS = {pos: np.array([(pos % 3 - 1) * 230.0, (pos // 3 - 1) * 230.0, 1000.0]) for pos in range(9)}
TRUE = Kappa(horizontal_deg=5.0, vertical_deg=1.5)


def optical_axis_for(target):
    """What pye3d would see: the line of sight to the target, minus kappa (in the eye's Fick angles)."""
    yaw, pitch = fick_angles(target - EYE)
    return direction(yaw - TRUE.horizontal_deg, pitch - TRUE.vertical_deg)


def test_fick_angles_and_direction_are_inverse_and_have_the_rig_signs():
    assert fick_angles((0, 0, 1)) == pytest.approx((0, 0))
    assert fick_angles((1, 0, 1)) == pytest.approx((45, 0))  # to the subject's right
    assert fick_angles((0, -1, 1)) == pytest.approx((0, 45))  # up (rig y points down)
    np.testing.assert_allclose(direction(*fick_angles((0.3, -0.2, 1.0))), np.array([0.3, -0.2, 1.0]) / np.linalg.norm([0.3, -0.2, 1.0]))


def test_kappa_fitted_on_the_calibration_target_comes_back():
    cal = TARGETS[4]
    fitted = Kappa.fit([optical_axis_for(cal)] * 5, [cal - EYE] * 5)
    assert fitted.horizontal_deg == pytest.approx(5.0, abs=1e-9)
    assert fitted.vertical_deg == pytest.approx(1.5, abs=1e-9)


def test_applied_kappa_gives_the_true_line_of_sight_at_every_target():
    fitted = Kappa.fit([optical_axis_for(TARGETS[4])], [TARGETS[4] - EYE])
    for pos, target in TARGETS.items():
        visual = fitted.apply(optical_axis_for(target))
        assert angle_between(visual, target - EYE) < 0.01, f"target {pos}"
        assert angle_between(optical_axis_for(target), target - EYE) > 4.0  # without kappa it's ~5° off
