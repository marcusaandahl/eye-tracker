"""Lens calibration from checkerboard views (issue #2, PRD 02 story 2).

Zhang's method via OpenCV `calibrateCamera`: the standard pinhole model with
5 distortion values (ADR 0004).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from et_core.lens import LensCalibration
from et_core.named_types import Direction, PixelPoints


@dataclass(frozen=True)
class Checkerboard:
    inner: tuple[int, int]  # inner corners (columns, rows), e.g. (9, 6) on a 10×7-square board
    square_mm: float  # measured on the print, not the size asked for

    def object_points(self) -> np.ndarray:
        """Corner positions on the flat board, mm, z = 0, in OpenCV's row-by-row order."""
        cols, rows = self.inner
        grid = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * self.square_mm
        return np.hstack([grid, np.zeros((len(grid), 1))]).astype(np.float32)


def calibrate(views: list[np.ndarray], board: Checkerboard, resolution: tuple[int, int]) -> LensCalibration:
    """K + distortion from >= 2 views of the board (each: the corners' pixels)."""
    obj = [board.object_points()] * len(views)
    img = [np.asarray(v, np.float32).reshape(-1, 1, 2) for v in views]
    rms, K, dist, _, _ = cv2.calibrateCamera(obj, img, resolution, None, None)
    return LensCalibration(
        resolution=(int(resolution[0]), int(resolution[1])),
        K=K,
        distortion=dist.ravel(),
        reprojection_error_px=float(rms),
    )


@dataclass(frozen=True)
class HalvesCheck:
    all: LensCalibration
    first_half: LensCalibration
    second_half: LensCalibration
    halves_K_difference_px: float  # largest gap in fx, fy, cx or cy between the halves


def calibrate_with_halves(views: list[np.ndarray], board: Checkerboard, resolution: tuple[int, int]) -> HalvesCheck:
    """Calibrate on all views, and separately on the first and second half (in
    the order grabbed), as a built-in "two calibrations agree" check (DECISIONS 78)."""
    mid = len(views) // 2
    first = calibrate(views[:mid], board, resolution)
    second = calibrate(views[mid:], board, resolution)
    idx = ([0, 1, 0, 1], [0, 1, 2, 2])  # fx, fy, cx, cy
    gap = float(np.max(np.abs(first.K[idx] - second.K[idx])))
    return HalvesCheck(calibrate(views, board, resolution), first, second, gap)


def find_corners(image: np.ndarray, board: Checkerboard) -> np.ndarray | None:
    """The board's inner-corner pixels (N×2, row by row), or None unless every
    corner is found. Uses OpenCV's sector-based detector, which is sub-pixel.

    OpenCV may number the corners from either end of the board. Reversed
    numbering is the same as the board turned 180° in its own plane, which
    doesn't change K, but view comparison needs one order: corner 0 is the end
    nearest the image's top-left."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    found, corners = cv2.findChessboardCornersSB(gray, board.inner, flags=cv2.CALIB_CB_ACCURACY)
    if not found:
        return None
    corners = corners.reshape(-1, 2).astype(np.float64)
    return corners[::-1].copy() if corners[0].sum() > corners[-1].sum() else corners


LIVE_LOOK_WIDTH = 960  # px: the quick look runs on a copy at most this wide


def look_for_board(image: np.ndarray, board: Checkerboard) -> np.ndarray | None:
    """Rough corners (to ~1 px, full-resolution pixels, same order as
    `find_corners`) or None, fast enough for every frame of a live feed: at
    1920×1080 the accurate search takes ~200 ms, so this looks on a copy at
    most LIVE_LOOK_WIDTH wide without the accuracy pass. Keep views with
    `find_corners`, not with these."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    scale = min(1.0, LIVE_LOOK_WIDTH / gray.shape[1])
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    found, corners = cv2.findChessboardCornersSB(small, board.inner)
    if not found:
        return None
    corners = (corners.reshape(-1, 2).astype(np.float64) + 0.5) / scale - 0.5  # pixel centres are integers
    return corners[::-1].copy() if corners[0].sum() > corners[-1].sum() else corners


# A view is worth keeping if, against EVERY view already kept, it moved, grew
# or tilted by at least this much (DECISIONS 77).
MIN_MOVE_FRACTION = 0.10  # of the image width
MIN_SIZE_CHANGE = 0.15  # relative change in apparent size
MIN_TILT_CHANGE_DEG = 10.0


def _view_summary(corners: PixelPoints, board: Checkerboard,
                  resolution: tuple[int, int]) -> tuple[np.ndarray, float, Direction]:
    """Where the board is (centre px), how big it looks (sqrt of its area in px)
    and which way it faces (unit normal). The normal uses a rough guessed lens
    (focal length = image width, centre = middle pixel): good enough to say
    whether a view tilted, which is all this is for."""
    corners = np.asarray(corners, np.float64)
    centre = corners.mean(axis=0)
    size = float(np.sqrt(cv2.contourArea(cv2.convexHull(corners.astype(np.float32)))))
    w, h = resolution
    guess_K = np.array([[w, 0, w / 2], [0, w, h / 2], [0, 0, 1]], np.float64)
    _, rvec, _ = cv2.solvePnP(board.object_points(), corners.astype(np.float32), guess_K, None)
    normal = cv2.Rodrigues(rvec)[0][:, 2]
    return centre, size, normal


