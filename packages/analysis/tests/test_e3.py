"""Issue #33 (E3, PRD 07, DECISIONS 276-283): the three crops compared. The simulator has no glints, so a simulated
session's image run is copied to stand in for the whole-image and glint runs, with a made-up glints.csv: the seams
are the bookkeeping (error per crop and board in all three directions, fallback shares, glint hit rate per grid
position), not the glints themselves (tested in et_real's test_glints)."""

import csv
import json
import shutil

import pytest

import et_analysis.experiments as ex
from et_analysis import e3
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              kappa_deg=(3.0, -1.0), subject="SIM1")
    base = folder / "processed" / "images_undistort-on"
    for name in ("images_undistort-on_crop-off", "images_undistort-on_crop-glint"):
        shutil.copytree(base, folder / "processed" / name)
    n = sum(1 for _ in open(base / "ellipses.csv")) - 1
    (base / "info.json").write_text(json.dumps({"ellseg_passes": {"whole": 10, "crop": n}, "eye_frames": n}))
    (folder / "processed" / "images_undistort-on_crop-off" / "info.json").write_text(
        json.dumps({"ellseg_passes": {"whole": n}, "eye_frames": n}))
    glint = folder / "processed" / "images_undistort-on_crop-glint"
    (glint / "info.json").write_text(json.dumps({"ellseg_passes": {"glint": n // 2, "last pupil": n - n // 2 - 1,
                                                                   "whole image": 1}, "eye_frames": n}))
    with open(base / "ellipses.csv") as f, open(glint / "glints.csv", "w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["frame", "t", "level", "kind", "cx", "cy"])
        for i, r in enumerate(csv.DictReader(f)):  # every 2nd frame a full square, every 4th a pair, else none
            kind = "full" if i % 2 == 0 else "pair" if i % 4 == 1 else ""
            w.writerow([r["frame"], r["t"], "glint" if kind else "last pupil", kind, 1, 1])
    s = ex.SessionData.load(folder, ex.Participants({}))
    return e3.run([s], ex.Participants({}))


def test_error_per_crop_and_board_in_all_three_directions(result):
    rows = [r for r in result.rows if r["level"] == "pooled"]
    assert {(r["crop"], r["distance_m"]) for r in rows} == {(c, d) for c in e3.CROPS for d in (1.0, 2.0, 3.0)}
    for r in rows:
        assert {"combined_deg", "signed_h_deg", "signed_v_deg", "dropped_share"} <= set(r)
        assert r["combined_deg"] < 0.5  # the same perfect eye in every stand-in run


def test_fallback_shares(result):
    fb = {(r["crop"], r["fallback"]): r["share"] for r in result.rows if r["level"] == "fallback"}
    assert fb[("glint crop", "glint")] == pytest.approx(0.5, abs=0.01)
    assert fb[("glint crop", "whole image")] > 0
    assert fb[("whole image", "whole image")] == pytest.approx(1.0)
    assert ("EllSeg crop", "previous frame's iris") in fb


def test_glint_hit_rate_per_person_and_grid_position(result):
    hits = [r for r in result.rows if r["level"] == "glint hits"]
    assert {(r["distance_m"], r["grid_pos"]) for r in hits} == {(d, g) for d in (1.0, 2.0, 3.0) for g in range(9)}
    for r in hits:
        assert r["full"] + r["pair"] + r["none"] == pytest.approx(1.0)
        assert r["full"] == pytest.approx(0.5, abs=0.05) and r["pair"] == pytest.approx(0.25, abs=0.05)
        assert r["subject"] == "SIM1"
