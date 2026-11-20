"""The C525 webcam's 1280×720 picture is its 1920×1080 picture shrunk by exactly 2/3
(measured 18 Nov: tag centres agree to 0.1 px), so the lens calibrated at 1080p is
scaled for recording at 720p (DECISIONS 141)."""

import cv2
import numpy as np
import pytest

from et_core.lens import LensCalibration

LENS_1080 = LensCalibration(
    (1920, 1080),
    np.array([[1632.4, 0, 976.7], [0, 1633.4, 522.2], [0, 0, 1]]),
    np.array([0.06, 0.12, 0.0015, 0.0086, -0.53]),
    0.353,
)
POINTS_MM = np.array([[0.0, 0, 1000], [450, -300, 2000], [-529, 529, 3000], [120, 80, 500]])


def project(lens, pts):
    return cv2.projectPoints(pts, np.zeros(3), np.zeros(3), lens.K, lens.distortion)[0].reshape(-1, 2)


def test_a_point_lands_on_the_same_spot_scaled_by_two_thirds():
    lens_720 = LENS_1080.scaled_to((1280, 720))

    at_1080 = project(LENS_1080, POINTS_MM)
    at_720 = project(lens_720, POINTS_MM)

    # pixel centres are integers: a 1080p pixel x is 720p pixel (x + 0.5) * 2/3 - 0.5
    np.testing.assert_allclose(at_720, (at_1080 + 0.5) * 2 / 3 - 0.5, atol=1e-9)
    assert lens_720.resolution == (1280, 720)
    np.testing.assert_array_equal(lens_720.distortion, LENS_1080.distortion)
    assert lens_720.reprojection_error_px == pytest.approx(0.353 * 2 / 3)


def test_scaling_to_another_shape_is_refused():
    with pytest.raises(ValueError, match="shape"):
        LENS_1080.scaled_to((640, 480))  # 4:3 would be a crop, not a scale
