"""Issue #45 (decisions 307, 309-310): why pye3d's eyeball does not match the pupil. Seams: every variant runs on a
session and reports the miss (warm-up and after), the miss from pye3d's own pupil circle, the eyeball distance and
model confidence; the verdict needs < 10 px in the warm-up in ≥ 5 of 7 runs; smoothing; the warm-up spread."""

import numpy as np
import pytest

from et_analysis import pye3d_check as pc
from et_core.ellipse import Ellipse
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                            subject="SIM1")


def test_every_variant_reports_the_measures(folder):
    own = [v for v in pc.VARIANTS if v.image_run is None and v.frames_like is None]  # no Hough run in the simulation
    rows = pc.measure_session(folder, own)
    assert {r["variant"] for r in rows} == {v.name for v in own}
    for r in rows:
        for k in ("miss_warmup_px", "miss_after_px", "own_circle_miss_warmup_px", "eyeball_distance_mm",
                  "model_confidence", "warmup_spread_x_px", "warmup_spread_y_px"):
            assert np.isfinite(r[k]), (r["variant"], k)


def test_the_verdict():
    def rows(misses):
        return [{"variant": "x", "session": f"s{i}", "miss_warmup_px": m} for i, m in enumerate(misses)]
    assert pc.verdict(rows([5, 6, 7, 8, 9, 40, 50]))["x"] is True
    assert pc.verdict(rows([5, 6, 7, 8, 40, 50, 60]))["x"] is False


def test_smoothing_is_a_running_median_of_the_ellipse():
    es = [Ellipse((float(i), 0.0), 20.0, 10.0, 30.0) for i in range(5)]
    es[2] = Ellipse((100.0, 0.0), 20.0, 10.0, 30.0)  # one outlier
    out = pc.smooth(es, window=3)
    assert out[2].center[0] == pytest.approx(3.0)  # the median of 1, 100, 3
    assert out[0].center[0] == pytest.approx(0.5)  # the window shrinks at the ends: median of 0, 1


def test_first_board_fit_and_its_hough_twin_exist():
    names = {v.name: v for v in pc.VARIANTS}
    assert names["first board as warm-up"].fit_first_board and names["first board as warm-up"].image_run is None
    assert names["first board + Hough"].image_run == "images_undistort-on_detector-hough"


def test_first_board_fit_runs(folder):
    rows = pc.measure_session(folder, [v for v in pc.VARIANTS if v.name == "first board as warm-up"])
    assert len(rows) == 1 and np.isfinite(rows[0]["miss_warmup_px"])


def test_shape_comparison_on_the_same_frames(folder):
    import shutil
    base = folder / "processed" / "images_undistort-on"
    other = folder / "processed" / "images_undistort-on_detector-hough"
    if not other.exists():
        shutil.copytree(base, other)
    r = pc.compare_shapes(folder)
    assert r["frames"] > 0
    assert r["centre_px"] == pytest.approx(0.0) and r["axis_ratio_diff"] == pytest.approx(0.0)
    assert r["angle_diff_deg"] == pytest.approx(0.0)


def test_focal_and_same_frame_variants_exist():
    names = {v.name: v for v in pc.VARIANTS}
    assert {names[f"focal × {s:g}"].focal_scale for s in (0.8, 0.9, 1.1, 1.2)} == {0.8, 0.9, 1.1, 1.2}
    assert names["EllSeg on Hough's frames"].frames_like == "images_undistort-on_detector-hough"


def test_a_scaled_focal_length_still_runs(folder):
    rows = pc.measure_session(folder, [v for v in pc.VARIANTS if v.name == "focal × 1.1"])
    assert len(rows) == 1 and np.isfinite(rows[0]["miss_warmup_px"])


def test_shape_variation_in_the_warm_up(folder):
    r = pc.shape_variation(folder)
    assert r["frames"] > 0 and 0 < r["axis_ratio_p5"] <= r["axis_ratio_p95"] <= 1
    assert r["angle_sd_deg"] >= 0


def test_noise_and_the_true_eyeball_error(folder):
    rows = pc.measure_session(folder, [pc.Variant("noisy", refraction=False, noise=(0.6, 0.5, 3.0), seed=1)])
    assert len(rows) == 1 and np.isfinite(rows[0]["eyeball_error_mm"])
    clean = pc.measure_session(folder, [pc.Variant("clean", refraction=False)])[0]
    assert clean["eyeball_error_mm"] < 0.5  # a perfect session: pye3d finds the true eyeball


def test_fair_score_uses_the_same_frames_for_every_variant(folder):
    common = pc.common_warmup_times(folder, other="images_undistort-on")  # stand-in: the run with itself
    a = pc.fair_miss(folder, pc.Variant("today", refraction=False), common)
    b = pc.fair_miss(folder, pc.Variant("smoothed", refraction=False, smooth=5), common)
    assert np.isfinite(a) and np.isfinite(b)


def test_warm_up_pattern_rows(tmp_path):
    rows = pc.pattern_rows(tmp_path, patterns=("corners", "wide sweep"), seeds=1)
    assert {r["pattern"] for r in rows} == {"corners", "wide sweep"}
    for r in rows:
        assert np.isfinite(r["eyeball_error_mm"]) and np.isfinite(r["miss_warmup_px"])


def test_q279_variants_exist_and_run(folder):
    names = {v.name: v for v in pc.VARIANTS}
    assert names["start at 50 mm"].start_z_mm == 50.0 and names["start at 100 mm"].start_z_mm == 100.0
    assert names["fit on axis ratio ≤ 0.8"].max_fit_ratio == 0.8
    assert names["start at 50 mm + ratio ≤ 0.8"].start_z_mm == 50.0
    rows = pc.measure_session(folder, [names["fit on axis ratio ≤ 0.8"], names["start at 50 mm"]])
    assert len(rows) == 2
    for r in rows:
        assert "range_failures" in r


def test_fixing_the_eyeball_at_the_true_distance_fits_and_a_wrong_one_does_not(folder):
    """Decision 323, on a perfect simulated eye 40.8 mm from the camera (refraction off: no cornea)."""
    common = pc.common_warmup_times(folder, other="images_undistort-on")
    right = pc.fixed_depth(folder, 40.8, common, refraction=False)
    wrong = pc.fixed_depth(folder, 80.0, common, refraction=False)
    assert right["miss_px"] < 2.0 and right["miss_px"] < wrong["miss_px"]
    assert right["pupil_mm"] == pytest.approx(4.0, abs=0.3)  # the simulator's pupil: radius 2 mm


def test_distance_rows(tmp_path):
    """Decision 326: S01's eye simulated at given distances from the eye camera, pye3d unchanged."""
    rows = pc.distance_rows(tmp_path, distances_mm=(40.0,), seeds=1)
    assert len(rows) == 1 and rows[0]["distance_mm"] == 40.0
    assert np.isfinite(rows[0]["eyeball_error_mm"]) and np.isfinite(rows[0]["true_distance_check_mm"])
    assert rows[0]["true_distance_check_mm"] == pytest.approx(40.0, abs=1e-6)
