"""Issue #14 (DECISIONS 145): pupils failing a check are dropped before pye3d and
counted per target and per reason in results.csv; each check can be switched off."""

import csv

import pytest
from et_core.gaze import GazeSettings, process_gaze
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-11-20_120000_SIM_solo1m", order="solo_1m")
    path = folder / "processed" / "images_undistort-on" / "ellipses.csv"
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    cal = next(g for g in __import__("et_core.session", fromlist=["load_session"]).load_session(folder).segments
               if g.is_calibration)
    in_cal = [r for r in rows if cal.start <= float(r["t"]) < cal.end]
    for r in rows:
        r["contrast"], r["size_ratio"] = 80.0, 0.2  # a good pupil
    for r in in_cal[-6:-3]:
        r["contrast"] = 5.0  # not darker than around it
    for r in in_cal[-3:]:
        r["size_ratio"] = 0.9  # nearly as big as the iris
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return folder


def calibration_row(result):
    return next(r for r in result.results if r["is_calibration"])


def test_failing_pupils_are_dropped_and_counted_per_reason(session):
    row = calibration_row(process_gaze(session, GazeSettings(refraction=False)))
    assert (row["dropped_low_confidence"], row["dropped_not_darker"], row["dropped_too_big"]) == (0, 3, 3)


def test_each_check_can_be_switched_off(session):
    no_darker = calibration_row(process_gaze(session, GazeSettings(refraction=False, check_darker=False)))
    no_size = calibration_row(process_gaze(session, GazeSettings(refraction=False, check_size=False)))
    assert (no_darker["dropped_not_darker"], no_darker["dropped_too_big"]) == (0, 3)
    assert (no_size["dropped_not_darker"], no_size["dropped_too_big"]) == (3, 0)
    assert GazeSettings(check_darker=False).run_name.endswith("_darker-off")
    assert GazeSettings(check_size=False).run_name.endswith("_size-off")


def test_the_fixed_eyeball_is_on_by_default_and_named_when_off():  # DECISIONS 150
    assert GazeSettings().fixed_eyeball
    assert GazeSettings(fixed_eyeball=False).run_name.endswith("_fixed-off")
