"""Issue #41 (CAL, DECISIONS 236-240). Seams: on a perfect eye the calibration step agrees with the grid
(every test 'explains' trivially, offsets ≈ 0); every test produces its rows; the criterion on known numbers."""

import pytest

from et_analysis import cal
from et_analysis import experiments as ex
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              subject="SIM1")
    return cal.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))


def test_every_test_has_rows(result):
    tests = {r.get("test") for r in result.rows}
    assert {"0 pupil", "default", "1 timing", "2 settle", "3 eye model", "4 single target", "5 progressive"} <= tests


def test_a_perfect_eye_calibrates_the_same_everywhere(result):
    for r in result.rows:
        if r.get("test") in ("default", "1 timing", "2 settle") and r.get("level") != "verdict":
            assert abs(r["kappa_v_deg"] - r["grid_kappa_v_deg"]) < 0.1, r
        if r.get("test") == "5 progressive":
            assert r["error_deg"] < 0.1


def test_criterion_on_known_numbers():
    def row(kv, c):
        return {"test": "2 settle", "variant": "after 1 s", "kappa_h_deg": 0.0, "kappa_v_deg": kv,
                "grid_kappa_h_deg": 0.0, "grid_kappa_v_deg": 0.0, "offset_c_deg": c, "default_offset_c_deg": -2.4}
    good, bad = row(0.3, -0.5), row(1.0, -0.5)
    assert cal.explains([good] * 5 + [bad] * 2, "2 settle", "after 1 s")["explains"]
    assert not cal.explains([good] * 4 + [bad] * 3, "2 settle", "after 1 s")["explains"]
