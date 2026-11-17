"""Issue #3 seam 2: the step machine, driven by fake key presses and a fake clock."""

import pytest

from et_real.guide import Guide
from et_real.protocol import solo_1m_protocol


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
    # warm-up pressed at 100 s, 10 s long; calibration pressed at 111 s, 5 s long
    assert (segs[0].start, segs[0].end) == (pytest.approx(100.0), pytest.approx(110.0))
    assert (segs[1].start, segs[1].end) == (pytest.approx(111.0), pytest.approx(116.0))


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
    assert guide.tick(24.9) == []
    guide.tick(25.0)
    assert (guide.segments[-1].start, guide.segments[-1].end) == (20.0, 25.0)
