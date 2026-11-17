"""Issue #3 seam 1: the recording protocol (DECISIONS 84-86)."""

import pytest

from et_real.protocol import solo_1m_protocol, tag_id


@pytest.mark.parametrize(
    "distance_m, grid_pos, expected",
    [(0.5, 0, 0), (1.0, 0, 9), (1.0, 4, 13), (1.0, 8, 17), (2.0, 4, 22), (3.0, 8, 35)],
)
def test_tag_id_is_distance_number_times_9_plus_grid_position(distance_m, grid_pos, expected):
    assert tag_id(distance_m, grid_pos) == expected


def test_solo_1m_protocol_is_warm_up_then_calibration_target_then_the_1m_grid():
    steps = solo_1m_protocol()
    assert steps[0].target is None and "corner" in steps[0].text.lower()  # guided warm-up
    assert [s.target.tag_id for s in steps[1:]] == [13, 9, 10, 11, 12, 13, 14, 15, 16, 17]
    assert steps[1].is_calibration
    assert not any(s.is_calibration for s in steps[2:])
    assert all(s.target.distance_m == 1.0 for s in steps[1:])


def test_each_target_step_names_the_position_and_says_to_press_space():
    steps = solo_1m_protocol()
    assert "top left" in steps[2].text.lower()  # ID 9, grid position 0
    assert "centre" in steps[1].text.lower()  # calibration target
    assert "bottom right" in steps[-1].text.lower()  # ID 17, grid position 8
    assert all("space" in s.text.lower() for s in steps)


def test_every_target_is_held_for_5_seconds():  # DECISIONS 110: 2 s was too few frames (findings F13)
    assert all(s.duration_s == 5.0 for s in solo_1m_protocol()[1:])
