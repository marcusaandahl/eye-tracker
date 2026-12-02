"""Issue #27 (E10, DECISIONS 213-216): one simulated error at a time, swept. Seams: nothing put
in gives ≈ 0°, a vertical kappa error of k gives ≈ k at every distance, random errors repeat
with the same seeds, every error gets a panel."""

import pytest

from et_analysis import e10


@pytest.fixture(scope="module")
def sweep(tmp_path_factory):
    base = e10.base_session(tmp_path_factory.mktemp("e10"))
    sizes = {name: (0.5, 1.0) for name in e10.ERRORS}  # (realistic, sweep to): small, for speed
    return e10.sweep_all(base, sizes, steps=2, seeds=2)


def test_every_error_is_swept_and_zero_gives_zero(sweep):
    assert {r["error"] for r in sweep} == set(e10.ERRORS)
    for r in sweep:
        if r["size"] == 0:
            assert r["median_deg"] < 0.1, r


def test_fixed_errors_go_both_ways_random_ones_up_only(sweep):
    sizes = {name: sorted({r["size"] for r in sweep if r["error"] == name}) for name in e10.ERRORS}
    assert sizes["kappa vertical"] == [-1.0, -0.5, 0.0, 0.5, 1.0]
    assert sizes["ellipse centre"] == [0.0, 0.5, 1.0]


def test_a_vertical_kappa_error_costs_its_size_at_every_distance(sweep):
    for r in sweep:
        if r["error"] == "kappa vertical" and r["size"] == 1.0:
            assert r["median_deg"] == pytest.approx(1.0, abs=0.25), r


def test_random_errors_repeat_with_the_same_seeds(tmp_path):
    base = e10.base_session(tmp_path)
    sizes = {"ellipse centre": (0.5, 1.0)}
    a = e10.sweep_all(base, sizes, steps=1, seeds=2)
    b = e10.sweep_all(base, sizes, steps=1, seeds=2)
    assert [r["median_deg"] for r in a] == [r["median_deg"] for r in b]


def test_figure_has_a_panel_per_error_with_its_explanation(sweep):
    sizes = {name: (0.5, 1.0) for name in e10.ERRORS}
    fig = e10.figure(sweep, sizes, real_error_deg=4.3)
    titles = " ".join(a.text for a in fig.layout.annotations)
    for name in e10.ERRORS:
        assert name in titles
    assert "of the real 4.3°" in titles  # each panel says what share of the real error it explains
    assert len([sh for sh in fig.layout.shapes if sh.type == "rect"]) == len(e10.ERRORS)  # a realistic-size band each


def test_at_realistic_takes_the_worse_side(sweep):
    at = e10.at_realistic(sweep, "kappa vertical", 0.5)
    assert set(at) == {1.0, 2.0, 3.0} and all(v == pytest.approx(0.5, abs=0.15) for v in at.values())


def test_signed_horizontal_and_vertical_in_every_row(sweep):
    for r in sweep:
        assert "signed_horizontal_deg" in r and "signed_vertical_deg" in r
        if r["size"] == 0:
            assert abs(r["signed_horizontal_deg"]) < 0.1 and abs(r["signed_vertical_deg"]) < 0.1
    up = [r for r in sweep if r["error"] == "kappa vertical" and r["size"] == 1.0]
    assert all(r["signed_vertical_deg"] < -0.5 for r in up)  # gaze turned up = above the target = negative
