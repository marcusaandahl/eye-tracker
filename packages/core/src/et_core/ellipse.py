"""The one pupil-ellipse description used everywhere in the project.

An Ellipse is in image pixels: centre (x, y), the FULL lengths of the major and
minor axes, and `angle` = direction of the major axis in degrees, measured from
the image x-axis towards the image y-axis (y points down), in [0, 180).

Other tools differ: OpenCV's fitEllipse and pye3d (Pupil Labs format) give
axes in either order with the angle of the FIRST axis. Converters live here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, TypedDict

import numpy as np

from et_core.named_types import Affine2D, CvEllipse


class Pye3dEllipse(TypedDict):
    """An ellipse as pye3d (Pupil Labs) writes it: axes as (minor, major) full lengths,
    `angle` the direction of the FIRST axis, in degrees."""

    center: tuple[float, float]
    axes: tuple[float, float]
    angle: float


@dataclass(frozen=True)
class Ellipse:
    center: tuple[float, float]  # (x, y) in pixels
    major: float  # full length of the long axis, pixels
    minor: float  # full length of the short axis, pixels
    angle: float  # direction of the major axis, degrees from image x towards image y, [0, 180)

    @classmethod
    def from_pye3d(cls, d: Pye3dEllipse) -> Ellipse:
        (w, h), a = d["axes"], d["angle"]
        if w >= h:
            return cls(_xy(d["center"]), w, h, a % 180.0)
        return cls(_xy(d["center"]), h, w, (a + 90.0) % 180.0)

    @classmethod
    def from_opencv(cls, rect: CvEllipse) -> Ellipse:
        """OpenCV RotatedRect / fitEllipse output: ((cx, cy), (w, h), angle of w)."""
        center, axes, angle = rect
        return cls.from_pye3d({"center": _xy(center), "axes": _xy(axes), "angle": float(angle)})

    def to_pye3d(self) -> Pye3dEllipse:
        """Minor axis first, angle of the minor axis (what pye3d reads)."""
        return {
            "center": self.center,
            "axes": (self.minor, self.major),
            "angle": (self.angle + 90.0) % 180.0,
        }

    def transformed(self, affine: Affine2D | list[list[float]]) -> Ellipse:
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


def _xy(point: Sequence[float]) -> tuple[float, float]:
    return float(point[0]), float(point[1])
