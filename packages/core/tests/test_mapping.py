"""Issue #30 (PRD 08, DECISIONS 249-257): pupil -> gaze-direction polynomials. Seams: a polynomial fitted
on points from a known polynomial gets its coefficients back; a fit with fewer targets than terms is
refused; the ellipse inputs (stretch numbers) behave; directions <-> angles round-trip."""

import numpy as np
import pytest

from et_core.ellipse import Ellipse
from et_core.mapping import POLYNOMIALS, Features, angles_of, direction_of, features, fit, parse_term, term_value


def _random_features(n: int, seed: int = 0) -> list[Features]:
    rng = np.random.default_rng(seed)
    return [{"x": float(rng.uniform(150, 450)), "y": float(rng.uniform(100, 350)), "s": float(rng.uniform(-0.3, 0.3)),
             "c": float(rng.uniform(-0.3, 0.3)), "r": float(rng.uniform(20, 60))} for _ in range(n)]


@pytest.mark.parametrize("name", list(POLYNOMIALS))
def test_known_polynomial_gives_its_coefficients_back(name):
    p = POLYNOMIALS[name]
    rng = np.random.default_rng(1)
    feats = _random_features(p.n_terms + 5)
    true_h = rng.normal(0, 1, len(p.x_terms)) / np.array([max(1.0, _scale(t)) for t in p.x_terms])
    true_v = rng.normal(0, 1, len(p.y_terms)) / np.array([max(1.0, _scale(t)) for t in p.y_terms])
    out = np.array([[sum(a * term_value(t, f) for a, t in zip(true_h, p.x_terms)),
                     sum(a * term_value(t, f) for a, t in zip(true_v, p.y_terms))] for f in feats])
    m = fit(p, feats, out)
    np.testing.assert_allclose(m.coef_h, true_h, rtol=1e-6, atol=1e-12)
    np.testing.assert_allclose(m.coef_v, true_v, rtol=1e-6, atol=1e-12)
    np.testing.assert_allclose(m.predict(feats), out, rtol=1e-8, atol=1e-8)


def _scale(term: str) -> float:  # typical size of a term, to keep the made-up outputs in range
    return float(np.prod([300.0 ** e for v, e in parse_term(term) if v in "xy"])) if term != "1" else 1.0


def test_fewer_targets_than_terms_is_refused():
    p = POLYNOMIALS["6-term"]
    with pytest.raises(ValueError, match="fewer"):
        fit(p, _random_features(5), np.zeros((5, 2)))
    fit(p, _random_features(6), np.zeros((6, 2)))  # exactly as many: allowed (passes through every point)


def test_term_counts_from_the_literature():
    counts = {n: (len(p.x_terms), len(p.y_terms)) for n, p in POLYNOMIALS.items()}
    assert counts["linear"] == (3, 3)
    assert counts["Hennessey"] == (4, 4)
    assert counts["6-term"] == (6, 6)
    assert counts["7-term"] == (7, 7)
    assert counts["Cerrolaza & Villanueva 2008"] == (4, 5)
    assert counts["Blignaut & Wium 2013"] == (5, 7)
    assert counts["Blignaut 2013"] == (8, 7)
    assert counts["ellipse"] == (5, 5) and counts["ellipse 7-term"] == (7, 7)
    assert counts["ellipse + size"] == (6, 6) and counts["ellipse + size 7-term"] == (8, 8)
    assert max(p.n_terms for p in POLYNOMIALS.values()) <= 8  # every one fits within a board (decision 257)


def test_stretch_numbers_are_zero_for_a_round_pupil_and_do_not_jump_at_180():
    round_ = features(Ellipse((100.0, 50.0), 40.0, 40.0, 73.0))
    assert round_["s"] == pytest.approx(0) and round_["c"] == pytest.approx(0)
    assert round_["x"] == 100.0 and round_["y"] == 50.0 and round_["r"] == 40.0
    a, b = features(Ellipse((0.0, 0.0), 40.0, 30.0, 179.9)), features(Ellipse((0.0, 0.0), 40.0, 30.0, 0.1))
    assert a["s"] == pytest.approx(b["s"], abs=0.002) and a["c"] == pytest.approx(b["c"], abs=0.002)
    assert features(Ellipse((0.0, 0.0), 40.0, 30.0, 0.0))["c"] == pytest.approx(0.25)


def test_angles_and_directions_round_trip():
    pts = np.array([[100.0, -50.0, 1000.0], [-300.0, 200.0, 2500.0]])
    hv = angles_of(pts)
    d = direction_of(hv)
    np.testing.assert_allclose(d / d[:, 2:3], pts / pts[:, 2:3], atol=1e-12)


# ---- #31: distance as an input, per-board constants (DECISIONS 261, 263) ----

from et_core.mapping import BASE, THIRD_ORDER, with_board_offsets, with_depth  # noqa: E402


def _with_depth(fs: list[Features], seed: int = 2) -> list[Features]:
    rng = np.random.default_rng(seed)
    out = []
    for f in fs:
        board = float(rng.choice([1.0, 2.0, 3.0]))
        out.append({**f, "w": 1.0 / (board * 1000.0 + rng.normal(0, 30)) * 1000.0, "board": board})  # type: ignore[typeddict-item]
    return out


@pytest.mark.parametrize("name", ["6-term", "linear", "Blignaut 2013", "ellipse + size"])
def test_depth_terms_give_their_coefficients_back(name):
    p = with_depth(POLYNOMIALS[name])
    assert p.x_terms[-3:] == ("w", "wx", "wy") and p.name == f"{name} + depth"
    feats = _with_depth(_random_features(p.n_terms + 6))
    rng = np.random.default_rng(3)
    true_h = rng.normal(0, 1, len(p.x_terms)) / np.array([max(1.0, _scale(t)) for t in p.x_terms])
    true_v = rng.normal(0, 1, len(p.y_terms)) / np.array([max(1.0, _scale(t)) for t in p.y_terms])
    out = np.array([[sum(a * term_value(t, f) for a, t in zip(true_h, p.x_terms)),
                     sum(a * term_value(t, f) for a, t in zip(true_v, p.y_terms))] for f in feats])
    m = fit(p, feats, out)
    np.testing.assert_allclose(m.coef_h, true_h, rtol=1e-5, atol=1e-10)
    np.testing.assert_allclose(m.coef_v, true_v, rtol=1e-5, atol=1e-10)


def test_board_offsets_replace_the_constant_with_one_per_board():
    p = with_board_offsets(POLYNOMIALS["6-term"], [1.0, 2.0, 3.0])
    assert "1" not in p.x_terms and p.x_terms[:3] == ("board=1", "board=2", "board=3")
    assert p.n_terms == 8
    f = _with_depth(_random_features(1))[0]
    assert term_value(f"board={f['board']:g}", f) == 1.0  # type: ignore[typeddict-item]
    assert term_value("board=9", f) == 0.0


def test_full_third_order_and_the_base_list():
    assert THIRD_ORDER.x_terms == ("1", "x", "y", "x2", "xy", "y2", "x3", "x2y", "xy2", "y3")
    assert with_depth(THIRD_ORDER).n_terms == 13
    assert set(POLYNOMIALS) | {THIRD_ORDER.name} == set(BASE)
