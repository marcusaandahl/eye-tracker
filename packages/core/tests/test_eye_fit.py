"""Issue #46 (decisions 343-345): pye3d's model fitted to EllSeg's whole ellipses. Seams: on a perfect simulated eye
whose pye3d result is spoilt (eyeball shifted, gaze turned), the fit finds the true eyeball and pupil size again; the
setting runs end to end from pye3d free and fixed."""

from dataclasses import replace

import numpy as np
import pytest

from et_core.eye_fit import fit_ellipses
from et_core.gaze import GazeSettings, evaluate, track_eye
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def tracked(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM_full", order="solo_full")
    return track_eye(folder, GazeSettings(refraction=False))


def test_a_spoilt_pye3d_result_is_fitted_back(tracked):
    truth = np.asarray(tracked.session.info["eye_in_eye_camera_mm"], float)
    rng = np.random.default_rng(0)
    spoilt = []
    for f in tracked.frames:
        if f.eye is None:
            spoilt.append(f)
            continue
        g = np.asarray(f.eye.optical_cam) + rng.normal(0, 0.05, 3)
        spoilt.append(replace(f, eye=replace(f.eye, eye_cam=np.asarray(f.eye.eye_cam) + [4.0, -3.0, 20.0],
                                             optical_cam=g / np.linalg.norm(g), pupil_radius_mm=0.7,
                                             ellseg_confidence=1.0)))
    fitted = fit_ellipses(spoilt, tracked.session.segments, tracked.session.eye_lens.K)
    eyes = [f.eye for f in fitted if f.eye is not None]
    err = np.median([np.linalg.norm(np.asarray(e.eye_cam) - truth) for e in eyes])
    assert err < 0.5
    assert np.median([e.pupil_radius_mm for e in eyes]) == pytest.approx(2.0, abs=0.1)  # the simulator's pupil
    assert all(e.pye3d_eye_cam is not None for e in eyes)


@pytest.mark.parametrize("start", ["free", "fixed"])
def test_the_setting_runs_end_to_end(tracked, start):
    s = GazeSettings(refraction=False, pye3d_fit=start)
    assert f"_pye3d-fit-{start}" in s.run_name
    ev = evaluate(track_eye(tracked.session.folder, s))
    errs = [r["error_known_depth_deg"] for r in ev.results if r["error_known_depth_deg"] is not None]
    assert np.nanmedian(errs) < 0.5
    assert {"pupil_before_x", "gaze_before_x", "pupil_before_radius_mm"} <= set(ev.eyeball_rows[0])


def test_one_eyeball_per_session_and_the_perfect_per_frame_fit(tracked):
    """Decision 347: (a) one eyeball for the whole session; (p) every frame's ellipse matched to a negligible error,
    the eyeball free per frame, the pupil size from (a)."""
    truth = np.asarray(tracked.session.info["eye_in_eye_camera_mm"], float)
    frames = [replace(f, eye=replace(f.eye, ellseg_confidence=1.0)) if f.eye is not None else f for f in tracked.frames]
    session = fit_ellipses(frames, tracked.session.segments, tracked.session.eye_lens.K, scope="session")
    eyes = [f.eye for f in session if f.eye is not None]
    assert len({tuple(np.round(e.eye_cam, 6)) for e in eyes}) == 1  # one eyeball
    assert np.linalg.norm(np.asarray(eyes[0].eye_cam) - truth) < 0.5
    perfect = fit_ellipses(frames, tracked.session.segments, tracked.session.eye_lens.K, scope="session", per_frame=True)
    pe = [f.eye for f in perfect if f.eye is not None]
    assert np.median([e.fit_residual_px for e in pe]) < 0.01  # perfectly aligned
    assert np.median([np.linalg.norm(np.asarray(e.eye_cam) - truth) for e in pe]) < 0.5  # a perfect eye stays put


def test_the_eyeball_follows_small_head_movements(tmp_path):
    """Decision 349: with the head drifting ~1-2 mm over a session and realistic ellipse noise (SIZES), the
    following eyeball stays at least as close to the true one as one fixed eyeball."""
    import csv
    from et_core.rig_geometry import RigGeometry
    f = simulate_session(tmp_path / "2026-01-01_000001_SIM_full", order="solo_full", head_drift_mm_per_s=0.05, seed=1)
    tr = track_eye(f, GazeSettings(refraction=False, ellipse_noise=(0.61, 0.47, 2.95), seed=1))
    geo = RigGeometry.from_rig(tr.session.rig)
    truth = {round(float(r["t"]), 6): np.array([float(r["eye_x"]), float(r["eye_y"]), float(r["eye_z"])])
             for r in csv.DictReader(open(f / "truth.csv"))}
    frames = [replace(x, eye=replace(x.eye, ellseg_confidence=1.0)) if x.eye is not None else x for x in tr.frames]

    def err(out):
        return np.median([np.linalg.norm(geo.eye_to_scene(x.eye.eye_cam) - truth[round(x.t, 6)])
                          for x in out if x.eye is not None and round(x.t, 6) in truth])
    rigid = err(fit_ellipses(frames, tr.session.segments, tr.session.eye_lens.K, scope="session"))
    follow = err(fit_ellipses(frames, tr.session.segments, tr.session.eye_lens.K, scope="session", follow=10.0))
    assert follow <= rigid + 0.05 and follow < 1.5
