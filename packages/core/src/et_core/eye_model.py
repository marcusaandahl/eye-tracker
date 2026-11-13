"""The geometric eye model: pupil ellipses -> eyeball centre + gaze direction.

A wrapper around pye3d (DECISIONS 6):
- refraction=False is the Świrski (2013) model, refraction=True is full pye3d.
- Ellipses must come from UNDISTORTED images (always done before detection):
  pye3d's camera has no distortion model.
- pye3d assumes the lens centre is the middle pixel. With
  lens_centre_correction (default on, DECISIONS 37) each ellipse is shifted
  so the real lens centre (cx, cy from K) lands on the middle pixel.
- pye3d only trusts its eyeball centre after ~5 s of varied gaze (warm-up).

Outputs are mm in eye-camera coordinates (ADR 0002).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from pye3d.camera import CameraModel
from pye3d.detector_3d import Detector3D

from et_core.ellipse import Ellipse
from et_core.lens import LensCalibration

WARM_UP_S = 5.0
ALIGNED_NUDGE_DEG = 1e-6


@dataclass(frozen=True)
class EyeEstimate:
    timestamp: float
    eyeball_centre_mm: np.ndarray
    gaze_direction: np.ndarray  # unit optical axis, pointing out of the eye
    confidence: float
    model_confidence: float
    warmed_up: bool


class EyeModel:
    def __init__(self, lens: LensCalibration, refraction: bool, lens_centre_correction: bool = True):
        self.refraction = refraction
        width, height = lens.resolution
        K = lens.K
        self._shift = (
            (width / 2 - K[0, 2], height / 2 - K[1, 2]) if lens_centre_correction else (0.0, 0.0)
        )
        focal = (K[0, 0] + K[1, 1]) / 2
        self._detector = Detector3D(camera=CameraModel(focal_length=focal, resolution=(width, height)))
        self._start: float | None = None

    def update(self, ellipse: Ellipse, timestamp: float, confidence: float = 1.0) -> EyeEstimate:
        if self._start is None:
            self._start = timestamp
        # pye3d cannot unproject an ellipse whose axes line up EXACTLY with the
        # image axes (it returns no result). Synthetic eyes produce these on
        # every straight-ahead target; a 1e-6° turn avoids it.
        angle = ellipse.angle + (ALIGNED_NUDGE_DEG if ellipse.angle % 90.0 == 0.0 else 0.0)
        shifted = Ellipse(
            (ellipse.center[0] + self._shift[0], ellipse.center[1] + self._shift[1]),
            ellipse.major,
            ellipse.minor,
            angle,
        )
        datum = {"timestamp": timestamp, "confidence": confidence, "ellipse": shifted.to_pye3d()}
        out = self._detector.update_and_detect(datum, frame=None, apply_refraction_correction=self.refraction)
        return EyeEstimate(
            timestamp=timestamp,
            eyeball_centre_mm=np.array(out["sphere"]["center"]),
            gaze_direction=np.array(out["circle_3d"]["normal"]),
            confidence=out["confidence"],
            model_confidence=out["model_confidence"],
            warmed_up=timestamp - self._start >= WARM_UP_S,
        )
