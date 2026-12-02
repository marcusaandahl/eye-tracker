"""Issue #28 (E11, DECISIONS 217-220, 222): simulated people with every error at once vs real
people. Seams: all sizes 0 gives ≈ 0° for everyone; the same seed gives the same person; the
crossing k on known numbers; rows carry combined and signed errors."""

import numpy as np
import pytest

from et_analysis import e11


def test_crossing_k_on_known_numbers():
    ks = [0.5, 1.0, 2.0, 4.0]
    sim = [1.0, 2.0, 4.0, 8.0]  # grows with k
    assert e11.crossing_k(ks, sim, real=3.0) == pytest.approx(1.5)
    assert np.isnan(e11.crossing_k(ks, sim, real=20.0))  # never reached within the k's tried


@pytest.fixture(scope="module")
def zero_people(tmp_path_factory):
    sizes = {name: 0.0 for name in e11.SIZE_KEYS}
    return e11.simulate_people_with_errors(tmp_path_factory.mktemp("e11"), sizes, n=2, k=1.0, workers=1)


def test_no_errors_gives_zero_for_everyone(zero_people):
    for person in zero_people:
        assert set(person.combined) == {1.0, 2.0, 3.0}
        assert max(person.combined.values()) < 0.1
        assert max(abs(x) for hv in person.signed.values() for x in hv) < 0.1


def test_the_same_seed_gives_the_same_person(tmp_path):
    sizes = {name: 0.5 for name in e11.SIZE_KEYS}
    a = e11.simulate_people_with_errors(tmp_path / "a", sizes, n=1, k=1.0, workers=1, first_seed=7)
    b = e11.simulate_people_with_errors(tmp_path / "b", sizes, n=1, k=1.0, workers=1, first_seed=7)
    assert a[0].combined == b[0].combined and a[0].draws == b[0].draws


def test_errors_make_errors_and_bigger_k_makes_more(tmp_path):
    sizes = {name: 1.0 for name in e11.SIZE_KEYS}
    small = e11.simulate_people_with_errors(tmp_path / "s", sizes, n=2, k=0.5, workers=1)
    big = e11.simulate_people_with_errors(tmp_path / "b", sizes, n=2, k=3.0, workers=1)
    med = lambda ps: np.median([p.combined[2.0] for p in ps])  # noqa: E731
    assert med(small) > 0.1 and med(big) > med(small)


def test_the_true_eye_stays_close_to_s01s(tmp_path):
    sizes = {name: 1.0 for name in e11.SIZE_KEYS} | {"eyeball z": 25.0}  # pye3d's big depth scatter
    people = e11.simulate_people_with_errors(tmp_path, sizes, n=3, workers=1)
    for p in people:
        assert abs(p.draws["true eye z"] - e11.S01_EYE_MM[2]) < 5.0  # drawn with the 1 mm left/right spread, not 25


def test_a_person_pye3d_cannot_fit_is_a_failure_not_a_crash(tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise TypeError("no usable frames on the calibration target")
    monkeypatch.setattr(e11, "evaluate", broken)
    people = e11.simulate_people_with_errors(tmp_path, {name: 0.0 for name in e11.SIZE_KEYS}, n=1, workers=1)
    assert people[0].failed.startswith("TypeError") and people[0].combined == {}
