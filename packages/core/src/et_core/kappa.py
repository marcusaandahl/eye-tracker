"""Kappa: from the optical axis (where the eyeball points, what pye3d gives) to the
visual axis (where the person looks). DECISIONS 100.

Kappa is fixed relative to the eye, so it is two angles added to the eye's own
direction: horizontal (about the vertical axis) then vertical (about the turned
horizontal axis), i.e. Fick angles in the level rig frame (x subject's right,
y down, z forward). Positive horizontal = towards the subject's right, positive
vertical = up. Fitted once per person on the calibration target.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


def fick_angles(d) -> tuple[float, float]:
    """(horizontal, vertical) in degrees of a direction in the rig frame."""
    x, y, z = np.asarray(d, float) / np.linalg.norm(d)
    return float(np.degrees(np.arctan2(x, z))), float(np.degrees(np.arctan2(-y, np.hypot(x, z))))


def direction(horizontal_deg: float, vertical_deg: float) -> np.ndarray:
    """Unit direction in the rig frame from Fick angles (the inverse of fick_angles)."""
    h, v = np.radians(horizontal_deg), np.radians(vertical_deg)
    return np.array([np.sin(h) * np.cos(v), -np.sin(v), np.cos(h) * np.cos(v)])


@dataclass(frozen=True)
class Kappa:
    horizontal_deg: float
    vertical_deg: float

    @classmethod
    def fit(cls, optical_axes, lines_of_sight) -> Kappa:
        """Median angle difference between the true lines of sight (eye -> calibration
        target) and the optical axes, over the calibration frames (rig frame)."""
        o = np.array([fick_angles(d) for d in optical_axes])
        v = np.array([fick_angles(d) for d in lines_of_sight])
        dh, dv = np.median(v - o, axis=0)
        return cls(float(dh), float(dv))

    def apply(self, optical_axis) -> np.ndarray:
        h, v = fick_angles(optical_axis)
        return direction(h + self.horizontal_deg, v + self.vertical_deg)

    def as_dict(self) -> dict:
        return asdict(self)
