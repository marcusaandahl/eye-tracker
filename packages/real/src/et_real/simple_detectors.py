"""Non-ML pupil detectors next to EllSeg (issue #35, E4, PRD 07, DECISIONS 11, 165, 291-293).

    hough: blur -> OpenCV's Hough circle transform -> the darkest circle (radius 5-20 px) -> the pupil's ellipse
           from the dark pixels within 1.5× its radius (Otsu threshold on that window): pye3d needs the ellipse,
           its shape is what tells it the gaze
    blob:  threshold at one grey level -> the largest round dark blob (50-2000 px, short axis ≥ 0.4 × long) that
           does not touch the image border (the eye image's corners are black) -> its ellipse

Both return an EllSegResult (no iris, confidence 1 when found, 0 when not), so the pupil checks do the filtering and
the rest of the pipeline is unchanged. Their settings were picked once on the 10 good labelled frames (data/labelled/,
smallest median distance to the labelled centres) and are fixed for everyone (decision 292): see `tune`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np

from et_core.named_types import GreyImage, Image
from et_real.ellseg import EllSegResult
from et_real.ellseg.detector import CvEllipse
from et_real.glints import GlintCroppedEllSeg

RADIUS_PX = (5, 20)  # pupil radius range; the labelled pupils are 8-10 px
BLOB_AREA = (50, 2000)
MIN_ROUNDNESS = 0.4  # short axis / long axis


@dataclass(frozen=True)
class HoughSettings:
    blur: int = 7  # median blur kernel (odd)
    param1: float = 60.0  # Canny's upper threshold inside HoughCircles
    param2: float = 12.0  # accumulator threshold: lower finds more circles


@dataclass(frozen=True)
class BlobSettings:
    grey: int = 45  # pixels darker than this are pupil candidates


# fixed after tuning on the 10 good labelled frames (decision 292; `tune`, 4 Dec): Hough within 0.6 px on all 10
# (median 0.31 px), blob within 0.6 px (median 0.25 px)
HOUGH = HoughSettings(blur=5, param1=150.0, param2=10.0)
BLOB = BlobSettings(grey=40)


def _gray(img: Image) -> GreyImage:
    return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def _result(pupil: CvEllipse | None, started: float) -> EllSegResult:
    return EllSegResult(pupil=pupil, iris=None, pupil_confidence=1.0 if pupil is not None else 0.0,
                        seg=np.zeros((240, 320), np.uint8), to_canvas=np.eye(3), ms=1000 * (time.perf_counter() - started))


def _ellipse_of(mask: np.ndarray, x0: int = 0, y0: int = 0, near: tuple[float, float] | None = None,
                inside_only: bool = False) -> CvEllipse | None:
    """The ellipse of the largest round blob in a binary mask (or the one containing `near`), offset back.
    inside_only: a blob touching the mask's edge is not a whole pupil (Hough's window, decision 296)."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    best, best_area = None, 0.0
    h, w = mask.shape
    for c in contours:
        area = cv2.contourArea(c)
        if len(c) < 5 or not BLOB_AREA[0] <= area <= BLOB_AREA[1]:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        if inside_only and (x == 0 or y == 0 or x + bw >= w or y + bh >= h):
            continue
        if near is not None and cv2.pointPolygonTest(c, (near[0] - x0, near[1] - y0), False) < 0:
            continue
        (cx, cy), (a, b), ang = cv2.fitEllipse(c)
        if min(a, b) < MIN_ROUNDNESS * max(a, b):
            continue
        if area > best_area:
            best, best_area = ((cx + x0, cy + y0), (a, b), ang), area
    return best


def hough(img: Image, s: HoughSettings | None = None) -> EllSegResult:
    s = s or HOUGH
    started = time.perf_counter()
    gray = _gray(img)
    blurred = cv2.medianBlur(gray, s.blur)
    circles = cv2.HoughCircles(blurred, cv2.HOUGH_GRADIENT, dp=1, minDist=10, param1=s.param1, param2=s.param2,
                               minRadius=RADIUS_PX[0], maxRadius=RADIUS_PX[1])
    if circles is None:
        return _result(None, started)

    def darkness(c: np.ndarray) -> float:
        m = np.zeros_like(gray)
        cv2.circle(m, (int(round(c[0])), int(round(c[1]))), max(int(c[2] * 0.7), 1), 255, -1)
        return float(gray[m > 0].mean()) if m.any() else 255.0
    cx, cy, r = min(circles[0], key=darkness)
    half = int(np.ceil(1.5 * r)) + 1  # +1: a pupil filling the window still has a border round it
    x0, y0 = max(int(cx) - half, 0), max(int(cy) - half, 0)
    win = blurred[y0:int(cy) + half + 1, x0:int(cx) + half + 1]
    if win.size == 0:
        return _result(None, started)
    _, dark = cv2.threshold(win, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return _result(_ellipse_of(dark, x0, y0, near=(float(cx), float(cy)), inside_only=True), started)


def blob(img: Image, s: BlobSettings | None = None) -> EllSegResult:
    s = s or BLOB
    started = time.perf_counter()
    gray = cv2.medianBlur(_gray(img), 5)
    dark = (gray < s.grey).astype(np.uint8) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark)
    h, w = dark.shape
    for i in range(1, n):  # the black corners: anything touching the border goes
        x, y, bw, bh, _ = stats[i]
        if x == 0 or y == 0 or x + bw >= w or y + bh >= h:
            dark[labels == i] = 0
    return _result(_ellipse_of(dark), started)


DETECTORS: dict[str, Callable[[Image], EllSegResult]] = {"hough": hough, "blob": blob}


def following_crop(detector: Callable[[Image], EllSegResult]) -> GlintCroppedEllSeg:
    """The 320×240 crop around the previous good pupil, the whole image when there is none (decision 293). These
    detectors give no iris, so the glint crop's wrapper never searches for glints: what is left is exactly this."""
    return GlintCroppedEllSeg(detector)


def tune(frames: list[tuple[Image, tuple[float, float]]]) -> tuple[HoughSettings, BlobSettings,
                                                                  dict[str, tuple[int, float]]]:
    """Pick each detector's settings (decision 292): fewest frames more than 3 px off the labelled centre (the
    acceptance), then the smallest median distance."""
    def score(det: Callable[[Image], EllSegResult]) -> tuple[int, float]:
        d = []
        for img, (x, y) in frames:
            r = det(img)
            d.append(np.inf if r.pupil is None else float(np.hypot(r.pupil[0][0] - x, r.pupil[0][1] - y)))
        return int(np.sum(np.array(d) > 3.0)), float(np.median(d))
    hs = [HoughSettings(b, p1, p2) for b in (3, 5, 7, 9, 11) for p1 in (30.0, 40.0, 60.0, 80.0, 100.0, 120.0, 150.0)
          for p2 in (6.0, 8.0, 10.0, 12.0, 15.0, 20.0, 25.0)]
    h_scores = {h: score(lambda im, h=h: hough(im, h)) for h in hs}
    bs = [BlobSettings(g) for g in range(10, 81, 5)]
    b_scores = {b: score(lambda im, b=b: blob(im, b)) for b in bs}
    bh, bb = min(h_scores, key=h_scores.__getitem__), min(b_scores, key=b_scores.__getitem__)
    return bh, bb, {"hough": h_scores[bh], "blob": b_scores[bb]}
