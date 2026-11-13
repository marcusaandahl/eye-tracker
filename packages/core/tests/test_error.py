"""Seam 2: angular error, checked against angles worked out by hand (ADR 0003)."""

import pytest

from et_core.error import angle_between, error_at_eye, error_at_scene_camera


@pytest.mark.parametrize(
    "a, b, degrees",
    [
        ((1, 0, 0), (0, 1, 0), 90.0),
        ((1, 0, 0), (1, 1, 0), 45.0),
        ((0, 0, 1), (0, 0, 5), 0.0),
        # tan(1°) = 0.017455065: 17.455065 mm sideways at 1 m is 1°
        ((0, 0, 1000), (17.455065, 0, 1000), 1.0),
    ],
)
def test_angle_between_directions(a, b, degrees):
    assert angle_between(a, b) == pytest.approx(degrees, abs=1e-6)


# Scene-camera frame, mm, y down: the eye is 50 mm below the scene camera and
# looks exactly at a target 0.5 m straight ahead.
EYE = (0, 50, 0)
TARGET = (0, 0, 500)
GAZE = (0, -50, 500)  # eye -> target


def test_scene_camera_error_is_zero_at_the_known_depth():
    assert error_at_scene_camera(EYE, GAZE, TARGET, depth=500) == pytest.approx(0, abs=1e-9)


def test_assuming_1m_for_a_05m_target_gives_the_parallax_error():
    # gaze ray reaches z = 1000 at (0, -50, 1000); atan(50 / 1000) = 2.86241°
    assert error_at_scene_camera(EYE, GAZE, TARGET, depth=1000) == pytest.approx(2.86241, abs=1e-5)


def test_eye_error_is_the_angle_between_gaze_and_eye_to_target():
    # looking straight ahead, target 50 mm up at 0.5 m: atan(50 / 500) = 5.71059°
    assert error_at_eye(EYE, (0, 0, 1), TARGET) == pytest.approx(5.71059, abs=1e-5)
