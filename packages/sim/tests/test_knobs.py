"""Issue #10 seams (Q80/Q86, DECISIONS 123): the knobs act after pye3d, in memory,
on a perfect simulated full session; each error has its predicted shape."""

import csv
import os

import numpy as np
import pytest

from et_core.gaze import GazeSettings, Knobs, evaluate, process_gaze, track_eye
from et_sim.simulator import simulate_session

SETTINGS = GazeSettings(refraction=False)  # the simulated eye has no cornea


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-11-17_120000_SIM_full")
    return folder, track_eye(folder, SETTINGS)


def by_distance(results, key):
    out = {}
    for r in results:
        if r["tag_id"] is not None and not r["is_calibration"]:
            out.setdefault(r["distance_m"], []).append(r[key])
    return out


def test_no_knobs_is_the_null_result(sim):
    _, track = sim
    ev = evaluate(track, Knobs())
    assert max(r["error_known_depth_deg"] for r in ev.results if r["tag_id"] is not None) < 0.01


def test_vertical_kappa_error_of_half_a_degree_gives_half_a_degree_at_every_target(sim):
    _, track = sim
    ev = evaluate(track, Knobs(kappa_error_deg=(0.0, 0.5)))
    for r in ev.results:
        if r["tag_id"] is not None:
            assert r["error_at_eye_deg"] == pytest.approx(0.5, abs=0.05), r


def test_horizontal_kappa_error_is_half_a_degree_times_cos_elevation_at_every_distance(sim):
    """Kappa is in Fick angles (DECISIONS 100): a horizontal error turns the gaze about
    the vertical axis, which moves it by 0.5° × cos(elevation) (findings F15)."""
    folder, track = sim
    ev = evaluate(track, Knobs(kappa_error_deg=(0.5, 0.0)))
    s = track.session
    tilt = np.radians(s.rig.scene_camera_tilt_deg)  # scene camera frame -> level: rotate by its tilt
    with open(folder / "truth.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["looking_at_tag"]]
    for r in ev.results:
        if r["tag_id"] is None:
            continue
        sight = next(np.array([float(t[f"sight_{a}"]) for a in "xyz"]) for t in rows
                     if int(t["looking_at_tag"]) == r["tag_id"])
        up = -sight[1] * np.cos(tilt) + sight[2] * np.sin(tilt)  # scene y is down
        v = np.arcsin(up / np.linalg.norm(sight))
        expected = np.degrees(np.arccos(np.cos(v) ** 2 * np.cos(np.radians(0.5)) + np.sin(v) ** 2))
        assert r["error_at_eye_deg"] == pytest.approx(expected, abs=0.005), r
        assert 0.43 < r["error_at_eye_deg"] <= 0.5


def test_eyeball_error_after_the_kappa_fit_shrinks_with_distance_as_offset_over_distance(sim):
    folder, track = sim
    ev = evaluate(track, Knobs(eyeball_offset_mm=(2.0, 0.0, 0.0), eyeball_offset_before_kappa=False))
    # hand-worked: a 2 mm sideways shift of a ray's start, seen over the true eye-to-target distance
    with open(folder / "truth.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["looking_at_tag"]]
    eye = np.array([float(rows[0][f"eye_{a}"]) for a in "xyz"])
    target = {int(r["looking_at_tag"]): np.array([float(r[f"target_{a}"]) for a in "xyz"]) for r in rows}
    for r in ev.results:
        if r["tag_id"] is None:
            continue
        expected = np.degrees(np.arctan(2.0 / np.linalg.norm(target[r["tag_id"]] - eye)))
        assert r["error_at_eye_deg"] == pytest.approx(expected, rel=0.10), r
    med = {d: np.median(v) for d, v in by_distance(ev.results, "error_at_eye_deg").items()}
    assert med[0.5] > med[1.0] > med[2.0] > med[3.0]


def test_eyeball_error_before_the_kappa_fit_is_hidden_at_1m_and_grows_away_from_it(sim):
    _, track = sim
    ev = evaluate(track, Knobs(eyeball_offset_mm=(2.0, 0.0, 0.0), eyeball_offset_before_kappa=True))
    err = by_distance(ev.results, "error_known_depth_deg")
    assert max(err[1.0]) < 0.05
    assert np.median(err[0.5]) > np.median(err[2.0])
    assert np.median(err[3.0]) > np.median(err[2.0])


def test_knobs_write_nothing_and_knob_runs_get_their_own_folder(sim):
    folder, track = sim
    before = {p: p.stat().st_mtime_ns for p in folder.rglob("*")}
    evaluate(track, Knobs(kappa_error_deg=(1.0, 0.0), scene_camera_offset_mm=(0.0, 5.0, 0.0)))
    assert {p: p.stat().st_mtime_ns for p in folder.rglob("*")} == before

    null_run = process_gaze(folder, SETTINGS).folder
    knob_run = process_gaze(folder, GazeSettings(refraction=False, knobs=Knobs(kappa_error_deg=(0.5, 0.0)))).folder
    assert knob_run != null_run and knob_run.parent == null_run.parent
    assert (knob_run / "results.csv").exists() and (null_run / "results.csv").exists()
    assert os.listdir(knob_run)


def test_warm_up_patterns(tmp_path):
    """Issue #45 (decision 319): the warm-up's gaze pattern can be chosen; fixations on a few points, not random."""
    import csv
    from et_sim.simulator import WARM_UP_PATTERNS, simulate_session
    assert {"random", "corners", "corners + centre", "corners + eye camera", "wide sweep"} <= set(WARM_UP_PATTERNS)
    spreads = {}
    for p in ("corners", "wide sweep"):
        f = simulate_session(tmp_path / p.replace(" ", "") / "2026-01-01_000001_SIM_full", order="solo_full", warm_up=p)
        rows = [r for r in csv.DictReader(open(f / "truth.csv")) if r["looking_at_tag"] == ""]
        xs = [float(r["sight_x"]) for r in rows[:200]]
        spreads[p] = max(xs) - min(xs)
    assert spreads["wide sweep"] > spreads["corners"]


def test_an_eye_camera_tilt_error_moves_the_gaze_and_has_a_name(sim):
    """#50 (decision 372): the rig sweep needs the eye camera's tilt as a knob, like the scene camera's."""
    from et_core.gaze import parse_knobs
    _, track = sim
    k = parse_knobs(["eyetilt=2"])
    assert k.eye_camera_tilt_error_deg == 2.0 and "_knob-eyetilt2" in k.name and not k.is_off
    errs = by_distance(evaluate(track, k).results, "error_known_depth_deg")
    assert np.median(errs[2.0]) > 0.05  # a 2° tilt error is not absorbed everywhere by kappa
