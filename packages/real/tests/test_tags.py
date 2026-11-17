"""Issue #3 seam 3: the tag check, with the fixation dot printed on the tag (DECISIONS 85)."""

import cv2
import numpy as np
import pytest

from et_real.tags import tag_image, visible_tags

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
    from et_real.tags import tag_centre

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
    from et_real.tags import TagPrint, TagSizes

    sizes = TagSizes([TagPrint(ids=list(range(9, 18)), nominal_mm=80.0, measured_mm=76.8,
                               file="tools/targets/targets_1m_ids9-17_80mm.pdf")])
    sizes.save(tmp_path / "tags.json")
    back = TagSizes.load(tmp_path / "tags.json")

    assert back == sizes
    assert back.measured_mm(13) == 76.8
    with pytest.raises(KeyError, match="30"):
        back.measured_mm(30)  # not printed yet
