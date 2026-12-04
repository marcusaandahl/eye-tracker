"""Issue #31 (E7 b; PRD 08, DECISIONS 261-266). Seams: on a perfect simulated session, distance terms fitted
across boards beat E7(c)'s one-board polynomial on the left-out board in combined, signed horizontal AND signed
vertical error (decision 262); the n-per-board ranges per method; the per-board-offset diagnostic."""

import pytest

from et_analysis import e7b
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                            kappa_deg=(3.0, -1.0), subject="SIM1")


@pytest.fixture(scope="module")
def lobo(folder):
    return e7b.leave_one_board_out([folder])


def test_leave_one_board_out_methods(lobo):
    assert {r["left_out_m"] for r in lobo} == {1.0, 2.0, 3.0}
    on_3 = {(r["method"], r["fit_on"]) for r in lobo if r["left_out_m"] == 3.0}
    assert ("6-term + depth", "1 + 2 m") in on_3
    assert ("third order + depth", "1 + 2 m") in on_3
    assert ("6-term", "1 + 2 m") in on_3  # both boards, no distance
    assert {("6-term", "1 m"), ("6-term", "2 m")} <= on_3  # E7(c)'s baseline
    assert ("geometry", "1 + 2 m") in on_3


def test_perfect_eye_depth_beats_the_one_board_baseline_in_every_direction(lobo):
    """Decision 262: combined, |signed horizontal| and |signed vertical| all smaller than E7(c)'s 6-term
    fitted on either training board, on every left-out board."""
    for left in (1.0, 2.0, 3.0):
        depth = next(r for r in lobo if r["left_out_m"] == left and r["method"] == "6-term + depth")
        baselines = [r for r in lobo if r["left_out_m"] == left and r["method"] == "6-term" and "+" not in str(r["fit_on"])]
        assert len(baselines) == 2
        for base in baselines:
            for key in ("combined", "signed_h", "signed_v"):
                assert abs(depth[key]) < abs(base[key]), (left, base["fit_on"], key, depth[key], base[key])


@pytest.fixture(scope="module")
def picks(folder):
    return e7b.per_board_n([folder], picks=2, workers=1)


def test_n_ranges(picks):
    def ns(method):
        return {int(r["n"]) for r in picks if r["method"] == method and r["board_m"] == 1.0}
    assert ns("geometry") == set(range(1, 10))
    assert ns("6-term + depth") == set(range(3, 10))  # 9 terms, 3 boards: n = 3 gives 9 targets
    assert ns("third order + depth") == set(range(5, 10))  # 13 terms: n = 5 (decision 177)
    assert ns("6-term") == set(range(2, 10))  # 6 terms, pooled over boards, no distance
    assert ns("6-term + board offsets") == set(range(3, 10))  # 8 terms
    assert {r["board_m"] for r in picks} == {1.0, 2.0, 3.0}


def test_perfect_eye_n_per_board(picks):
    summary = e7b.summarise(picks)
    for board in (1.0, 2.0, 3.0):
        r = next(r for r in summary if r["method"] == "6-term + depth" and r["n"] == 8 and r["board_m"] == board)
        assert r["combined"] < 3.5  # the same floor as decision 258
        geo = next(r for r in summary if r["method"] == "geometry" and r["n"] == 8 and r["board_m"] == board)
        assert geo["combined"] < 0.1
