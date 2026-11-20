"""Issue #3 seam 3: the tag check, with the fixation dot printed on the tag (DECISIONS 85)."""

import cv2
import numpy as np
import pytest
from et_real.tags import detect_tags, tag_image, visible_tags

RESOLUTION = (640, 480)


def scene_with_tag(tag_id, side_px=70, tilt=0.25, blur=1.2, dot=True):
    """A grey scene with one printed tag (white margin round it), seen slightly
    from the side and a little out of focus, like the scene camera at 1 m."""
    tag = tag_image(tag_id, side_px * 4, dot=dot)  # drawn big, then shrunk into the scene
    pad = side_px  # white paper round the tag
    paper = cv2.copyMakeBorder(tag, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    h, w = paper.shape
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    cx, cy, s = 320, 240, (side_px + 2 * pad / 4) / 2
    dst = np.float32([[cx - s, cy - s * (1 - tilt)], [cx + s, cy - s], [cx + s, cy + s], [cx - s, cy + s * (1 - tilt)]])
    scene = cv2.warpPerspective(paper, cv2.getPerspectiveTransform(src, dst), RESOLUTION, flags=cv2.INTER_AREA,
                                borderValue=120)
    return cv2.GaussianBlur(scene, (0, 0), blur)


def test_tag_with_fixation_dot_is_still_found_by_its_id():
    assert visible_tags(scene_with_tag(13)) == {13}


@pytest.mark.parametrize("tag_id", [9, 10, 11, 12, 14, 15, 16, 17])
def test_every_1m_tag_with_its_dot_decodes(tag_id):
    assert visible_tags(scene_with_tag(tag_id)) == {tag_id}


def test_an_empty_scene_has_no_tags():
    assert visible_tags(np.full((480, 640), 200, np.uint8)) == set()


def test_the_dot_is_drawn_at_the_tag_centre():
    """Black core exactly at the centre, white ring round it on all sides, whatever the cells below."""
    side = 400
    img = tag_image(13, side, dot=True)
    c, cell = (side - 1) / 2, side / 8
    assert img[round(c), round(c)] == 0  # black core
    ring = 0.15 * cell  # between core (0.1 cell) and ring edge (0.2 cell)
    for angle in np.radians([0, 45, 90, 135, 180, 225, 270, 315]):
        x, y = c + ring * np.cos(angle), c + ring * np.sin(angle)
        assert img[round(y), round(x)] == 255


def strict_ids(gray):
    """Decode with the tag family's error correction OFF: any bit the dot flips makes the tag unreadable."""
    from et_real.tags import DICTIONARY

    params = cv2.aruco.DetectorParameters()
    params.errorCorrectionRate = 0.0
    _, ids, _ = cv2.aruco.ArucoDetector(DICTIONARY, params).detectMarkers(gray)
    return set() if ids is None else {int(i) for i in ids.ravel()}


@pytest.mark.parametrize("tag_id", range(9, 18))
def test_the_dot_flips_no_bits(tag_id):
    """The decoder's error correction could hide a too-big dot (it eats into the margin
    needed at 2-3 m), so check with correction off, on a sharp straight-on view."""
    assert strict_ids(scene_with_tag(tag_id, tilt=0.0, blur=0.5)) == {tag_id}


def test_tag_centre_is_where_the_diagonals_cross_not_the_corner_average():
    from et_core.tag_geometry import tag_centre

    # a 80 mm square, tilted 50° about the vertical, 300 mm away; pinhole f = 600 px, centre (320, 240)
    a = np.radians(50)
    half = 40.0
    pts3d = [np.array([x * np.cos(a), y, 300 + x * np.sin(a)]) for x, y in
             [(-half, -half), (half, -half), (half, half), (-half, half)]]
    project = lambda p: np.array([600 * p[0] / p[2] + 320, 600 * p[1] / p[2] + 240])  # noqa: E731
    corners = np.array([project(p) for p in pts3d])
    true_centre = project(np.array([0.0, 0.0, 300.0]))
    assert np.allclose(tag_centre(corners), true_centre, atol=1e-6)
    assert not np.allclose(corners.mean(axis=0), true_centre, atol=0.5)  # the average really is off


def test_tag_sizes_file_gives_each_tags_measured_size_by_id(tmp_path):
    from et_core.tag_geometry import TagPrint, TagSizes

    sizes = TagSizes([TagPrint(ids=list(range(9, 18)), nominal_mm=80.0, measured_mm=76.8,
                               file="tools/targets/targets_1m_ids9-17_80mm.pdf")])
    sizes.save(tmp_path / "tags.json")
    back = TagSizes.load(tmp_path / "tags.json")

    assert back == sizes
    assert back.measured_mm(13) == 76.8
    with pytest.raises(KeyError, match="30"):
        back.measured_mm(30)  # not printed yet


def test_a_print_can_say_how_its_size_was_found(tmp_path):
    """Tags too big for the calipers get their size from the scale bar; the file says so."""
    from et_core.tag_geometry import TagPrint, TagSizes

    sizes = TagSizes([TagPrint(ids=list(range(18, 27)), nominal_mm=170.0, measured_mm=163.7,
                               note="170 x 0.963, from the scale bar")])
    sizes.save(tmp_path / "tags.json")

    assert TagSizes.load(tmp_path / "tags.json") == sizes


SCENE_LENS_PATH = __import__("pathlib").Path(__file__).resolve().parents[3] / "calibration" / "scene_camera.json"


def known_tag_pose(size_mm=76.8):
    """A tag 1 m away, 200 mm right and 100 mm up, turned 20° about the vertical."""
    a = np.radians(20)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    centre = np.array([200.0, -100.0, 1000.0])
    h = size_mm / 2
    # tag corners in OpenCV/ArUco order (top-left, top-right, bottom-right, bottom-left), tag plane x right, y down
    corners_3d = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]]) @ R.T + centre
    return R, centre, corners_3d


