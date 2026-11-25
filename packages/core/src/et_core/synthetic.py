"""A perfect synthetic eye: exact pupil ellipses for known gaze directions.

Used by the null test, and later by the simulator (PRD 04). No noise and no
corneal refraction. Positions are in eye-camera mm (ADR 0002).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from pye3d.constants import _EYE_RADIUS_DEFAULT

from et_core.ellipse import Ellipse
from et_core.lens import LensCalibration
from et_core.named_types import Direction

# Rig v1: the eye camera looks ~40° up at the eye, so looking straight ahead
# is 40° away from looking into the camera (DECISIONS 56, 66).
STRAIGHT_AHEAD_PITCH_DEG = 40.0


def gaze_direction(yaw_deg: float, pitch_deg: float) -> Direction:
    """Unit optical-axis direction in eye-camera coordinates.

    (0, 0) is straight ahead. Positive pitch looks up, positive yaw looks
    towards the camera's +x (image right). Straight ahead points back at the
    camera (−z) and up (−y).
    """
    yaw = np.radians(yaw_deg)
    pitch = np.radians(STRAIGHT_AHEAD_PITCH_DEG + pitch_deg)
    return np.array([np.sin(yaw) * np.cos(pitch), -np.sin(pitch), -np.cos(yaw) * np.cos(pitch)])


@dataclass(frozen=True)
class SyntheticEye:
    centre_mm: tuple[float, float, float]  # eyeball centre, eye camera frame
    # pye3d's fixed eyeball-centre -> pupil-centre distance (10.39 mm)
    pupil_distance_mm: float = _EYE_RADIUS_DEFAULT
    pupil_radius_mm: float = 2.0

    def ellipse(self, gaze: Direction, lens: LensCalibration, n_points: int = 360) -> Ellipse:
        """The ellipse a perfect camera with `lens` sees for this gaze."""
        n = np.asarray(gaze, float) / np.linalg.norm(gaze)
        pupil = np.asarray(self.centre_mm) + self.pupil_distance_mm * n
        u = np.cross(n, [0.0, 1.0, 0.0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        t = np.linspace(0, 2 * np.pi, n_points, endpoint=False)
        rim = pupil + self.pupil_radius_mm * (np.outer(np.cos(t), u) + np.outer(np.sin(t), v))
        pixels = (lens.K @ (rim / rim[:, 2:]).T).T[:, :2]
        return Ellipse.from_opencv(cv2.fitEllipse(pixels.astype(np.float32)))
