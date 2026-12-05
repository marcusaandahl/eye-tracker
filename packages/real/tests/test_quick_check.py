"""Issue #38 (decisions 332-336): `uv run quick-check` right after a recording. Seams: a hand-made incomplete session
is a recording fault; a complete simulated session is fine; a good pilot session is fine (where present); an
unusable calibration recording is reported with why; the dark-iris check on the target frames."""

import csv
from pathlib import Path

import pytest
from et_real import quick_check as qc
from et_sim.simulator import simulate_session

PILOT = Path(__file__).resolve().parents[3] / "data" / "sessions" / "2026-11-20_142856_S01_full"


@pytest.fixture
def sim(tmp_path):
    return simulate_session(tmp_path / "2026-01-01_000001_SIM1_full", order="solo_full", subject="SIM1")


def _rewrite(path: Path, keep=lambda r: True, change=lambda r: r) -> None:
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0])
    rows = [change(dict(r)) for r in rows if keep(r)]
    for r in rows:
        fields += [k for k in r if k not in fields]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def test_a_complete_session_is_fine(sim):
    r = qc.check(sim)
    assert r.verdict == "fine" and r.calibration_usable
    assert len(r.targets) == 27 and all(t["tag_share"] > 0.9 and t["pupil_share"] > 0.9 for t in r.targets)
    assert not r.warnings


def test_an_incomplete_session_is_a_recording_fault(sim):
    seg = sim / "segments.csv"
    steps = [r for r in csv.DictReader(open(seg)) if r.get("tag_id")]
    gone = steps[-1]["tag_id"]
    _rewrite(seg, keep=lambda r: r.get("tag_id") != gone)
    r = qc.check(sim)
    assert r.verdict.startswith("recording fault: incomplete") and gone in r.verdict


def test_an_unusable_calibration_is_reported_with_why(sim):
    cal = next(r for r in csv.DictReader(open(sim / "segments.csv")) if r.get("is_calibration") == "True")
    lo, hi = float(cal["start"]), float(cal["end"])
    _rewrite(sim / "processed" / "images_undistort-on" / "ellipses.csv",
             change=lambda r: {**r, "found": "False"} if lo <= float(r["t"]) < hi else r)
    r = qc.check(sim)
    assert not r.calibration_usable
    assert any("calibration" in w and "re-record" in w for w in r.warnings)
    assert "no pupil found" in r.calibration_why


def test_the_dark_iris_check_looks_at_the_targets(sim):
    _rewrite(sim / "processed" / "images_undistort-on" / "ellipses.csv", change=lambda r: {**r, "contrast": "15.0"})
    r = qc.check(sim, dark_iris=True)
    assert r.dark_iris is not None and r.dark_iris["median_contrast"] == pytest.approx(15.0)
    assert any("dark iris" in w for w in r.warnings)
    assert qc.check(sim, dark_iris=False).dark_iris is None


@pytest.mark.skipif(not PILOT.exists(), reason="pilot sessions are kept out of git (data/)")
def test_a_good_pilot_session_is_fine():
    r = qc.check(PILOT)
    assert r.verdict.startswith("fine") and r.calibration_usable
