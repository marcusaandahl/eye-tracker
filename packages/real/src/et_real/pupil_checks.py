"""The image measures behind the pupil checks (et_core.pupil_checks, DECISIONS 145)."""

from __future__ import annotations

import cv2
import numpy as np
from et_core.named_types import CvEllipse, GreyImage

RING_SCALE = 1.8  # the ring: the pupil ellipse grown 1.8×, minus the pupil


def pupil_measures(gray: GreyImage, pupil: CvEllipse, iris: CvEllipse | None) -> tuple[float, float | None]:
    """(contrast, size_ratio) for OpenCV-format ellipses in `gray`'s pixels.
    contrast: mean grey of the ring around the pupil minus mean grey inside it (0 if
    either is empty, e.g. off the image). size_ratio: pupil major / iris major (None
    without an iris)."""
    (cx, cy), (a, b), angle = pupil
    inside = np.zeros(gray.shape[:2], np.uint8)
    cv2.ellipse(inside, ((cx, cy), (a, b), angle), 255, -1)
    ring = np.zeros_like(inside)
    cv2.ellipse(ring, ((cx, cy), (a * RING_SCALE, b * RING_SCALE), angle), 255, -1)
    ring[inside > 0] = 0
    contrast = float(gray[ring > 0].mean() - gray[inside > 0].mean()) if inside.any() and ring.any() else 0.0
    size_ratio = None if iris is None else float(max(a, b) / max(iris[1]))
    return contrast, size_ratio
