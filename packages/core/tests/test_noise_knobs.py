"""Issue #25 (DECISIONS 207-209): ellipse noise (before pye3d) and target position error
(after pye3d). Seams: a known spread comes back, zero equals off, the same seed gives the
same draws, and the command-line specs parse."""

import numpy as np
import pytest

from et_core.gaze import GazeSettings, Knobs, evaluate, parse_knobs, split_ellipse_noise, track_eye
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    return simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full")


def _centres(track):
    return np.array([f.eye.ellipse.center for f in track.frames if f.eye is not None])


def test_ellipse_noise_has_the_spread_asked_for(session):
    clean = track_eye(session, GazeSettings(refraction=False))
    noisy = track_eye(session, GazeSettings(refraction=False, ellipse_noise=(1.0, 0.0, 0.0)))
    d = _centres(noisy) - _centres(clean)
    assert d.std(axis=0) == pytest.approx([1.0, 1.0], rel=0.1)
    assert abs(d.mean()) < 0.1


def test_zero_noise_is_the_same_as_none(session):
    a = GazeSettings(refraction=False)
    b = GazeSettings(refraction=False, ellipse_noise=(0.0, 0.0, 0.0), seed=3)
    assert np.array_equal(_centres(track_eye(session, a)), _centres(track_eye(session, b)))
    assert a.run_name == GazeSettings(refraction=False, ellipse_noise=(0.0, 0.0, 0.0)).run_name


def test_same_seed_same_noise_other_seed_other_noise(session):
    def c(seed):
        return _centres(track_eye(session, GazeSettings(refraction=False, ellipse_noise=(0.5, 0.5, 2.0), seed=seed)))
    assert np.array_equal(c(1), c(1)) and not np.array_equal(c(1), c(2))
    assert "noise-ellipse0.5,0.5,2_seed1" in GazeSettings(ellipse_noise=(0.5, 0.5, 2.0), seed=1).run_name


def test_target_offset_and_depth_noise(session):
    track = track_eye(session, GazeSettings(refraction=False))
    base = evaluate(track)
    assert max(r["error_known_depth_deg"] for r in base.results if r["tag_id"] is not None) < 0.1
    moved = evaluate(track, Knobs(target_offset_mm=(0.0, 0.0, 0.0), target_noise_sd_mm=0.0))
    assert [r["target_z"] for r in moved.results] == [r["target_z"] for r in base.results]

    offset = evaluate(track, Knobs(target_offset_mm=(0.0, 50.0, 0.0)))  # every target measured 5 cm too low
    dz = [(m["target_y"] or 0) - (b["target_y"] or 0) for m, b in zip(offset.results, base.results) if b["tag_id"]]
    assert dz == pytest.approx([50.0] * len(dz))
    assert np.median([r["error_known_depth_deg"] for r in offset.results if r["tag_id"] is not None]) > 0.5

    def depths(seed):
        ev = evaluate(track, Knobs(target_noise_sd_mm=10.0, seed=seed))
        return np.array([np.linalg.norm([r["target_x"], r["target_y"], r["target_z"]]) for r in ev.results
                         if r["tag_id"] is not None])
    base_d = np.array([np.linalg.norm([r["target_x"], r["target_y"], r["target_z"]]) for r in base.results
                       if r["tag_id"] is not None])
    assert 5.0 < (depths(0) - base_d).std() < 15.0  # 28 targets: about the SD asked for
    assert np.array_equal(depths(4), depths(4)) and not np.array_equal(depths(4), depths(5))


def test_specs_parse():
    specs, noise = split_ellipse_noise(["kappa=0.5,0", "ellipse=1,0.5,3", "target=0,5,0", "targetnoise=8"])
    assert noise == (1.0, 0.5, 3.0) and specs == ["kappa=0.5,0", "target=0,5,0", "targetnoise=8"]
    k = parse_knobs(specs, seed=2)
    assert k.target_offset_mm == (0.0, 5.0, 0.0) and k.target_noise_sd_mm == 8.0 and k.seed == 2
    assert "_knob-target0,5,0" in k.name and "_knob-targetnoise8" in k.name
