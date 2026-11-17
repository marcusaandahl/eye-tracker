"""Seam 1: ellipse converters (DECISIONS 65).

Expected values come from projecting a tilted circle with pye3d's own projector,
which matched cv2.fitEllipse on the same points: both put the MINOR axis first
and give the angle of that first axis.
"""

import pytest

from et_core.ellipse import Ellipse

# A pupil tilted sideways: shortened along x, so the minor axis lies along x
# (OpenCV angle ~176°) and the major axis is ~vertical (86.42°).
PYE3D_DICT = {"center": (355.63, 215.99), "axes": (41.631, 48.039), "angle": 176.42}


def test_reads_pye3d_format_as_major_minor_and_major_axis_direction():
    e = Ellipse.from_pye3d(PYE3D_DICT)
    assert e.center == pytest.approx((355.63, 215.99))
    assert e.major == pytest.approx(48.039)
    assert e.minor == pytest.approx(41.631)
    assert e.angle == pytest.approx(86.42)


def test_writes_back_to_the_same_pye3d_format():
    d = Ellipse.from_pye3d(PYE3D_DICT).to_pye3d()
    assert d["center"] == pytest.approx(PYE3D_DICT["center"])
    assert d["axes"] == pytest.approx(PYE3D_DICT["axes"])
    assert d["angle"] == pytest.approx(PYE3D_DICT["angle"])


def test_reads_opencv_tuple_with_major_axis_first():
    e = Ellipse.from_opencv(((10.0, 20.0), (40.0, 20.0), 30.0))
    assert (e.major, e.minor, e.angle) == pytest.approx((40.0, 20.0, 30.0))


def test_stretching_a_circle_vertically_gives_an_upright_ellipse():
    circle = Ellipse((10.0, 20.0), 10.0, 10.0, 0.0)
    e = circle.transformed([[1, 0, 0], [0, 2, 0]])  # y doubled, about the origin
    assert e.center == pytest.approx((10.0, 40.0))
    assert (e.major, e.minor) == pytest.approx((20.0, 10.0))
    assert e.angle == pytest.approx(90.0)


def test_a_shift_only_moves_the_ellipse():
    e = Ellipse.from_pye3d(PYE3D_DICT).transformed([[1, 0, -5.0], [0, 1, 7.0]])
    assert e.center == pytest.approx((350.63, 222.99))
    assert (e.major, e.minor, e.angle) == pytest.approx((48.039, 41.631, 86.42))


def test_a_tilted_ellipse_stretched_and_back_is_unchanged():
    e = Ellipse((300.0, 200.0), 60.0, 30.0, 35.0)
    back = e.transformed([[1, 0, 0], [0, 1.0026, -0.5]]).transformed([[1, 0, 0], [0, 1 / 1.0026, 0.5 / 1.0026]])
    assert back.center == pytest.approx(e.center)
    assert (back.major, back.minor, back.angle) == pytest.approx((60.0, 30.0, 35.0))
