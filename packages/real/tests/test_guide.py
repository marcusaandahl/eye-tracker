"""Issue #3 seam 2: the step machine, driven by fake key presses and a fake clock."""

import pytest
from et_core.protocol import solo_1m_protocol
from et_real.guide import Guide


def run_through(guide, t=100.0, tag_seen=True):
    """Press Space on every step and let each hold run out. Returns the events."""
    events = list(guide.start())
    while not guide.done:
        events += guide.on_space(t, tag_seen=tag_seen)
        t += guide.current.duration_s
        events += guide.tick(t)
        t += 1.0  # a second to read the next instruction
    return events


def test_happy_path_records_one_segment_per_step_with_press_time_and_duration():
    steps = solo_1m_protocol()
    guide = Guide(steps)
    run_through(guide)

    segs = guide.segments
    assert len(segs) == len(steps) == 11
    assert segs[0].tag_id is None  # warm-up
    assert [s.tag_id for s in segs[1:]] == [13, 9, 10, 11, 12, 13, 14, 15, 16, 17]
    assert segs[1].is_calibration
    # warm-up pressed at 100 s, 10 s long; calibration pressed at 111 s, 3 s long
    assert (segs[0].start, segs[0].end) == (pytest.approx(100.0), pytest.approx(110.0))
    assert (segs[1].start, segs[1].end) == (pytest.approx(111.0), pytest.approx(114.0))


def test_happy_path_says_each_instruction_and_ticks_after_each_hold():
    steps = solo_1m_protocol()
    events = run_through(Guide(steps))
    said = [text for kind, text in events if kind == "say"]
    assert said[: len(steps)] == [s.text for s in steps]
    assert sum(kind == "tick" for kind, _ in events) == len(steps)
    assert events[-1][0] == "done"


def at_calibration_target():
    guide = Guide(solo_1m_protocol())
    guide.start()
    guide.on_space(0.0, tag_seen=False)  # warm-up: no tag to check
    guide.tick(10.0)
    return guide


def test_warm_up_does_not_need_a_tag():
    assert at_calibration_target().segments[0].tag_id is None


def test_tag_not_seen_warns_and_repeats_the_same_target():
    guide = at_calibration_target()
    events = guide.on_space(20.0, tag_seen=False)
    said = [text for kind, text in events if kind == "say"]
    assert len(said) == 1 and "13" not in said[0] and "not see" in said[0].lower()
    assert not guide.holding and guide.current.target.tag_id == 13
    assert guide.tick(30.0) == [] and len(guide.segments) == 1


def test_enter_repeats_the_current_instruction():
    guide = at_calibration_target()
    assert guide.on_enter() == [("say", guide.current.text)]


def test_space_during_a_hold_and_early_ticks_change_nothing():
    guide = at_calibration_target()
    guide.on_space(20.0, tag_seen=True)
    assert guide.on_space(20.5, tag_seen=True) == []
    assert guide.tick(22.9) == []
    guide.tick(23.0)
    assert (guide.segments[-1].start, guide.segments[-1].end) == (20.0, 23.0)


# Issue #6, DECISIONS 147-149: board changes in the solo 1-2-3 m run
from et_core.protocol import solo_protocol  # noqa: E402


def at_first_board_change():
    guide = Guide(solo_protocol())
    guide.start()
    while guide.current.board_change_m is None:
        guide.on_space(0.0, tag_seen=True)
        guide.tick(1000.0)
    return guide


def test_a_board_change_continues_straight_away_once_the_new_board_is_seen():
    guide = at_first_board_change()
    n = len(guide.segments)
    events = guide.on_space(5000.0, tag_seen=True)
    assert events == [("tick", None), ("say", guide.current.text)]
    assert guide.current.target is None and "2 m board" in guide.current.text  # the warm-up
    assert len(guide.segments) == n  # nothing recorded for the change itself


def test_a_board_change_waits_while_the_new_board_is_not_seen():
    guide = at_first_board_change()
    said = [text for kind, text in guide.on_space(5000.0, tag_seen=False) if kind == "say"]
    assert len(said) == 1 and "2 m board" in said[0] and "not see" in said[0].lower()
    assert guide.current.board_change_m == 2.0


def test_the_full_solo_run_records_warm_ups_and_targets_but_not_board_changes():
    steps = solo_protocol()
    guide = Guide(steps)
    run_through(guide)
    assert len(guide.segments) == len(steps) - 2
    assert [s.tag_id for s in guide.segments].count(None) == 3  # three warm-ups
    assert [s.step for s in guide.segments] == [i for i, s in enumerate(steps) if s.board_change_m is None]
