"""EllSeg on a crop around the eye (DECISIONS 143–144).

EllSeg's input is 320×240, so a whole 640×480 eye image is halved first and a
~13 px pupil becomes ~6 px; on the 20 Nov +30° session that put the pupil ellipse
on the wrong place in 2 of 3 test frames at confidence ~0.9. A 320×240 crop around
the eye goes in at full resolution instead.

    first frame, or after a frame without a pupil:
        whole image -> where the iris is -> 320×240 crop around it -> EllSeg
    every other frame:
        320×240 crop around the previous frame's iris -> EllSeg
    a pupil that fails the checks (et_core.pupil_checks, DECISIONS 145) is not followed:
        the next frame starts from the whole image again

The crop is padded by repeating the edge pixels where it runs off the image, and
the ellipses are mapped back to whole-image pixels.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable
from dataclasses import replace

import cv2
import numpy as np

from et_core.pupil_checks import failed_check

from et_core.named_types import CvEllipse, GreyImage, Image

from et_real.ellseg import EllSegResult
from et_real.pupil_checks import pupil_measures

CROP_WH = (320, 240)  # EllSeg's input size: the crop goes in at full resolution


def _shift(ellipse: CvEllipse | None, dx: float, dy: float) -> CvEllipse | None:
    if ellipse is None:
        return None
    (cx, cy), axes, angle = ellipse
    return (cx + dx, cy + dy), axes, angle


def _gray(img: Image) -> GreyImage:
    return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def _crop(img: Image, centre: tuple[float, float]) -> tuple[Image, int, int]:
    """The CROP_WH window centred on `centre`, edge-padded; and its top-left in the image."""
    w, h = CROP_WH
    x0, y0 = int(round(centre[0] - w / 2)), int(round(centre[1] - h / 2))
    padded = cv2.copyMakeBorder(img, h, h, w, w, cv2.BORDER_REPLICATE)
    return padded[y0 + h:y0 + 2 * h, x0 + w:x0 + 2 * w], x0, y0


class CroppedEllSeg:
    """Wraps an EllSeg detector (or anything with the same call). Keeps where the eye
    was, so use one per video, frames in order. `passes` counts whole-image and crop runs."""

    def __init__(self, detector: Callable[[Image], EllSegResult]) -> None:
        self.detector = detector
        self.centre: tuple[float, float] | None = None
        self.passes: Counter = Counter()

    @property
    def device(self) -> str | None:
        return getattr(self.detector, "device", None)

    def __call__(self, img: Image) -> EllSegResult:
        if self.centre is None:
            whole = self.detector(img)
            self.passes["whole"] += 1
            found = whole.iris or whole.pupil
            if found is None:
                return whole
            self.centre = found[0]
        crop, x0, y0 = _crop(img, self.centre)
        r = self.detector(crop)
        self.passes["crop"] += 1
        found = r.iris or r.pupil
        ok = r.pupil is not None and failed_check(
            r.pupil_confidence, *pupil_measures(_gray(crop), r.pupil, r.iris)) is None
        self.centre = (found[0][0] + x0, found[0][1] + y0) if ok and found is not None else None
        to_crop = np.array([[1.0, 0, -x0], [0, 1.0, -y0], [0, 0, 1]])
        return replace(r, pupil=_shift(r.pupil, x0, y0), iris=_shift(r.iris, x0, y0),
                       to_canvas=r.to_canvas @ to_crop)
