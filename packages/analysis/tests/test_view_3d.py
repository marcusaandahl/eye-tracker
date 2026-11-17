"""Issue #11 seam 1 (DECISIONS 117, 119): the 3D view of a processed simulated session
contains the eye, both cameras, all 36 targets and one gaze ray per target.
What it looks like is checked by eye."""

from collections import Counter

import numpy as np

from et_analysis.view_3d import build_3d_view, save_3d_view
from et_core.gaze import GazeSettings, process_gaze
from et_sim.simulator import simulate_session


def test_3d_view_has_the_eye_both_cameras_36_targets_and_a_gaze_ray_each(tmp_path):
    folder = simulate_session(tmp_path / "2026-11-17_120000_SIM_full")
    run = process_gaze(folder, GazeSettings(refraction=False)).folder

    fig = build_3d_view(folder, run)

    kinds = Counter(t.name.split(" ")[0] for t in fig.data if t.name)
    assert kinds["eyeball"] == 1
    assert {t.name for t in fig.data if t.name and t.name.endswith("camera")} == {"eye camera", "scene camera"}
    targets = {t.name for t in fig.data if t.name and t.name.startswith("target ")}
    assert targets == {f"target {i}" for i in range(36)}
    rays = {t.name for t in fig.data if t.name and t.name.startswith("gaze ")}
    assert rays == {f"gaze {i}" for i in range(36)}

    page = save_3d_view(fig, tmp_path / "figures" / folder.name)
    assert page.name == "3d_view.html" and page.stat().st_size > 10_000


def test_without_truth_a_real_session_uses_what_processing_measured(tmp_path):
    """Q76: a real session has no truth.csv; the eye comes from pye3d (eyeball.csv)."""
    folder = simulate_session(tmp_path / "2026-11-17_120000_SIM_solo1m", order="solo_1m")
    run = process_gaze(folder, GazeSettings(refraction=False)).folder
    true_eye = [t for t in build_3d_view(folder, run).data if t.name == "eyeball"][0]
    (folder / "truth.csv").unlink()

    fig = build_3d_view(folder, run)

    assert {t.name for t in fig.data if t.name and t.name.startswith("target ")} == {f"target {i}" for i in range(9, 18)}
    assert {t.name for t in fig.data if t.name and t.name.startswith("gaze ")} == {f"gaze {i}" for i in range(9, 18)}
    measured_eye = [t for t in fig.data if t.name == "eyeball"][0]
    for axis in "xyz":  # null session: pye3d's eye is the true eye
        assert abs(np.mean(getattr(measured_eye, axis)) - np.mean(getattr(true_eye, axis))) < 0.01
