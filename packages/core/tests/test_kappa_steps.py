"""Issue #29 (DECISIONS 229-230): kappa fitted on chosen targets, the median per target then over
targets. Seams: the default (the calibration target) is unchanged; any choice of targets on a
perfect eye with a known kappa gives it back; an unusable choice is refused."""

import pytest

from et_core.gaze import GazeSettings, evaluate, track_eye
from et_sim.simulator import simulate_session

KAPPA = (4.0, -1.5)


@pytest.fixture(scope="module")
def track(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM_full", order="solo_full",
                              kappa_deg=KAPPA)
    return track_eye(folder, GazeSettings(refraction=False))


def test_default_is_the_calibration_target(track):
    cal = next(g.step for g in track.session.segments if g.is_calibration)
    a, b = evaluate(track), evaluate(track, kappa_steps=[cal])
    assert (a.kappa.horizontal_deg, a.kappa.vertical_deg) == (b.kappa.horizontal_deg, b.kappa.vertical_deg)
    assert a.cal_frames == b.cal_frames > 0


@pytest.mark.parametrize("n", [1, 3, 9, 26])
def test_any_targets_give_back_the_true_kappa(track, n):
    grid = [g.step for g in track.session.segments if g.tag_id is not None and not g.is_calibration]
    ev = evaluate(track, kappa_steps=grid[:n])
    assert ev.kappa.horizontal_deg == pytest.approx(KAPPA[0], abs=0.05)
    assert ev.kappa.vertical_deg == pytest.approx(KAPPA[1], abs=0.05)


def test_no_usable_target_is_refused(track):
    with pytest.raises(SystemExit):
        evaluate(track, kappa_steps=[])


def test_kappa_window_picks_frames_by_time_since_the_step_started(track):
    full = evaluate(track)
    late = evaluate(track, kappa_window=(2.0, 3.0))
    assert late.cal_frames < full.cal_frames  # fewer frames in a 1 s window than in 0.5-3 s
    assert late.kappa.vertical_deg == pytest.approx(KAPPA[1], abs=0.05)  # a perfect eye: the same kappa
    assert evaluate(track, kappa_window=(0.5, float("inf"))).kappa == full.kappa  # the default window
