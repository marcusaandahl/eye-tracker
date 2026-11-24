"""Drawn camera images of a simulated session, for watching only (DECISIONS 118).

Processing never sees these: it reads the exact ellipses and tag corners the
simulator writes (DECISIONS 9). The images are drawn in undistorted pixels,
like the image stages' output of a real session.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from et_core.ellipse import Ellipse
from et_core.lens import LensCalibration
from et_core.named_types import Direction, GreyImage, Image, TagCorners, Vector3Like
from et_core.synthetic import SyntheticEye

FOURCC = "FFV1"  # lossless, like a real recording
NOMINAL_FPS = 30.0  # header only; the real times are in the CSVs
EYE_RADIUS_MM = 12.0
IRIS_RADIUS_MM = 6.0
SKIN, SCLERA, IRIS, PUPIL = 170, 235, 110, 15
SHIFT = 4  # sub-pixel drawing


def _draw_ellipse(img: GreyImage, e: Ellipse, value: int) -> None:
    s = 2 ** SHIFT
    cv2.ellipse(img, (round(e.center[0] * s), round(e.center[1] * s)),
                (round(e.major / 2 * s), round(e.minor / 2 * s)), e.angle, 0, 360, value, -1, cv2.LINE_AA, SHIFT)


def eye_image(eye_centre_mm: Vector3Like, optical_axis_cam: Direction, pupil: Ellipse | None,
              lens: LensCalibration) -> Image:
    """The eye as the eye camera sees it: skin, the eyeball's white, the iris and
    the exact pupil ellipse. `pupil` None = pupil turned away (only the white shows)."""
    w, h = lens.resolution
    img = np.full((h, w), SKIN, np.uint8)
    c = np.asarray(eye_centre_mm, float)
    centre_px = (lens.K @ (c / c[2]))[:2]
    _draw_ellipse(img, Ellipse(tuple(centre_px), 2 * lens.K[0, 0] * EYE_RADIUS_MM / c[2],
                               2 * lens.K[1, 1] * EYE_RADIUS_MM / c[2], 0.0), SCLERA)
    if pupil is not None:
        iris = SyntheticEye(centre_mm=tuple(c), pupil_radius_mm=IRIS_RADIUS_MM).ellipse(optical_axis_cam, lens)
        _draw_ellipse(img, iris, IRIS)
        _draw_ellipse(img, pupil, PUPIL)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def scene_image(tags_px: dict[int, TagCorners], lens: LensCalibration) -> Image:
    """The scene camera's view: a light background with each tag as a dark square,
    its ID, and a white dot at its centre (where the fixation dot is)."""
    w, h = lens.resolution
    img = np.full((h, w, 3), 200, np.uint8)
    for tag_id, corners in tags_px.items():
        pts = np.round(corners * 2 ** SHIFT).astype(np.int32)
        cv2.fillPoly(img, [pts], (40, 40, 40), cv2.LINE_AA, SHIFT)
        centre = corners.mean(axis=0)
        cv2.circle(img, tuple(np.round(centre).astype(int)), 3, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.putText(img, str(tag_id), tuple(np.round(corners[3] + [0, 14]).astype(int)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (0, 0, 0), 1, cv2.LINE_AA)
    return img


class VideoFile:
    def __init__(self, path: Path, size: tuple[int, int]) -> None:
        self._w = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*FOURCC), NOMINAL_FPS, size)
        if not self._w.isOpened():
            raise RuntimeError(f"Could not open a {FOURCC} video writer for {path}")

    def write(self, img: Image) -> None:
        self._w.write(img)

    def close(self) -> None:
        self._w.release()
