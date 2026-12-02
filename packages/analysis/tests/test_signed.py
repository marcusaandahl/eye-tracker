"""Issue #40 (DECISION 222): the shared signed-error definition. + horizontal = right of the
target (subject's view = the scene camera's image right), + vertical = below; angles seen
from the scene camera; median per target after settling."""

import numpy as np
import pytest

from et_analysis import experiments as ex
from et_sim.people import simulate_people


def test_signed_angles_right_and_below_are_positive():
    target = np.array([[0.0, 0.0, 1000.0]])
    right_below = np.array([[np.tan(np.radians(2.0)) * 1000.0, np.tan(np.radians(3.0)) * 1000.0, 1000.0]])
    h, v = ex.signed_angles(right_below, target)
    assert h[0] == pytest.approx(2.0, abs=1e-6) and v[0] == pytest.approx(3.0, abs=1e-6)
    h, v = ex.signed_angles(-right_below * [1, 1, -1], target)  # left and above (same depth)
    assert h[0] == pytest.approx(-2.0, abs=1e-6) and v[0] == pytest.approx(-3.0, abs=1e-6)


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    return ex.SessionData.load(simulate_people(root, n=1)[0], ex.Participants({}))


def test_a_perfect_eye_has_no_signed_error(session):
    per_target = ex.target_signed(session)
    assert len(per_target) == 28
    assert max(abs(x) for hv in per_target.values() for x in hv) < 0.1
    boards = ex.board_signed(session)
    assert set(boards) == {1.0, 2.0, 3.0} and max(abs(x) for hv in boards.values() for x in hv) < 0.1


def test_assume_1m_shows_parallax_below_and_none_sideways(session):
    boards = ex.board_signed(session, which="assume1m")
    assert boards[3.0][1] > 1.0  # the scene camera sits above the eye: the gaze point at 1 m is seen low
    assert abs(boards[3.0][0]) < 0.5 * boards[3.0][1]
