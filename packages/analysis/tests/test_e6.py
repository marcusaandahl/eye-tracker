"""Issue #29 (E6, DECISIONS 229-232). Seams: on a perfect eye every held-out error is ≈ 0 and kappa is
the true one for every N; both schemes and their N ranges; the verdict's criterion on known numbers."""

import pytest

from et_analysis import e6
from et_sim.simulator import simulate_session

KAPPA = (3.0, -1.0)


@pytest.fixture(scope="module")
def picks(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              kappa_deg=KAPPA, subject="SIM1")
    return e6.all_picks([folder], picks=2, workers=1)


def test_both_schemes_and_their_n_ranges(picks):
    assert {int(r["n"]) for r in picks if r["scheme"] == "any targets"} == set(range(1, 27))
    assert {int(r["n"]) for r in picks if r["scheme"] == "1 m board only"} == set(range(1, 10))


def test_a_perfect_eye_has_no_held_out_error_and_its_true_kappa(picks):
    for r in picks:
        assert r["kappa_h_deg"] == pytest.approx(KAPPA[0], abs=0.05)
        assert r["kappa_v_deg"] == pytest.approx(KAPPA[1], abs=0.05)
        for k in ("combined_2m", "combined_3m"):
            if k in r:
                assert r[k] < 0.1


def test_summary_and_verdict(picks):
    summary = e6.summarise(picks)
    assert {(r["scheme"], r["n"]) for r in summary} >= {("any targets", 1), ("1 m board only", 9)}
    v = e6.verdict(summary)
    assert not v["one_degree_gained"]  # nothing to gain on a perfect eye


def test_verdict_criterion_on_known_numbers():
    def row(n, combined, c):
        return {"scheme": "any targets", "n": n, "combined_1m": combined, "combined_2m": combined,
                "combined_3m": combined, "offset_c_deg": c}
    assert e6.verdict([row(1, 4.0, -2.4), row(9, 3.5, -1.0)])["helps"]  # half the offset removed
    assert e6.verdict([row(1, 4.0, -2.4), row(9, 2.9, -2.3)])["helps"]  # 1.1° gained
    assert not e6.verdict([row(1, 4.0, -2.4), row(9, 3.5, -2.0)])["helps"]


def test_bands_leave_out_missing_points():
    xs, ys = e6._band([1, 2, 3], [0.0, float("nan"), 1.0], [2.0, 3.0, 4.0])
    assert xs == [1, 3, 3, 1] and ys == [2.0, 4.0, 1.0, 0.0]
