"""Named types used across the project, so a signature says what a value IS, not just
"an array".

These are aliases: at run time they are plain numpy arrays and tuples, and nothing checks
a shape, a unit or the number type (all arrays are typed as plain np.ndarray). The name, and the comment beside it, tell the reader. Checked with
pyright (`uvx pyright`, settings in pyrightconfig.json).

The three coordinate frames (docs/guide/2-the-rig.md), all in millimetres:
  eye camera frame    where pye3d gives the eyeball and its direction
  rig frame           level; origin on the eye camera's tilt axis; x right, y down, z forward
  scene camera frame  where the tags are; the error is measured here
"""

from __future__ import annotations

from typing import Any, Literal, Sequence, TypeAlias

import numpy as np
from numpy.typing import ArrayLike

# ---- geometry (3D) ----
PointMM: TypeAlias = np.ndarray
"""Shape (3,): a position x, y, z in mm, in one of the three frames (the name of the
variable or function says which)."""

Direction: TypeAlias = np.ndarray
"""Shape (3,): a unit vector (length 1), e.g. the optical axis or a line of sight."""

Rotation: TypeAlias = np.ndarray
"""Shape (3, 3): a camera's x, y, z axes as columns, in the rig frame. Multiplying a
camera-frame vector by it gives the same vector in the rig frame."""

Vector3Like: TypeAlias = ArrayLike
"""Anything that becomes 3 numbers with np.asarray: a tuple, a list or an array."""

# ---- cameras and images ----
CameraMatrix: TypeAlias = np.ndarray
"""Shape (3, 3): K = [[fx, 0, cx], [0, fy, cy], [0, 0, 1]], in pixels."""

Distortion: TypeAlias = np.ndarray
"""Shape (5,): OpenCV's lens distortion (k1, k2, p1, p2, k3)."""

Image: TypeAlias = np.ndarray
"""Shape (height, width, 3) BGR colour, or (height, width) grey, 0-255."""

BGR: TypeAlias = tuple[int, int, int]
"""A colour for drawing with OpenCV: blue, green, red, each 0-255."""

GreyImage: TypeAlias = np.ndarray
"""Shape (height, width): one brightness per pixel, 0-255."""

PixelPoints: TypeAlias = np.ndarray
"""Shape (N, 2): N points (x, y) in pixels; x right, y down."""

TagCorners: TypeAlias = np.ndarray
"""Shape (4, 2): one AprilTag's four corners (x, y) in pixels, in the detector's order."""

Affine2D: TypeAlias = np.ndarray
"""Shape (2, 3) or (3, 3): maps pixel (x, y) to new pixels: [x', y'] = A @ [x, y, 1]."""

CvEllipse: TypeAlias = tuple[Sequence[float], Sequence[float], float]
"""OpenCV's ellipse ("RotatedRect"): ((centre x, centre y), (width, height), angle in
degrees). The width/height order is not fixed; et_core.ellipse converts it."""

# ---- time ----
Seconds: TypeAlias = float
"""A time on the recording's clock (time.monotonic() seconds; one clock for both cameras)."""

Times: TypeAlias = np.ndarray
"""Shape (N,): one time per frame, in seconds, on the recording's clock."""

# ---- sessions ----
Camera: TypeAlias = Literal["eye", "scene"]
"""Which of the two cameras."""

SessionInfo: TypeAlias = dict[str, Any]
"""session.json: subject, eye, protocol, started, clock (and stopped_early_at_step if q
was pressed; simulated sessions add what was simulated)."""
