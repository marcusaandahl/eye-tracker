"""Issue #37 (E9, decisions 328-331): how the methods interact. A simulated session's image run is copied to stand in
for the other runs, with hand-put fixed glints: the seams are the grid, the two tables and the ranking flips, not the
methods themselves (each tested in its own issue)."""

import csv
import shutil

import numpy as np
import pytest

import et_analysis.experiments as ex
from et_analysis import e9
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              kappa_deg=(3.0, -1.0), subject="SIM1")
    base = folder / "processed" / "images_undistort-on"
    for name in ("_crop-off", "_crop-glint", "_detector-hough", "_detector-blob"):
        shutil.copytree(base, folder / "processed" / f"images_undistort-on{name}")
    with open(base / "ellipses.csv") as f, open(folder / "processed" / "images_undistort-on_crop-glint" / "glints.csv",
                                                 "w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["frame", "t", "level", "kind", "cx", "cy"] + [f"{a}{i}" for i in range(4) for a in "xy"])
        for r in csv.DictReader(f):
            w.writerow([r["frame"], r["t"], "glint", "full", 304.0, 254.5, 300, 250, 308, 250, 300, 259, 308, 259])
    return e9.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))


def test_the_grid_has_every_cell_in_both_tables(result):
    main = [r for r in result.rows if r["level"] == "pooled" and r["table"] == "middle and bottom rows"]
    assert {(r["image_run"], r["mapping"]) for r in main} == {(i, m) for i in e9.IMAGE_RUNS for m in e9.MAPPINGS}
    full = [r for r in result.rows if r["level"] == "pooled" and r["table"] == "all targets"]
    assert "PCCR" not in {r["mapping"] for r in full}
    for r in main:
        assert {"combined_deg", "signed_h_deg", "signed_v_deg", "distance_m"} <= set(r)


def test_perfect_session_geometry_is_near_zero(result):
    geo = [r for r in result.rows if r["level"] == "pooled" and r["mapping"] == "geometric, eyeball fixed"]
    assert all(float(r["combined_deg"]) < 0.5 for r in geo)


def test_ranking_flips_on_known_numbers():
    score = {("A", "m1"): 1.0, ("B", "m1"): 2.0, ("A", "m2"): 3.0, ("B", "m2"): 1.5,  # flips by 1.0 and 1.5
             ("A", "m3"): 1.0, ("B", "m3"): 1.1}  # too close to count
    flips = e9.ranking_flips(score)
    assert len(flips) == 1
    f = flips[0]
    assert {f["level_1"], f["level_2"]} == {"A", "B"} and {f["under_1"], f["under_2"]} == {"m1", "m2"}
    assert f["smaller_margin_deg"] == pytest.approx(1.0)
    assert np.isfinite(f["smaller_margin_deg"])
