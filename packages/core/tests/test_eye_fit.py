"""Issue #46 (decisions 343-345): pye3d's model fitted to EllSeg's whole ellipses. Seams: on a perfect simulated eye
whose pye3d result is spoilt (eyeball shifted, gaze turned), the fit finds the true eyeball and pupil size again; the
setting runs end to end from pye3d free and fixed."""

from dataclasses import replace

import numpy as np
import pytest

from et_core.eye_fit import fit_ellipses
from et_core.gaze import GazeSettings, TrackedFrame, evaluate, track_eye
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


def test_a_changing_pupil_with_the_iris_keeps_the_eyeball_still(tmp_path):
    """Decision 358: the pupil swings between 1.2 and 3 mm radius; with one pupil size per session the exact per-frame
    eyeball wanders; with each frame's size from the iris it stays within 0.5 mm of the true one."""
    f = simulate_session(tmp_path / "2026-01-01_000001_SIM_full", order="solo_full", pupil_radius_range_mm=(1.2, 3.0))
    tr = track_eye(f, GazeSettings(refraction=False))
    truth = np.asarray(tr.session.info["eye_in_eye_camera_mm"], float)
    frames = [replace(x, eye=replace(x.eye, ellseg_confidence=1.0)) if x.eye is not None else x for x in tr.frames]
    assert all(np.isfinite(x.eye.iris_major_px) for x in frames if x.eye is not None)

    def err(**kw):
        out = fit_ellipses(frames, tr.session.segments, tr.session.eye_lens.K, scope="session", per_frame=True, **kw)
        return np.median([np.linalg.norm(np.asarray(x.eye.eye_cam) - truth) for x in out if x.eye is not None])
    fixed_size, from_iris = err(), err(iris_size=True)
    assert from_iris < 0.5
    assert fixed_size > 2 * from_iris


def test_the_cornea_turn_is_pye3ds_inside_its_range_and_follows_the_eye_off_axis():
    """Decision 366: pye3d's gaze correction, evaluated with the eye on the camera's axis at 49 mm."""
    from pye3d.refraction import Refractionizer
    from et_core.eye_fit import cornea_gaze

    t = np.radians(30)
    g = np.array([np.sin(t), 0.0, -np.cos(t)])
    E = np.array([0.0, 0.0, 49.0])
    theirs = Refractionizer().correct_pupil_circle(np.array([[*E, *g, 1.2]]))[0][:3]
    assert np.allclose(cornea_gaze(E, g, 1.2), theirs / np.linalg.norm(theirs), atol=1e-6)
    assert np.allclose(cornea_gaze(np.array([0.0, 0.0, 95.0]), g), cornea_gaze(E, g), atol=1e-6)  # depth-free
    # the same eye seen 25° off the camera's axis: the same turn, relative to the line to the camera
    a = np.radians(25)
    Rot = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    off = cornea_gaze(Rot @ (E * 2), Rot @ g)
    assert np.allclose(off, Rot @ cornea_gaze(E, g), atol=1e-6)
    straight = -E / np.linalg.norm(E)  # looking straight into the camera: no turn
    assert np.degrees(np.arccos(np.clip(cornea_gaze(E, straight) @ straight, -1, 1))) < 0.2


def test_the_eyeball_and_the_gaze_can_come_from_different_models():
    """Decision 370 (#50): our fit's eyeball with pye3d's gaze, and pye3d's eyeball with our fit's gaze."""
    from et_core.eye_fit import mix_models
    from et_core.gaze import EyeSample

    from et_core.ellipse import Ellipse
    e = EyeSample(True, np.array([1.0, 2.0, 95.0]), np.array([0.0, 0.1, -1.0]), Ellipse((0.0, 0.0), 10.0, 8.0, 0.0))
    e = replace(e, pye3d_eye_cam=np.array([0.0, 0.0, 32.0]), pye3d_optical_cam=np.array([0.2, 0.0, -1.0]))
    f = TrackedFrame(0, 0.0, None, e)
    ours_eye = mix_models([f], "pye3d-gaze")[0].eye
    assert np.allclose(ours_eye.eye_cam, [1.0, 2.0, 95.0]) and np.allclose(ours_eye.optical_cam, [0.2, 0.0, -1.0])
    theirs_eye = mix_models([f], "pye3d-eye")[0].eye
    assert np.allclose(theirs_eye.eye_cam, [0.0, 0.0, 32.0]) and np.allclose(theirs_eye.optical_cam, [0.0, 0.1, -1.0])
    assert "_mix-pye3d-gaze" in GazeSettings(pye3d_fit="follow", fit_mix="pye3d-gaze").run_name


