"""Issue #23 (E5, DECISIONS 199): a fresh pye3d at each board's warm-up, with or without
fixing the eyeball after each board's warm-up. Seams: the model really starts over (its
first frames on a new board are not warmed up), a perfect eye still comes out at ≈ 0°,
and the run name says so."""

import pytest

from et_core.gaze import GazeSettings, evaluate, track_eye
from et_core.session import load_session
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    return simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full")


@pytest.mark.parametrize("fixed", [True, False])
def test_a_new_model_starts_at_each_later_warm_up(session, fixed):
    track = track_eye(session, GazeSettings(refraction=False, fresh_per_board=True, fixed_eyeball=fixed))
    warm_ups = [g for g in load_session(session).segments if g.tag_id is None]
    for w in warm_ups[1:]:
        first = next(f for f in track.frames if f.t >= w.start and f.eye is not None)
        assert not first.eye.warmed_up  # a fresh model has not had its warm-up yet
        last = [f for f in track.frames if f.t < w.end and f.eye is not None][-1]
        assert last.eye.warmed_up


def test_without_fresh_per_board_the_model_stays_warm(session):
    track = track_eye(session, GazeSettings(refraction=False))
    w = [g for g in load_session(session).segments if g.tag_id is None][1]
    assert next(f for f in track.frames if f.t >= w.start and f.eye is not None).eye.warmed_up


@pytest.mark.parametrize("fixed", [True, False])
def test_a_perfect_eye_still_comes_out_at_0_deg(session, fixed):
    ev = evaluate(track_eye(session, GazeSettings(refraction=False, fresh_per_board=True, fixed_eyeball=fixed)))
    errors = [r["error_known_depth_deg"] for r in ev.results if r["tag_id"] is not None]
    assert max(errors) < 0.1


def test_run_name():
    assert GazeSettings(fresh_per_board=True).run_name.endswith("_fresh-per-board")
    assert GazeSettings(fresh_per_board=True, fixed_eyeball=False).run_name.endswith("_fixed-off_fresh-per-board")
    assert "fresh" not in GazeSettings().run_name
