"""Where pye3d's model says the pupil should appear, against where the detector found it (issue #45, decisions 309,
311). pye3d's pupil sits on its eyeball's surface: the eyeball centre plus the sphere's radius along the gaze. On a
correct model that point, projected through the eye lens, lands on the pupil ellipse's centre; the distance in pixels
is the miss. Eye-camera frame, mm; undistorted image pixels.
"""

from __future__ import annotations

import numpy as np

from et_core.ellipse import Ellipse
from et_core.named_types import Direction, PointMM

PYE3D_SPHERE_MM = 10.392304845413264  # pye3d's _EYE_RADIUS_DEFAULT: the sphere the pupil moves on


def project(K: np.ndarray, p: PointMM) -> tuple[float, float]:
    q = np.asarray(K, float) @ np.asarray(p, float)
    return float(q[0] / q[2]), float(q[1] / q[2])


def miss_px(eyeball: PointMM, gaze: Direction, seen: Ellipse, K: np.ndarray) -> float:
    """Pixels between the pupil pye3d's model implies and the pupil ellipse seen."""
    g = np.asarray(gaze, float) / np.linalg.norm(gaze)
    u, v = project(K, np.asarray(eyeball, float) + PYE3D_SPHERE_MM * g)
    return float(np.hypot(u - seen.center[0], v - seen.center[1]))