def board_tilt(corners: np.ndarray, board: Checkerboard, resolution: tuple[int, int]) -> tuple[float, float]:
    """How far the board is turned, in degrees, seen from the camera:
    (right edge away, bottom edge away). Negative = that edge is closer, i.e.
    the opposite edge is away. Uses the rough guessed lens, so about ±5°."""
    _, _, n = _view_summary(corners, board, resolution)
    if n[2] < 0:  # make the normal point away from the camera
        n = -n
    # a plane whose right edge is further away has a normal leaning to -x (same for bottom / -y)
    return float(np.degrees(np.arctan2(-n[0], n[2]))), float(np.degrees(np.arctan2(-n[1], n[2])))


def is_new_view(
    corners: np.ndarray, kept: list[np.ndarray], board: Checkerboard, resolution: tuple[int, int]
) -> bool:
    """Should the auto-grab keep this view? Only if it differs from every view kept so far."""
    c, s, n = _view_summary(corners, board, resolution)
    for other in kept:
        oc, os_, on = _view_summary(other, board, resolution)
        moved = np.linalg.norm(c - oc) > MIN_MOVE_FRACTION * resolution[0]
        resized = abs(s / os_ - 1) > MIN_SIZE_CHANGE
        tilted = np.degrees(np.arccos(np.clip(abs(n @ on), -1, 1))) > MIN_TILT_CHANGE_DEG
        if not (moved or resized or tilted):
            return False
    return True


# The guided checklist (DECISIONS 81): only tilted views pin down the focal
# length, and only views near the edges pin down the distortion (findings F6).
MIN_TILT_DEG = 30.0
VIEWS_PER_TILT = 3
GRID = (8, 6)  # image cells, for coverage and corners


def cells_covered(views: list[np.ndarray], resolution: tuple[int, int]) -> np.ndarray:
    """Which cells of an 8×6 grid over the image were more than half covered by some view's board."""
    w, h = resolution
    gx, gy = GRID
    hit = np.zeros((gy, gx), bool)
    for v in views:
        mask = np.zeros((h, w), np.uint8)
        cv2.fillConvexPoly(mask, cv2.convexHull(np.round(v).astype(np.int32)), 1)
        for j in range(gy):
            for i in range(gx):
                hit[j, i] |= mask[j * h // gy:(j + 1) * h // gy, i * w // gx:(i + 1) * w // gx].mean() > 0.5
    return hit


def checklist_missing(views: list[np.ndarray], board: Checkerboard, resolution: tuple[int, int]) -> list[str]:
    """What the kept views still lack, in plain words; empty when the checklist is done."""
    tilts = [board_tilt(v, board, resolution) for v in views]
    counts = {
        "right edge away": sum(r >= MIN_TILT_DEG for r, _ in tilts),
        "left edge away": sum(r <= -MIN_TILT_DEG for r, _ in tilts),
        "bottom edge away": sum(b >= MIN_TILT_DEG for _, b in tilts),
        "top edge away": sum(b <= -MIN_TILT_DEG for _, b in tilts),
    }
    missing = [
        f"{name}: {n}/{VIEWS_PER_TILT} views tilted >= {MIN_TILT_DEG:g} deg"
        for name, n in counts.items()
        if n < VIEWS_PER_TILT
    ]
    # a corner is reached when some board corner lands in that corner cell of the 8×6 grid
    w, h = resolution
    cw, ch = w / GRID[0], h / GRID[1]
    pts = np.vstack(views) if views else np.empty((0, 2))
    for name, (left, top) in {"top-left": (True, True), "top-right": (False, True),
                              "bottom-left": (True, False), "bottom-right": (False, False)}.items():
        in_x = pts[:, 0] < cw if left else pts[:, 0] >= w - cw
        in_y = pts[:, 1] < ch if top else pts[:, 1] >= h - ch
        if not (in_x & in_y).any():
            missing.append(f"{name} corner of the image not reached")
    return missing


MAX_HALVES_GAP_FRACTION = 0.02  # of fx
MAX_REPROJECTION_PX = 0.5


def verdict(check: HalvesCheck, missing: list[str]) -> tuple[bool, list[str]]:
    """PASS only if the halves agree within 2 % of fx, the fit is under 0.5 px
    (DECISIONS 81) and the view checklist is done (`missing` empty, DECISIONS 83)."""
    reasons = []
    if missing:
        reasons.append("view checklist not done (the halves can agree and still be unstable): " + "; ".join(missing))
    fx = check.all.K[0, 0]
    if check.halves_K_difference_px > MAX_HALVES_GAP_FRACTION * fx:
        reasons.append(
            f"halves disagree by {check.halves_K_difference_px:.1f} px (limit {MAX_HALVES_GAP_FRACTION * fx:.1f} px = "
            f"{MAX_HALVES_GAP_FRACTION:.0%} of fx): the views don't pin the lens down; tilt more, reach the edges"
        )
    if check.all.reprojection_error_px > MAX_REPROJECTION_PX:
        reasons.append(
            f"reprojection error {check.all.reprojection_error_px:.2f} px (limit {MAX_REPROJECTION_PX} px): "
            "board not flat, blur, or wrong board size"
        )
    return not reasons, reasons
