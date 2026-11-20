"""Issue #2 seams (DECISIONS 75): calibrate, find_corners, is_new_view.

The "true" lens below is invented for the tests; every expected value comes
from it, not from the code under test.
"""

import cv2
import numpy as np
import pytest

from et_real.calibration import (
    Checkerboard,
    board_tilt,
    checklist_missing,
    calibrate,
    calibrate_with_halves,
    find_corners,
    look_for_board,
    is_new_view,
    verdict,
)

RESOLUTION = (640, 480)
TRUE_K = np.array([[600.0, 0, 330.0], [0, 602.0, 236.0], [0, 0, 1]])
TRUE_DIST = np.array([-0.25, 0.08, 0.001, -0.0005, 0.0])  # barrel distortion, like a cheap lens
BOARD = Checkerboard(inner=(9, 6), square_mm=25.0)


def pose(rx_deg, ry_deg, x_mm, y_mm, z_mm):
    """Board pose seen from the camera: tilts about x and y, then a shift."""
    rvec = cv2.Rodrigues(cv2.Rodrigues(np.radians([rx_deg, 0, 0]))[0] @ cv2.Rodrigues(np.radians([0, ry_deg, 0]))[0])[0]
    centre = np.array([(BOARD.inner[0] - 1) * BOARD.square_mm / 2, (BOARD.inner[1] - 1) * BOARD.square_mm / 2, 0])
    R = cv2.Rodrigues(rvec)[0]
    tvec = np.array([x_mm, y_mm, z_mm]) - R @ centre  # puts the board's middle at (x, y, z)
    return rvec, tvec


def project(rvec, tvec, K=TRUE_K, dist=TRUE_DIST):
    pts, _ = cv2.projectPoints(BOARD.object_points(), rvec, tvec, K, dist)
    return pts.reshape(-1, 2)


# 15 views: centre, corners and edges of the image, tilted different ways
POSES = [
    pose(rx, ry, x, y, z)
    for rx, ry, x, y, z in [
        (0, 0, 0, 0, 450), (20, 0, 0, 0, 420), (0, 25, 0, 0, 420), (-20, -20, 0, 0, 450),
        (10, 10, -110, -70, 480), (-10, 15, 110, -70, 480), (15, -10, -110, 70, 480), (-15, -15, 110, 70, 480),
        (0, 30, -120, 0, 500), (0, -30, 120, 0, 500), (30, 0, 0, -90, 500), (-30, 0, 0, 90, 500),
        (25, 25, 0, 0, 380), (-25, 25, -60, 40, 460), (5, -25, 60, -40, 400),
    ]
]


def test_calibration_recovers_a_known_lens():
    views = [project(r, t) for r, t in POSES]
    assert all(((v >= 0) & (v < RESOLUTION)).all() for v in views), "test poses must keep the board in the image"

    lens = calibrate(views, BOARD, RESOLUTION)

    assert lens.resolution == RESOLUTION
    np.testing.assert_allclose(lens.K, TRUE_K, atol=0.5)
    np.testing.assert_allclose(lens.distortion, TRUE_DIST, atol=0.01)
    assert lens.reprojection_error_px < 0.01


def test_halves_check_agrees_on_noisy_views():
    rng = np.random.default_rng(1)
    poses = POSES + POSES  # 30 views: each pose twice, with different noise
    views = [project(r, t) + rng.normal(0, 0.2, (BOARD.inner[0] * BOARD.inner[1], 2)) for r, t in poses]

    check = calibrate_with_halves(views, BOARD, RESOLUTION)

    # 0.2 px noise per axis -> about sqrt(2) * 0.2 = 0.28 px per corner
    assert 0.2 < check.all.reprojection_error_px < 0.35
    np.testing.assert_allclose(check.all.K, TRUE_K, atol=2.0)
    assert check.halves_K_difference_px < 3.0


