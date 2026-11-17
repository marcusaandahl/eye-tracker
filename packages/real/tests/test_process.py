"""Issue #4 seam 5, the acceptance test: a synthetic session in the recording format,
processed by the real pipeline after the image stages, gives ≈ 0° (DECISIONS 98, 104)."""

import pytest

from et_real.process import GazeSettings, process_gaze
from et_real.synthetic_session import write_synthetic_session

KAPPA = (5.0, 1.5)


@pytest.fixture(scope="module")
def processed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sessions") / "2026-11-17_120000_SYN_solo1m"
    write_synthetic_session(folder, kappa_deg=KAPPA)
    settings = GazeSettings(refraction=False, lens_centre_correction=True, undistort=True)  # no cornea: off
    return process_gaze(folder, settings)


def test_every_target_is_within_0_1_deg_at_known_depth_and_at_assume_1m(processed):
    targets = [r for r in processed.results if r["tag_id"] is not None]
    assert len(targets) == 10  # calibration target + the 9 targets of the 1 m board
    for r in targets:
        assert r["error_known_depth_deg"] < 0.1, r
        assert r["error_assume_1m_deg"] < 0.1, r  # these targets are at 1 m
        assert r["error_at_eye_deg"] < 0.1, r
        assert r["frames_used"] > 30


def test_kappa_is_recovered_and_saved(processed):
    assert processed.kappa.horizontal_deg == pytest.approx(KAPPA[0], abs=0.05)
    assert processed.kappa.vertical_deg == pytest.approx(KAPPA[1], abs=0.05)
    assert (processed.folder / "kappa.json").exists()
    assert (processed.folder / "results.csv").exists() and (processed.folder / "gaze.csv").exists()

