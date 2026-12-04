"""The LEDs' glints and a crop centred on them (issue #33, PRD 07, DECISIONS 162, 276-279).

The eye camera's four infrared LEDs show on the cornea as a 2×2 square of saturated dots, ~8 px across and ~9 px
down, 12–23 px below the pupil. Often only one side of it shows, and a frame holds dozens of other bright spots
(tear line, skin, windows), so the glints are found as the LEDs' pattern:

    spots:  ≥ 250 grey, 4–40 px area, inside the last good iris (EllSeg's ellipse, enlarged 10%); glints are the
            LEDs' reflection on the cornea, so a cluster on the skin or lid does not count (decision 283)
    full:   4 spots in a 2×2 square, sides 6–12 px
    pair:   2 spots forming one side of that square (side by side or one above the other), 6–12 px apart
    else:   not found (a single spot, a scattered set)

The glint crop runs EllSeg on the 320×240 window centred on the cluster; without one, on the window around the last
good pupil; without that, on the whole image (decision 162), whose iris allows a glint search on the next frame.
Glints are prioritised, not relied on (decision 282): they often show on our rig, not always. A pupil failing the
checks is not followed.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from itertools import combinations
from typing import Callable, Literal

import cv2
import numpy as np

from et_core.named_types import CvEllipse, GreyImage, Image
from et_core.pupil_checks import failed_check
from et_real.ellseg import EllSegResult
from et_real.eye_crop import _crop, _gray, _shift
from et_real.pupil_checks import pupil_measures

BRIGHT = 250  # grey level of a glint (saturated)
AREA = (4, 40)  # px, at the 250 threshold (the dots are 7–21 px there; 16–21 px at 200)
SIDE = (6.0, 12.0)  # the square's side, px
ALIGN = 3.0  # px: how far a side may lean off horizontal / vertical
IRIS_MARGIN = 1.1  # the last iris, enlarged: the eye moves a little between frames

Kind = Literal["full", "pair"]
Point = tuple[float, float]


@dataclass(frozen=True)
class Glints:
    kind: Kind | None  # None = not found
    centre: Point | None
    dots: tuple[Point, ...] = ()


NOT_FOUND = Glints(None, None)


def spots(gray: GreyImage) -> list[Point]:
    """Centres of the small saturated spots."""
    _, mask = cv2.threshold(gray, BRIGHT - 1, 255, cv2.THRESH_BINARY)
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
    return [(float(cents[i][0]), float(cents[i][1])) for i in range(1, n) if AREA[0] <= stats[i][4] <= AREA[1]]


def _side(a: Point, b: Point) -> Literal["h", "v"] | None:
    """Do two spots form one side of the square? 'h' side by side, 'v' one above the other."""
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    if SIDE[0] <= dx <= SIDE[1] and dy <= ALIGN:
        return "h"
    if SIDE[0] <= dy <= SIDE[1] and dx <= ALIGN:
        return "v"
    return None


def _centre(ps: tuple[Point, ...]) -> Point:
    return float(np.mean([p[0] for p in ps])), float(np.mean([p[1] for p in ps]))


def inside(p: Point, ellipse: CvEllipse, scale: float = 1.0) -> bool:
    """Is p inside the OpenCV ellipse ((cx, cy), (full width, full height), angle°), enlarged by scale?"""
    (cx, cy), (w, h), ang = ellipse
    a, b = scale * w / 2.0, scale * h / 2.0
    t = np.radians(ang)
    dx, dy = p[0] - cx, p[1] - cy
    u, v = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
    return a > 0 and b > 0 and (u / a) ** 2 + (v / b) ** 2 <= 1.0


def find_glints(gray: GreyImage, iris: CvEllipse | None) -> Glints:
    """The LEDs' cluster inside the last good iris (decision 283); none without an iris. A full square beats a
    pair; ties go to the one nearest the iris centre."""
    if iris is None:
        return NOT_FOUND
    ps = [p for p in spots(gray) if inside(p, iris, IRIS_MARGIN)]
    anchor = iris[0]
    sides = [(a, b) for a, b in combinations(ps, 2) if _side(a, b)]
    full: list[tuple[Point, ...]] = []
    for (a, b), (c, d) in combinations([s for s in sides if _side(*s) == "h"], 2):
        top, bottom = sorted([sorted((a, b)), sorted((c, d))], key=lambda s: s[0][1])
        if _side(top[0], bottom[0]) == "v" and _side(top[1], bottom[1]) == "v":
            full.append((top[0], top[1], bottom[0], bottom[1]))

    def dist(cl: tuple[Point, ...]) -> float:
        c = _centre(cl)
        return float(np.hypot(c[0] - anchor[0], c[1] - anchor[1]))
    if full:
        best = min(full, key=dist)
        return Glints("full", _centre(best), best)
    if sides:
        best = min(sides, key=dist)
        return Glints("pair", _centre(best), best)
    return NOT_FOUND


def _passes_checks(gray: GreyImage, r: EllSegResult) -> bool:
    return r.pupil is not None and failed_check(r.pupil_confidence, *pupil_measures(gray, r.pupil, r.iris)) is None


Level = Literal["glint", "last pupil", "whole image"]


class GlintCroppedEllSeg:
    """Wraps an EllSeg detector (or anything with the same call); one per video, frames in order. After each call:
    `level` (where the crop came from), `glints` (this frame's cluster), `passes` (levels counted)."""

    def __init__(self, detector: Callable[[Image], EllSegResult],
                 check: Callable[[GreyImage, EllSegResult], bool] = _passes_checks) -> None:
        self.detector = detector
        self.check = check
        self.last_pupil: Point | None = None
        self.last_iris: CvEllipse | None = None  # whole-image pixels
        self.level: Level = "whole image"
        self.glints: Glints = NOT_FOUND
        self.passes: Counter = Counter()

    @property
    def device(self) -> str | None:
        return getattr(self.detector, "device", None)

    def __call__(self, img: Image) -> EllSegResult:
        gray = _gray(img)
        self.glints = find_glints(gray, iris=self.last_iris)
        if self.glints.centre is not None:
            self.level, centre = "glint", self.glints.centre
        elif self.last_pupil is not None:
            self.level, centre = "last pupil", self.last_pupil
        else:
            self.level, centre = "whole image", None
        self.passes[self.level] += 1
        if centre is None:
            r = self.detector(img)
            ok = r.pupil is not None and self.check(gray, r)
            self.last_pupil = r.pupil[0] if ok and r.pupil is not None else None
            self.last_iris = r.iris if ok else None
            return r
        crop, x0, y0 = _crop(img, centre)
        r = self.detector(crop)
        ok = r.pupil is not None and self.check(_gray(crop), r)
        self.last_pupil = (r.pupil[0][0] + x0, r.pupil[0][1] + y0) if ok and r.pupil is not None else None
        self.last_iris = _shift(r.iris, x0, y0) if ok else None
        to_crop = np.array([[1.0, 0, -x0], [0, 1.0, -y0], [0, 0, 1]])
        return replace(r, pupil=_shift(r.pupil, x0, y0), iris=_shift(r.iris, x0, y0), to_canvas=r.to_canvas @ to_crop)
