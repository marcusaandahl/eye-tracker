"""Issue #51 (REMAIN, decisions 400-407): why ~3-3.5° remains on the final pipeline. Seams: how much frame noise
survives into a target's median; how much of what is left after each board's offset a grid position explains; the
two people's patterns compared; the experiment end to end on a perfect simulated eye (no noise, no pattern)."""

import numpy as np
import pytest

import et_analysis.experiments as ex
from et_analysis import remaining as rm
from et_sim.simulator import simulate_session


def test_noise_left_in_a_median_shrinks_with_the_square_root_of_the_frames():
    assert rm.noise_left(2.0, 0.0, 100) == pytest.approx(1.2533 * 2.0 / 10.0, rel=1e-3)
    assert rm.noise_left(3.0, 4.0, 25) == pytest.approx(1.2533 * 5.0 / 5.0, rel=1e-3)


def _targets(pattern, offsets, rng=None, noise=0.0):
    rows = []
    for (sess, d), (oh, ov) in offsets.items():
        for pos in range(9):
            ph, pv = pattern[pos]
            eh, ev = (rng.normal(0, noise, 2) if rng is not None else (0.0, 0.0))
            rows.append({"session": sess, "distance_m": d, "grid_pos": pos, "signed_h_deg": oh + ph + eh,
                         "signed_v_deg": ov + pv + ev})
    return rows


OFFSETS = {("a", 1.0): (1.0, -2.0), ("a", 2.0): (0.5, 1.0), ("b", 1.0): (-1.0, 0.0), ("b", 3.0): (2.0, 2.0)}


def test_a_pattern_that_repeats_by_grid_position_is_found_and_board_offsets_are_removed():
    pattern = {p: (float(p % 3 - 1), float(p // 3 - 1) * 2.0) for p in range(9)}
    share, means, offs = rm.position_pattern(_targets(pattern, OFFSETS))
    assert share == pytest.approx(1.0)
    assert all(np.allclose(means[p], pattern[p]) for p in range(9))  # the pattern has mean zero, so it comes back
    assert len(offs) == len(OFFSETS)


def test_pure_noise_has_no_position_pattern():
    rng = np.random.default_rng(0)
    zero = {p: (0.0, 0.0) for p in range(9)}
    many = {(f"s{i}", d): (0.0, 0.0) for i in range(30) for d in (1.0, 2.0, 3.0)}
    share, _, _ = rm.position_pattern(_targets(zero, many, rng, noise=1.0))
    assert share < 0.05


def test_the_same_pattern_in_two_people_correlates():
    a = {p: np.array([p % 3 - 1, p // 3 - 1], float) for p in range(9)}
    assert rm.pattern_correlation(a, {p: 2.0 * v for p, v in a.items()}) == pytest.approx(1.0)
    assert rm.pattern_correlation(a, {p: -v for p, v in a.items()}) == pytest.approx(-1.0)


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              subject="SIM1")
    return rm.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}), sweep=False, workers=1)


def test_a_perfect_eye_has_no_noise_and_no_error(result):
    targets = [r for r in result.rows if r["level"] == "target"]
    assert len(targets) == 27
    assert max(float(r["noise_left_deg"]) for r in targets) < 0.05  # type: ignore[arg-type]
    assert np.median([float(r["error_deg"]) for r in targets]) < 0.5  # type: ignore[arg-type]
    person = next(r for r in result.rows if r["level"] == "person")
    assert {"noise_left_deg", "kappa_h_sd_deg", "eyeball_sd_mm", "position_share"} <= set(person)


def test_five_people_fit_in_rows_of_three_with_short_titles():
    from et_analysis import remaining
    rows = [{"level": "person", "subject": f"S0{i}", "position_share": 0.5} for i in range(1, 6)]
    rows += [{"level": "position", "subject": f"S0{i}", "grid_pos": g, "mean_h_deg": 0.5, "mean_v_deg": -0.5}
             for i in range(1, 6) for g in range(9)]
    fig = remaining.figure(rows)
    domains = {round(fig.layout[k].domain[0], 2) for k in fig.layout if k.startswith("xaxis")}
    assert len(domains) == 3  # three columns, two rows
    assert all(len(a.text) < 60 for a in fig.layout.annotations if a.text and "explains" in a.text)
