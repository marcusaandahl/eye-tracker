"""AprilTags (tag36h11) for the targets: drawing them with a fixation dot, and
checking which ones the scene camera sees (DECISIONS 85).

A 36h11 tag is 8 cells across from black edge to black edge (a 1-cell black
border round 6×6 data cells). Its centre falls on a corner where four cells
meet, and the decoder reads the middle of each cell, half a cell away. So a
dot 0.4 cells across (4 mm on an 80 mm tag) doesn't touch anything it reads.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
_PARAMS = cv2.aruco.DetectorParameters()
# OpenCV's default does no sub-pixel corner refinement: on a ~52 px tag at 1 m that put the
# tag 14 mm too far away; AprilTag refinement: 2.3 mm (findings F9).
_PARAMS.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_APRILTAG
_DETECTOR = cv2.aruco.ArucoDetector(DICTIONARY, _PARAMS)
CELLS = 8  # black edge to black edge
DOT_OUTER_CELLS = 0.4  # white ring
DOT_INNER_CELLS = 0.2  # black core


def tag_image(tag_id: int, side_px: int, dot: bool = True) -> np.ndarray:
    """The tag, black edge to black edge, `side_px` square; with the fixation
    dot (white ring, black core) at its centre."""
    img = cv2.aruco.generateImageMarker(DICTIONARY, tag_id, side_px)
    if dot:
        c = (side_px - 1) / 2
        cell = side_px / CELLS
        shift = 4  # draw with sub-pixel precision
        centre = (round(c * 2**shift), round(c * 2**shift))
        cv2.circle(img, centre, round(DOT_OUTER_CELLS / 2 * cell * 2**shift), 255, -1, cv2.LINE_AA, shift)
        cv2.circle(img, centre, round(DOT_INNER_CELLS / 2 * cell * 2**shift), 0, -1, cv2.LINE_AA, shift)
    return img


def detect_tags(gray: np.ndarray) -> dict[int, np.ndarray]:
    """Visible tags: ID -> its 4 corner pixels (OpenCV order: clockwise from top-left)."""
    corners, ids, _ = _DETECTOR.detectMarkers(gray)
    if ids is None:
        return {}
    return {int(i): c.reshape(4, 2) for i, c in zip(ids.ravel(), corners)}


def visible_tags(gray: np.ndarray) -> set[int]:
    return set(detect_tags(gray))


def tag_centre(corners: np.ndarray) -> np.ndarray:
    """Where the tag's centre (its fixation dot) appears: the crossing of its two
    diagonals. Under perspective that is exact; the average of the corners is not."""
    p0, p1, p2, p3 = np.asarray(corners, float)
    d1, d2 = p2 - p0, p3 - p1
    # solve p0 + s*d1 = p1 + u*d2
    s, _ = np.linalg.solve(np.column_stack([d1, -d2]), p1 - p0)
    return p0 + s * d1


@dataclass(frozen=True)
class TagPrint:
    """One printed batch of tags: which IDs, the size asked for and the size measured
    on the paper (black edge to black edge). Printers shrink pages by a few %, and
    tag distance scales with size, so the measured size is the one used (DECISIONS 96)."""

    ids: list[int]
    nominal_mm: float
    measured_mm: float
    file: str = ""


@dataclass(frozen=True)
class TagSizes:
    prints: list[TagPrint]

    def measured_mm(self, tag_id: int) -> float:
        for p in self.prints:
            if tag_id in p.ids:
                return p.measured_mm
        raise KeyError(f"tag {tag_id} is not in any printed batch in the tag sizes file")

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps({
            "_conventions": "measured_mm = size measured on the print, black edge to black edge; nominal_mm = size "
                            "asked for in tools/make_targets.py",
            "prints": [asdict(p) for p in self.prints],
        }, indent=2))

    @classmethod
    def load(cls, path: Path) -> TagSizes:
        d = json.loads(Path(path).read_text())
        return cls([TagPrint(**p) for p in d["prints"]])


def tag_position(corners: np.ndarray, K: np.ndarray, distortion: np.ndarray | None, size_mm: float) -> np.ndarray:
    """The tag's centre (its fixation dot) in camera mm, from its 4 corners in OpenCV
    order. `size_mm` must be the MEASURED size (tags.json): distance scales with it.
    Pass the lens distortion for raw-image corners, None for undistorted-image corners."""
    h = size_mm / 2
    tag_plane = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], np.float64)  # x right, y down
    ok, _, tvec = cv2.solvePnP(tag_plane, np.asarray(corners, np.float64).reshape(4, 1, 2), K, distortion,
                               flags=cv2.SOLVEPNP_IPPE)
    if not ok:
        raise ValueError("tag pose could not be solved")
    return tvec.ravel()