def draw_board_photo(H_board_to_image, px_per_mm=8, margin_squares=1, supersample=4):
    """A synthetic grey photo of BOARD seen through homography H (board mm -> image px).
    Returns the image and the true corner pixels.

    Drawn at 4× size and averaged down, like a lens averages light onto a pixel.
    Warping straight down 6× leaves jagged edges that move corners ~0.2 px."""
    ss = supersample
    # small-image pixel x is big-image pixel ss*x + (ss-1)/2 (pixel centres are integers)
    to_big = np.array([[ss, 0, (ss - 1) / 2], [0, ss, (ss - 1) / 2], [0, 0, 1]])
    big = _draw_flat_warp(to_big @ H_board_to_image, px_per_mm, margin_squares, (RESOLUTION[0] * ss, RESOLUTION[1] * ss))
    photo = cv2.resize(big, RESOLUTION, interpolation=cv2.INTER_AREA)
    truth = cv2.perspectiveTransform(BOARD.object_points()[:, None, :2].astype(np.float64), H_board_to_image)
    return photo, truth.reshape(-1, 2)


def _draw_flat_warp(H_board_to_image, px_per_mm, margin_squares, size):
    cols, rows = BOARD.inner[0] + 1, BOARD.inner[1] + 1  # squares
    s = BOARD.square_mm * px_per_mm
    m = margin_squares * s
    flat = np.full((int(rows * s + 2 * m), int(cols * s + 2 * m)), 230, np.uint8)  # white paper
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                flat[int(m + r * s):int(m + (r + 1) * s), int(m + c * s):int(m + (c + 1) * s)] = 25
    # flat-image pixel centres are integers, so a square edge at k*s sits at k*s - 0.5
    mm_to_flat = np.array([[px_per_mm, 0, m + s - 0.5], [0, px_per_mm, m + s - 0.5], [0, 0, 1]])
    H = H_board_to_image @ np.linalg.inv(mm_to_flat)
    return cv2.warpPerspective(flat, H, size, flags=cv2.INTER_LINEAR, borderValue=128)


def test_finds_the_corners_of_a_tilted_board_to_a_tenth_of_a_pixel():
    rvec, tvec = pose(20, -15, 0, 0, 450)
    R = cv2.Rodrigues(rvec)[0]
    H = TRUE_K @ np.column_stack([R[:, 0], R[:, 1], tvec])  # board plane (z = 0) -> image, no distortion
    photo, truth = draw_board_photo(H / H[2, 2])

    corners = find_corners(photo, BOARD)

    assert corners is not None
    assert np.max(np.linalg.norm(corners - truth, axis=1)) < 0.1


def test_finds_nothing_when_the_board_is_not_whole_in_view():
    rvec, tvec = pose(0, 0, 250, 0, 450)  # pushed off the right edge
    R = cv2.Rodrigues(rvec)[0]
    H = TRUE_K @ np.column_stack([R[:, 0], R[:, 1], tvec])
    photo, _ = draw_board_photo(H / H[2, 2])
    assert find_corners(photo, BOARD) is None


def big_photo(x_mm):
    """The tilted-board photo scaled up 3x, like a 1920-wide webcam frame."""
    rvec, tvec = pose(20, -15, x_mm, 0, 450)
    R = cv2.Rodrigues(rvec)[0]
    H = TRUE_K @ np.column_stack([R[:, 0], R[:, 1], tvec])
    photo, _ = draw_board_photo(H / H[2, 2])
    return cv2.resize(photo, (RESOLUTION[0] * 3, RESOLUTION[1] * 3), interpolation=cv2.INTER_CUBIC)


def test_quick_look_finds_the_board_to_within_a_pixel_in_full_resolution_pixels():
    """The live loop looks on a small copy every frame (1080p accurate search is
    ~200 ms); the accurate search runs only on frames it keeps."""
    photo = big_photo(0)
    rough = look_for_board(photo, BOARD)
    assert rough is not None
    assert np.max(np.linalg.norm(rough - find_corners(photo, BOARD), axis=1)) < 1.0


def test_quick_look_finds_nothing_when_the_board_is_not_whole_in_view():
    assert look_for_board(big_photo(250), BOARD) is None


KEPT = project(*pose(0, 0, 0, 0, 450))


