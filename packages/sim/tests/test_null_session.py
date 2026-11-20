"""Issue #9 seams (DECISIONS 112): a simulated full session with nothing switched on,
processed by the same gaze stage as a real session, gives ≈ 0° at every target
(the end-to-end null test), and pye3d finds the true eyeball centre."""

import csv

import numpy as np
import pytest

from et_core.gaze import GazeSettings, process_gaze
from et_sim.simulator import simulate_session

KAPPA = (5.0, 1.5)
# PRD 02 / DECISIONS 44: calibration target (centre of the 1 m board), then the 1 m,
# 0.5 m, 2 m and 3 m grids; tag ID = distance number × 9 + grid position
ORDER = [13, *range(9, 18), *range(0, 9), *range(18, 27), *range(27, 36)]


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sim") / "2026-11-17_120000_SIM_full"
    simulate_session(folder, kappa_deg=KAPPA)
    return folder, process_gaze(folder, GazeSettings(refraction=False))  # v1 has no cornea


def test_every_one_of_the_36_targets_comes_out_within_0_1_deg(full):
    _, result = full
    targets = [r for r in result.results if r["tag_id"] is not None]
    assert [r["tag_id"] for r in targets] == ORDER
    for r in targets:
        assert r["error_known_depth_deg"] < 0.1, r
        assert r["error_at_eye_deg"] < 0.1, r
        assert r["frames_used"] > 60, r  # 3 s holds at 30 fps, less the settling time (DECISIONS 142)


def test_kappa_is_recovered(full):
    _, result = full
    assert result.kappa.horizontal_deg == pytest.approx(KAPPA[0], abs=0.05)
    assert result.kappa.vertical_deg == pytest.approx(KAPPA[1], abs=0.05)


def test_pye3d_eyeball_centre_matches_the_truth_within_0_5_mm(full):
    folder, result = full
    with open(folder / "truth.csv", newline="") as f:
        truth = {int(r["frame"]): np.array([float(r[f"eye_{a}"]) for a in "xyz"]) for r in csv.DictReader(f)}
    with open(result.folder / "gaze.csv", newline="") as f:
        gaze = list(csv.DictReader(f))
    assert len(gaze) > 1000
    off = [np.linalg.norm(np.array([float(g[f"eye_{a}"]) for a in "xyz"]) - truth[int(g["frame"])]) for g in gaze]
    assert max(off) < 0.5
