"""Issue #46 (decisions 337-342): pye3d never fixed, its eyeball moved so its pupils land on EllSeg's. Seams: a known
shift put into pye3d's eyeball is taken back out (simulated, decision 342); only confident frames fit the move; the
setting has its own run name and keeps pye3d's eyeball before the move for the video."""

from dataclasses import replace

import numpy as np
import pytest

from et_core.eye_move import move_eyeballs
from et_core.gaze import GazeSettings, TrackedFrame, evaluate, track_eye
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def tracked(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM_full", order="solo_full")
    return track_eye(folder, GazeSettings(refraction=False, fixed_eyeball=False))


def _shifted(frames: list[TrackedFrame], shift) -> list[TrackedFrame]:
    out = []
    for f in frames:
        if f.eye is None:
            out.append(f)
            continue
        out.append(replace(f, eye=replace(f.eye, eye_cam=np.asarray(f.eye.eye_cam) + np.asarray(shift, float),
                                          ellseg_confidence=1.0)))
    return out


def test_a_known_shift_is_taken_back_out(tracked):
    truth = np.asarray(tracked.session.info["eye_in_eye_camera_mm"], float)
    moved = move_eyeballs(_shifted(tracked.frames, (3.0, -2.0, 15.0)), tracked.session.eye_lens.K)
    late = [f for f in moved if f.eye is not None and f.t > tracked.frames[0].t + 15.0]
    err = np.median([np.linalg.norm(np.asarray(f.eye.eye_cam) - truth) for f in late])
    assert err < 0.5
    assert all(np.linalg.norm(np.asarray(f.eye.pye3d_eye_cam) - truth - [3.0, -2.0, 15.0]) < 1.0 for f in late[:20])


def test_only_confident_frames_fit_the_move(tracked):
    frames = _shifted(tracked.frames, (0.0, 0.0, 10.0))
    unsure = [replace(f, eye=replace(f.eye, ellseg_confidence=0.5)) if f.eye is not None else f for f in frames]
    moved = move_eyeballs(unsure, tracked.session.eye_lens.K)
    kept = [f for f in moved if f.eye is not None]
    assert all(np.allclose(f.eye.eye_cam, f.eye.pye3d_eye_cam) for f in kept)  # nothing to fit from: left as pye3d's


def test_the_setting_runs_end_to_end(tracked):
    s = GazeSettings(refraction=False, pye3d_move=True)
    assert "_pye3d-moved" in s.run_name and s.image_run == GazeSettings().image_run
    tr = track_eye(tracked.session.folder, s)
    ev = evaluate(tr)
    assert np.nanmedian([r["error_known_depth_deg"] for r in ev.results if r["error_known_depth_deg"] is not None]) < 0.5
    assert {"eye_before_x", "eye_before_y", "eye_before_z"} <= set(ev.eyeball_rows[0])
