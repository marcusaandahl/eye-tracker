"""Issue #3 seam 1: the recording protocol (DECISIONS 84-86)."""

import pytest
from et_core.protocol import solo_1m_protocol, tag_id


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


def test_every_target_is_held_for_3_seconds():  # DECISIONS 142 (5 s in DECISIONS 110, 2 s before)
    assert all(s.duration_s == 3.0 for s in solo_1m_protocol()[1:])


# Issue #6, DECISIONS 147-149: the solo run at 1, 2 and 3 m
from et_core.protocol import board_tags, solo_protocol  # noqa: E402


def test_the_default_solo_run_is_1m_then_a_board_change_warm_up_and_grid_at_2m_and_3m():
    steps = solo_protocol()
    assert steps[:11] == solo_1m_protocol()
    for start, d in ((11, 2.0), (22, 3.0)):
        change, warm_up, *grid = steps[start:start + 11]
        assert change.board_change_m == d and change.target is None
        assert f"{d:g} m board" in change.text and "space" in change.text.lower()
        assert warm_up.target is None and warm_up.board_change_m is None and warm_up.duration_s == 10.0
        assert f"{d:g} m board" in warm_up.text
        assert [s.target.tag_id for s in grid] == board_tags(d)
    assert len(steps) == 33
    assert sum(s.is_calibration for s in steps) == 1  # kappa once, at 1 m (DECISIONS 148)


def test_only_1m_is_the_solo_1m_run():
    assert solo_protocol((1.0,)) == solo_1m_protocol()


def test_each_step_knows_which_tags_count_as_seen():
    steps = solo_protocol()
    assert steps[0].expected_tags == set()  # warm-up: nothing to check
    assert steps[1].expected_tags == {13}
    assert steps[11].expected_tags == set(range(18, 27))  # any tag of the 2 m board


def test_board_tags():
    assert board_tags(1.0) == list(range(9, 18)) and board_tags(3.0) == list(range(27, 36))
