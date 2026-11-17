"""AprilTags (tag36h11) for the targets: drawing them with a fixation dot, and
checking which ones the scene camera sees (DECISIONS 85). Tag geometry without
images (centre, sizes, 3D position) is et_core.tag_geometry.

A 36h11 tag is 8 cells across from black edge to black edge (a 1-cell black
border round 6×6 data cells). Its centre falls on a corner where four cells
meet, and the decoder reads the middle of each cell, half a cell away. So a
dot 0.4 cells across (4 mm on an 80 mm tag) doesn't touch anything it reads.
"""

from __future__ import annotations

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
