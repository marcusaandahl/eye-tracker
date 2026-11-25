"""Lens undistortion, the first processing stage for both cameras (DECISIONS 98, 105).

The undistorted image keeps the same size and the same K (focal length and lens
centre), so pixel coordinates mean the same thing before and after: only the
lens's bending of straight lines is removed. Computed on the fly, not saved.
"""

from __future__ import annotations

import cv2
import numpy as np

from et_core.lens import LensCalibration
from et_core.named_types import Image, PixelPoints


class Undistorter:
    def __init__(self, lens: LensCalibration) -> None:
        self.K, self.dist = lens.K, lens.distortion
        w, h = lens.resolution
        self._maps = cv2.initUndistortRectifyMap(self.K, self.dist, None, self.K, (w, h), cv2.CV_32FC1)

    def image(self, frame: Image) -> Image:
        return cv2.remap(frame, *self._maps, cv2.INTER_LINEAR)

    def points(self, px: PixelPoints) -> PixelPoints:
        """Pixels in the distorted image -> the same points in the undistorted image."""
        pts = np.asarray(px, np.float64).reshape(-1, 1, 2)
        return cv2.undistortPoints(pts, self.K, self.dist, P=self.K).reshape(-1, 2)
