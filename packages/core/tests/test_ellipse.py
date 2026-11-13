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
