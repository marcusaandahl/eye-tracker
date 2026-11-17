"""Issue #4 seam 6: undistortion with the real eye-lens calibration (DECISIONS 98, 104, 105)."""

from pathlib import Path

import cv2
import numpy as np

from et_core.lens import LensCalibration
from et_real.undistort import Undistorter

LENS = LensCalibration.load(Path(__file__).resolve().parents[3] / "calibration" / "eye_camera.json")


def distort_pixels(ideal_px: np.ndarray) -> np.ndarray:
    """Where ideal (undistorted) pixels land in the real, distorted image."""
    K, d = LENS.K, LENS.distortion
    rays = np.column_stack([(ideal_px[:, 0] - K[0, 2]) / K[0, 0], (ideal_px[:, 1] - K[1, 2]) / K[1, 1], np.ones(len(ideal_px))])
    out, _ = cv2.projectPoints(rays, np.zeros(3), np.zeros(3), K, d)
    return out.reshape(-1, 2)


def test_points_through_the_lens_come_back_where_they_were():
    ideal = np.array([[320.0, 240.0], [40.0, 30.0], [600.0, 450.0], [100.0, 400.0]])
    back = Undistorter(LENS).points(distort_pixels(ideal))
    np.testing.assert_allclose(back, ideal, atol=0.01)


def test_a_circle_near_the_corner_is_moved_back_to_its_true_place():
    w, h = LENS.resolution
    centre, radius = np.array([520.0, 400.0]), 40.0
    ideal = np.zeros((h, w), np.uint8)
    cv2.circle(ideal, tuple(np.round(centre * 16).astype(int)), int(radius * 16), 255, -1, cv2.LINE_AA, 4)
    # the image the real lens makes: for each pixel, look up where it came from in the ideal image
    u, v = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    src = cv2.undistortPoints(np.stack([u.ravel(), v.ravel()], 1)[:, None], LENS.K, LENS.distortion, P=LENS.K)
    src = src.reshape(h, w, 2)
    distorted = cv2.remap(ideal, src[..., 0], src[..., 1], cv2.INTER_LINEAR)

    def circle_centre(img):
        cnt = max(cv2.findContours((img > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                  key=cv2.contourArea)
        return np.array(cv2.fitEllipse(cnt)[0])

    assert np.linalg.norm(circle_centre(distorted) - centre) > 5, "the lens should move this circle noticeably"
    assert np.linalg.norm(circle_centre(Undistorter(LENS).image(distorted)) - centre) < 0.3