@pytest.mark.parametrize("mode", ["shape", "place"])
def test_pye3d_on_our_eyeball_reproduces_the_true_gaze(tmp_path, mode):
    """Decisions 391, 394 (#52): pye3d's eyeball set to our green eyeball on every frame; pye3d computes the gaze
    itself, from the ellipse's shape or from the pupil's place; on a perfect eye the result is exact."""
    f = simulate_session(tmp_path / "2026-01-01_000001_SIM_full", order="solo_full")
    s = GazeSettings(refraction=False, pye3d_fit="follow", pupil_from_iris=True, pye3d_on_ours=mode)
    assert f"_pye3d-on-ours-{mode}" in s.run_name
    tr = track_eye(f, s)
    kept = [x for x in tr.frames if x.eye is not None and x.eye.warmed_up]
    assert all(np.allclose(x.eye.pye3d_eye_cam, x.eye.eye_cam) for x in kept)  # pye3d used our eyeball
    ev = evaluate(tr)
    errs = [r["error_known_depth_deg"] for r in ev.results if r["tag_id"] is not None and r["error_known_depth_deg"] is not None]
    assert np.nanmedian(errs) < 0.5


@pytest.mark.parametrize("tilt", ["boards", "previous"])
def test_a_planted_flip_is_undone_by_the_tilt_rule(tmp_path, monkeypatch, tilt):
    """Decision 396 (#52): pye3d's choice between the pupil's two tilts forced to the wrong one on every frame after
    the warm-up; choosing towards the boards puts the gaze back (on a perfect eye: near zero error). 'previous'
    alone cannot recover a flip that is there from the start, so it is checked as boards-then-previous."""
    import et_core.eye_model as em
    f = simulate_session(tmp_path / "2026-01-01_000001_SIM_full", order="solo_full")
    base = dict(refraction=False, pye3d_fit="follow", pupil_from_iris=True, pye3d_on_ours="shape")
    right = track_eye(f, GazeSettings(**base, pye3d_tilt="pye3d"))
    own = em.pye3d_choice
    monkeypatch.setattr(em, "pye3d_choice", lambda model, pair: 1 - own(model, pair))  # always the other one
    flipped = track_eye(f, GazeSettings(**base, pye3d_tilt="pye3d"))
    cured = track_eye(f, GazeSettings(**base, pye3d_tilt="boards" if tilt == "boards" else "boards+previous"))
    med = lambda tr: np.nanmedian([r["error_known_depth_deg"] for r in evaluate(tr).results
                                   if r["tag_id"] is not None and r["error_known_depth_deg"] is not None])
    assert med(right) < 0.5 and med(flipped) > 5.0 and med(cured) < 0.5


def test_a_step_into_a_degenerate_ellipse_is_rejected_not_a_crash():
    """#39 overnight run (E4, final pipeline, a simple detector's ellipses): a trial step whose projected
    ellipse is singular counts as a worse step; the fit carries on from where it was."""
    import numpy as np
    from et_core.eye_fit import _lm

    def f(x):
        if x[0] > 0.5:
            raise np.linalg.LinAlgError("Singular matrix")
        return np.array([x[0] - 2.0, x[1] - 1.0])

    x = _lm(f, np.zeros(2), iters=30)
    cost = lambda p: float(f(p) @ f(p))  # noqa: E731
    assert np.all(np.isfinite(x)) and x[0] <= 0.5 and cost(x) < cost(np.zeros(2))


def test_a_pupil_circle_seen_edge_on_gives_a_huge_miss_not_a_crash():
    """#39 overnight run (S02 16:13, blob detector, final pipeline): a circle whose plane passes through the
    camera projects to a line; every fit must see a very bad but finite residual there."""
    import numpy as np
    from et_core.ellipse import Ellipse
    from et_core.eye_fit import PYE3D_SPHERE_MM, ellipse_params_residual, projected_ellipse
    K = np.array([[600.0, 0, 320], [0, 600.0, 240], [0, 0, 1]])
    g = np.array([1.0, 0.0, 0.0])
    E = np.array([0.0, 0.0, 50.0]) - PYE3D_SPHERE_MM * g  # the circle's centre at (0, 0, 50), its plane x = 0
    assert all(np.isfinite(projected_ellipse(E, g, 2.0, K)))
    res = ellipse_params_residual(E, g, 2.0, K, Ellipse((320.0, 240.0), 40.0, 30.0, 0.0))
    assert np.all(np.isfinite(res)) and np.abs(res).max() > 1e4
