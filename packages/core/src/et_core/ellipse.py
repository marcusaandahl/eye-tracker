"""The one pupil-ellipse description used everywhere in the project.

An Ellipse is in image pixels: centre (x, y), the FULL lengths of the major and
minor axes, and `angle` = direction of the major axis in degrees, measured from
the image x-axis towards the image y-axis (y points down), in [0, 180).

Other tools differ: OpenCV's fitEllipse and pye3d (Pupil Labs format) give
axes in either order with the angle of the FIRST axis. Converters live here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Ellipse:
    center: tuple[float, float]
    major: float
    minor: float
    angle: float

    @classmethod
    def from_pye3d(cls, d: dict) -> Ellipse:
        (w, h), a = d["axes"], d["angle"]
        if w >= h:
            return cls(tuple(d["center"]), w, h, a % 180.0)
        return cls(tuple(d["center"]), h, w, (a + 90.0) % 180.0)

    @classmethod
    def from_opencv(cls, rect) -> Ellipse:
        """OpenCV RotatedRect / fitEllipse output: ((cx, cy), (w, h), angle of w)."""
        center, axes, angle = rect
        return cls.from_pye3d({"center": center, "axes": axes, "angle": angle})

    def to_pye3d(self) -> dict:
        """Minor axis first, angle of the minor axis (what pye3d reads)."""
        return {
            "center": self.center,
            "axes": (self.minor, self.major),
            "angle": (self.angle + 90.0) % 180.0,
        }

    def transformed(self, affine) -> Ellipse:
        """The exact image of this ellipse under an affine map [[a, b, tx], [c, d, ty]]
        (an affine map takes an ellipse to an ellipse)."""
        A = np.asarray(affine, float)
        M, t = A[:, :2], A[:, 2]
        th = np.radians(self.angle)
        R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        # points c + R diag(a, b) u for unit u; the image is c' + (M R diag(a, b)) u
        L = M @ R @ np.diag([self.major / 2, self.minor / 2])
        centre = M @ np.asarray(self.center, float) + t
        U, sv, _ = np.linalg.svd(L)  # L = U diag(sv) V^T: the new semi-axes are sv along U's columns
        angle = float(np.degrees(np.arctan2(U[1, 0], U[0, 0]))) % 180.0
        return Ellipse((float(centre[0]), float(centre[1])), float(2 * sv[0]), float(2 * sv[1]), angle)
