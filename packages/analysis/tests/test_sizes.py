"""Issue #26 (DECISIONS 210-212): realistic error sizes from real sessions. Seams: the
spread (SD, with MAD beside it), the ellipse wobble on a known noise, repeat sessions of
the same simulated eye having ~no spread, the table's rows and sweep rule."""

import numpy as np
import pytest

from et_analysis import experiments as ex
from et_analysis import sizes
from et_core.gaze import GazeSettings, track_eye
from et_sim.simulator import simulate_session


def test_spread_is_the_sd_with_the_mad_beside_it():
    sd, mad = sizes.spread([1.0, 2.0, 3.0, 4.0])
    assert sd == pytest.approx(np.std([1, 2, 3, 4], ddof=1))
    assert mad == pytest.approx(1.4826 * 1.0)
    assert np.isnan(sizes.spread([1.0])[0])  # one session: no spread


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    root = tmp_path_factory.mktemp("sim")
    a = simulate_session(root / "2026-01-01_000001_SIM1_full", order="solo_full", subject="SIM1", seed=1)
    b = simulate_session(root / "2026-01-02_000001_SIM1_full", order="solo_full", subject="SIM1", seed=2)
    return a, b


def test_wobble_of_a_perfect_eye_is_zero_and_of_a_noisy_one_its_noise(sim):
    a, _ = sim
    clean = sizes.ellipse_wobble(track_eye(a, GazeSettings(refraction=False)))
    assert max(clean.values()) < 0.05
    noisy = sizes.ellipse_wobble(track_eye(a, GazeSettings(refraction=False, ellipse_noise=(1.0, 0.5, 2.0))))
    assert noisy["centre_px"] == pytest.approx(1.0, rel=0.15)
    assert noisy["axes_px"] == pytest.approx(0.5, rel=0.15)
    assert noisy["angle_deg"] == pytest.approx(2.0, rel=0.2)


def test_two_sessions_of_the_same_eye_give_almost_no_spread_and_a_full_table(sim):
    sessions = [ex.SessionData.load(f, ex.Participants({})) for f in sim]
    result = sizes.run(sessions, ex.Participants({}))
    pooled = {r["error"]: r for r in result.rows if r["level"] == "pooled"}
    assert set(pooled) == set(sizes.ERRORS)
    for name in ("eyeball x", "eyeball y", "eyeball z", "kappa horizontal", "kappa vertical"):
        assert pooled[name]["measured_sd"] < 0.2, name
    for r in pooled.values():  # sweep to twice the larger of measured and literature
        biggest = max(v for v in (r["measured_sd"], r["literature"]) if v == v)
        assert r["sweep_to"] == pytest.approx(2 * biggest)
    assert pooled["target depth"]["kind"] == "literature" and pooled["eyeball z"]["kind"] == "measured"
    assert "upper bound" in result.about
