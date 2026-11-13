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


@dataclass(frozen=True)
class LensCalibration:
    resolution: tuple[int, int]  # (width, height) in pixels
    K: np.ndarray
    distortion: np.ndarray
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

    @classmethod
    def load(cls, path: Path) -> LensCalibration:
        d = json.loads(Path(path).read_text())
        return cls(
            resolution=tuple(d["resolution"]),
            K=np.array(d["K"], float),
            distortion=np.array(d["distortion"], float),
            reprojection_error_px=d["reprojection_error_px"],
        )
