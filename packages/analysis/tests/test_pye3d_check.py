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
    rows = pc.measure_session(folder, [v for v in pc.VARIANTS if v.image_run is None])
    assert {r["variant"] for r in rows} == {v.name for v in pc.VARIANTS if v.image_run is None}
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
