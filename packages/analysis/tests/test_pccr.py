"""Issue #36 (PCCR, DECISIONS 297-302). Seams: the cluster centre per frame (full squares as they are, a pair resolved
against the last full square within 1 s or dropped); the PCCR vector = pupil − cluster centre; E7's targets on the
glint frames; on a perfect simulated session with hand-put, fixed glints PCCR equals the pupil-centre polynomial."""

import csv
import shutil

import numpy as np
import pytest

from et_analysis import e7, e7b, pccr
from et_sim.simulator import simulate_session

SQUARE = ((100.0, 200.0), (108.0, 200.0), (100.0, 209.0), (108.0, 209.0))  # top-left, top-right, bottom-left, ...


def frame(i, t, kind, dots):
    return pccr.GlintRow(i, t, kind, dots)


def test_a_full_square_gives_its_centre():
    c = pccr.resolve([frame(0, 0.0, "full", SQUARE)])
    assert c[0] == pytest.approx((104.0, 204.5))


def test_a_pair_is_resolved_against_the_last_full_square():
    rows = [frame(0, 0.0, "full", SQUARE),
            frame(1, 0.5, "pair", ((101.0, 210.0), (109.0, 210.0))),  # the bottom row, moved (1, 1)
            frame(2, 0.6, "pair", ((99.0, 199.0), (99.0, 208.0)))]  # the left side, moved (−1, −1)
    c = pccr.resolve(rows)
    assert c[1] == pytest.approx((105.0, 205.5))
    assert c[2] == pytest.approx((103.0, 203.5))


def test_a_pair_without_a_recent_square_or_far_from_it_is_dropped():
    rows = [frame(0, 0.0, "full", SQUARE),
            frame(1, 1.5, "pair", ((100.0, 209.0), (108.0, 209.0))),  # more than 1 s later
            frame(2, 1.6, "full", SQUARE),
            frame(3, 1.7, "pair", ((130.0, 240.0), (138.0, 240.0)))]  # 30 px away: not this square
    c = pccr.resolve(rows)
    assert 1 not in c and 3 not in c and 2 in c
    shares = pccr.shares(rows, c)
    assert shares == {"full": 0.5, "resolved pair": 0.0, "top-row default": 0.0, "dropped": 0.5}


def test_an_ambiguous_pair_is_dropped():
    # moved half a side down: as close to the top row as to the bottom row
    c = pccr.resolve([frame(0, 0.0, "full", SQUARE), frame(1, 0.1, "pair", ((100.0, 204.5), (108.0, 204.5)))])
    assert 1 not in c


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    """A perfect simulated session whose glint run is the default run plus hand-put glints, fixed in the image."""
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              kappa_deg=(3.0, -1.0), subject="SIM1")
    base = folder / "processed" / "images_undistort-on"
    glint = folder / "processed" / "images_undistort-on_crop-glint"
    shutil.copytree(base, glint)
    with open(base / "ellipses.csv") as f, open(glint / "glints.csv", "w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["frame", "t", "level", "kind", "cx", "cy"] + [f"{a}{i}" for i in range(4) for a in "xy"])
        for r in csv.DictReader(f):
            w.writerow([r["frame"], r["t"], "glint", "full", 304.0, 254.5, *[v for p in SQUARE for v in
                                                                            (p[0] + 200, p[1] + 50)]])
    return folder


def test_pccr_targets_are_the_pupil_minus_the_glints(sim):
    _, pupil = e7.inputs_for(sim, "pupil, glint frames")
    _, vec = e7.inputs_for(sim, "pccr")
    assert [t.step for t in pupil] == [t.step for t in vec]
    for a, b in zip(pupil, vec):
        assert b.point["x"] == pytest.approx(a.point["x"] - 304.0)
        assert b.point["y"] == pytest.approx(a.point["y"] - 254.5)


# polynomials whose terms are closed under shifting x and y: a fixed glint offset changes nothing. The 7-term (x²y²)
# and the asymmetric ones (Cerrolaza & Villanueva, Blignaut) are not: they depend on where the origin is.
SHIFT_CLOSED = {"linear", "Hennessey", "6-term", "ellipse", "ellipse 7-term", "ellipse + size", "ellipse + size 7-term"}


def test_with_fixed_glints_pccr_equals_the_pupil_centre_polynomial(sim):
    rows = {(r["method"], r["fit_m"], r["board_m"]): r for r in e7.wrong_distance([sim], inputs="pccr")}
    base = {(r["method"], r["fit_m"], r["board_m"]): r for r in e7.wrong_distance([sim], inputs="pupil, glint frames")}
    assert rows.keys() == base.keys()
    for k in (k for k in rows if k[0] in SHIFT_CLOSED):
        for key in ("measured", "measured_h", "measured_v", "gap_h", "gap_v"):
            assert rows[k][key] == pytest.approx(base[k][key], abs=1e-6), (k, key)


def test_every_e7_part_takes_the_input(sim):
    assert e7.all_picks([sim], picks=1, workers=1, inputs="pccr")
    assert e7b.leave_one_board_out([sim], inputs="pccr")
    assert np.isfinite([r["combined"] for r in e7b.per_board_n([sim], picks=1, workers=1, inputs="pccr")]).all()


def test_the_gap_verdict_needs_both_directions():
    from et_analysis import e7_pccr
    def rows(h, v):
        return [{"method": "6-term", "gap_h": h, "gap_v": v, "measured": 5.0}]
    assert e7_pccr.verdict({"pccr": rows(1.0, 1.0), "pupil, glint frames": rows(10.0, 10.0)})["closes"]
    assert not e7_pccr.verdict({"pccr": rows(1.0, 6.0), "pupil, glint frames": rows(10.0, 10.0)})["closes"]


def test_the_four_experiments_are_registered():
    from et_analysis.experiments import EXPERIMENTS, load_experiments
    load_experiments()
    assert {"E7a-pccr", "E7b-pccr", "E7c-pccr", "E7d-pccr"} <= set(EXPERIMENTS)


def _session(n_top: int, n_bottom: int, extra):
    """A full square, then resolvable pairs (n_top on the top row, n_bottom on the bottom), then `extra` rows > 1 s later."""
    rows = [frame(0, 0.0, "full", SQUARE)]
    for i in range(n_top):
        rows.append(frame(1 + i, 0.01 * (i + 1), "pair", (SQUARE[0], SQUARE[1])))
    for i in range(n_bottom):
        rows.append(frame(100 + i, 0.5 + 0.001 * i, "pair", (SQUARE[2], SQUARE[3])))
    return rows + extra


def test_a_horizontal_pair_defaults_to_the_top_row_where_that_is_the_rule():
    late = [frame(999, 5.0, "pair", ((200.0, 300.0), (208.0, 300.0)))]  # no square within 1 s
    c = pccr.resolve(_session(9, 1, late))  # 90 % top: the rule holds
    assert c[999] == pytest.approx((204.0, 304.5))  # half a side (9 px) below the pair
    assert pccr.shares(_session(9, 1, late), c)["top-row default"] > 0
    assert 999 not in pccr.resolve(_session(6, 4, late))  # 60 % top: no rule, dropped
    vertical = [frame(999, 5.0, "pair", ((200.0, 300.0), (200.0, 309.0)))]
    assert 999 not in pccr.resolve(_session(9, 1, vertical))  # vertical pairs: no default