def test_tag_position_from_its_corners_through_the_real_scene_lens_is_within_1mm():
    from et_core.lens import LensCalibration
    from et_core.tag_geometry import tag_position

    lens = LensCalibration.load(SCENE_LENS_PATH)
    _, centre, corners_3d = known_tag_pose()
    px, _ = cv2.projectPoints(corners_3d, np.zeros(3), np.zeros(3), lens.K, lens.distortion)
    found = tag_position(px.reshape(4, 2), lens.K, lens.distortion, size_mm=76.8)
    assert np.linalg.norm(found - centre) < 1.0


def draw_known_tag_scene(lens, tag_id=13, size_mm=76.8):
    """An undistorted scene frame with the known tag drawn in it (drawn 4x larger, then shrunk)."""
    R, centre, _ = known_tag_pose(size_mm)
    side_px, ss = 400, 4
    pad = side_px // 4
    tag = cv2.copyMakeBorder(tag_image(tag_id, side_px), pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    mm_per_px = size_mm / side_px
    # tag-image pixel (u, v) -> tag-plane mm; pixel centres are integers, black edge at -0.5 .. side-0.5
    off = (0.5 - pad) * mm_per_px - size_mm / 2
    to_mm = np.array([[mm_per_px, 0, off], [0, mm_per_px, off], [0, 0, 1]])
    H = lens.K @ np.column_stack([R[:, 0], R[:, 1], centre])  # tag plane -> undistorted image
    big = np.array([[ss, 0, (ss - 1) / 2], [0, ss, (ss - 1) / 2], [0, 0, 1]])
    w, h = lens.resolution
    img = cv2.warpPerspective(tag, big @ H @ to_mm, (w * ss, h * ss), flags=cv2.INTER_LINEAR, borderValue=200)
    return cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA), centre


def test_tag_position_from_a_drawn_and_detected_tag_is_within_1_percent_of_the_distance():
    from et_core.lens import LensCalibration
    from et_core.tag_geometry import tag_position

    lens = LensCalibration.load(SCENE_LENS_PATH)
    img, centre = draw_known_tag_scene(lens)
    found = tag_position(detect_tags(img)[13], lens.K, None, size_mm=76.8)
    assert np.linalg.norm(found - centre) < 0.01 * centre[2]
