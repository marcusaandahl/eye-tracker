"""A camera's lens calibration: K and distortion, saved as JSON (DECISIONS 42).

K = [[fx, 0, cx], [0, fy, cy], [0, 0, 1]]: focal length in pixels (fx, fy)
and the pixel the lens centre hits (cx, cy). `distortion` is OpenCV's
(k1, k2, p1, p2, k3): how much the lens bows straight lines.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from et_core.named_types import CameraMatrix, Distortion


@dataclass(frozen=True)
class LensCalibration:
    resolution: tuple[int, int]  # (width, height) in pixels
    K: CameraMatrix
    distortion: Distortion
    reprojection_error_px: float

    def save(self, path: Path) -> None:
        Path(path).write_text(
            json.dumps(
                {
                    "resolution": list(self.resolution),
                    "K": np.asarray(self.K).tolist(),
                    "distortion": np.asarray(self.distortion).ravel().tolist(),
                    "reprojection_error_px": self.reprojection_error_px,
                },
                indent=2,
            )
        )

    def scaled_to(self, resolution: tuple[int, int]) -> LensCalibration:
        """The same lens for the camera's smaller (or larger) picture of the SAME view,
        e.g. the C525 recording at 1280×720 after calibrating at 1920×1080
        (DECISIONS 141). Only valid when the camera scales its whole picture rather
        than cropping it, so the shape must stay the same. Distortion works on
        normalised coordinates, so it does not change."""
        s = resolution[0] / self.resolution[0]
        if abs(resolution[1] / self.resolution[1] - s) > 1e-9:
            raise ValueError(f"{self.resolution} -> {resolution} changes the picture's shape: that is a crop, not a scale")
        to_new = np.array([[s, 0, (s - 1) / 2], [0, s, (s - 1) / 2], [0, 0, 1]])  # pixel centres are integers
        return LensCalibration((int(resolution[0]), int(resolution[1])), to_new @ np.asarray(self.K, float),
                               np.asarray(self.distortion, float).copy(), self.reprojection_error_px * s)

    @classmethod
    def load(cls, path: Path) -> LensCalibration:
        d = json.loads(Path(path).read_text())
        return cls(
            resolution=(int(d["resolution"][0]), int(d["resolution"][1])),
            K=np.array(d["K"], float),
            distortion=np.array(d["distortion"], float),
            reprojection_error_px=d["reprojection_error_px"],
        )