@pytest.mark.parametrize(
    "description, candidate, expected",
    [
        ("same pose, 0.3 px detector noise", KEPT + np.random.default_rng(2).normal(0, 0.3, KEPT.shape), False),
        ("barely moved: 3 mm and 3° (~4 px)", project(*pose(3, 0, 3, 0, 450)), False),
        ("moved sideways 60 mm (~80 px)", project(*pose(0, 0, 60, 0, 450)), True),
        ("tilted 25°, same place", project(*pose(0, 25, 0, 0, 450)), True),
        ("tilted 15° the other way", project(*pose(-15, 0, 0, 0, 450)), True),
        ("brought closer: 450 -> 350 mm (~29% bigger)", project(*pose(0, 0, 0, 0, 350)), True),
    ],
)
def test_is_new_view(description, candidate, expected):
    assert is_new_view(candidate, [KEPT], BOARD, RESOLUTION) is expected


def test_the_first_view_is_always_new():
    assert is_new_view(KEPT, [], BOARD, RESOLUTION) is True


@pytest.mark.parametrize(
    "rx, ry, right_edge_away, bottom_edge_away",
    [
        (0, 0, 0, 0),
        (0, 35, -35, 0),  # turned about the vertical: right edge comes closer
        (0, -35, 35, 0),
        (35, 0, 0, 35),  # turned about the horizontal: bottom edge goes away
        (-35, 0, 0, -35),
    ],
)
def test_board_tilt_says_which_edge_is_turned_away(rx, ry, right_edge_away, bottom_edge_away):
    corners = project(*pose(rx, ry, 0, 0, 450))
    right, bottom = board_tilt(corners, BOARD, RESOLUTION)
    assert right == pytest.approx(right_edge_away, abs=5)
    assert bottom == pytest.approx(bottom_edge_away, abs=5)


def corner_view(sx, sy):
    """Board pushed into one image corner (sx, sy = -1 or +1), 600 mm away."""
    return project(*pose(0, 0, sx * 215, sy * 155, 600))


ALL_CORNERS = [corner_view(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
ALL_TILTS = [project(*pose(rx, ry, 0, 0, 450)) for rx, ry in [(35, 0), (-35, 0), (0, 35), (0, -35)] for _ in range(3)]


def test_corner_views_stay_in_the_image():
    assert all(((v >= 0) & (v < RESOLUTION)).all() for v in ALL_CORNERS)


def test_checklist_lists_everything_missing_for_three_right_edge_away_views():
    views = [project(*pose(0, -35, 0, 0, 450))] * 3
    missing = checklist_missing(views, BOARD, RESOLUTION)
    assert "right edge away" not in " ".join(missing)
    for item in ["left edge away", "top edge away", "bottom edge away",
                 "top-left corner", "top-right corner", "bottom-left corner", "bottom-right corner"]:
        assert any(item in m for m in missing), item


def test_two_tilted_views_are_not_enough():
    views = [project(*pose(0, -35, 0, 0, 450))] * 2
    assert any("right edge away" in m for m in checklist_missing(views, BOARD, RESOLUTION))


def test_checklist_is_empty_when_all_tilts_and_corners_are_done():
    assert checklist_missing(ALL_TILTS + ALL_CORNERS, BOARD, RESOLUTION) == []


def halves(gap_px, reprojection_px, fx=700.0):
    from et_core.lens import LensCalibration
    from et_real.calibration import HalvesCheck

    lens = LensCalibration(RESOLUTION, np.array([[fx, 0, 320], [0, fx, 240], [0, 0, 1]]), np.zeros(5), reprojection_px)
    return HalvesCheck(lens, lens, lens, gap_px)


@pytest.mark.parametrize(
    "gap, reproj, passed, reason",
    [
        (10.0, 0.3, True, None),  # 2 % of fx 700 = 14 px
        (20.0, 0.3, False, "halves"),
        (10.0, 0.6, False, "reprojection"),
    ],
)
def test_verdict(gap, reproj, passed, reason):
    ok, reasons = verdict(halves(gap, reproj), missing=[])
    assert ok is passed
    if reason:
        assert any(reason in r for r in reasons)


def test_an_unfinished_checklist_fails_even_when_the_halves_agree():
    """DECISIONS 83: the first eye calibration agreed across halves but was unstable (findings F6)."""
    ok, reasons = verdict(halves(5.0, 0.3), missing=["top edge away: 0/3 views tilted >= 30 deg"])
    assert ok is False
    assert any("checklist" in r and "top edge away" in r for r in reasons)
