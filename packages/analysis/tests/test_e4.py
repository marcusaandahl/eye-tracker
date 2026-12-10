"""Issue #35 (E4, DECISIONS 291-295): EllSeg next to the non-ML detectors. A simulated session's image run is copied
to stand in for the Hough and blob runs: the seams are the bookkeeping (error per detector and board in all three
directions, dropped frames, failures), not the detectors (tested in et_real's test_simple_detectors)."""

import shutil

import pytest

import et_analysis.experiments as ex
from et_analysis import e4
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM1_full", order="solo_full",
                              kappa_deg=(3.0, -1.0), subject="SIM1")
    base = folder / "processed" / "images_undistort-on"
    for name in ("images_undistort-on_detector-hough", "images_undistort-on_detector-blob"):
        shutil.copytree(base, folder / "processed" / name)
    return e4.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))


def test_error_per_detector_and_board_in_all_three_directions(result):
    rows = [r for r in result.rows if r["level"] == "pooled"]
    assert {(r["detector"], r["distance_m"]) for r in rows} == {(d, b) for d in e4.DETECTORS for b in (1.0, 2.0, 3.0)}
    for r in rows:
        assert {"combined_deg", "signed_h_deg", "signed_v_deg", "dropped_share", "failures"} <= set(r)
        assert r["combined_deg"] < 0.5


def test_a_missing_run_is_left_out_and_said(tmp_path):
    folder = simulate_session(tmp_path / "2026-01-01_000002_SIM2_full", order="solo_full", subject="SIM2")
    out = e4.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))
    assert {r["detector"] for r in out.rows if r["level"] == "pooled"} == {"EllSeg"}
    assert "Missing image runs" in out.about


def test_a_run_that_cannot_be_calibrated_is_counted_not_a_crash(tmp_path, monkeypatch):
    """A detector that finds no usable pupil at the calibration target: kappa can't be fitted. The session is
    reported as failed for that detector, and the experiment goes on (decisions 156, 227)."""
    folder = simulate_session(tmp_path / "2026-01-01_000003_SIM3_full", order="solo_full", subject="SIM3")
    base = folder / "processed" / "images_undistort-on"
    shutil.copytree(base, folder / "processed" / "images_undistort-on_detector-hough")
    from et_analysis import e3
    real = e3.evaluate

    def fake(tr, *a, **k):
        if tr.settings.detector == "hough":
            raise SystemExit("No calibration target's tag or pupil was usable: kappa can't be measured.")
        return real(tr, *a, **k)
    monkeypatch.setattr(e3, "evaluate", fake)
    out = e4.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))
    assert "Hough" not in {r["detector"] for r in out.rows if r["level"] == "pooled"}
    assert any(r["level"] == "failed" and r["detector"] == "Hough" for r in out.rows)
    assert "could not be calibrated" in out.about


# --- #43 (decision 295, 425): per person, the dark iris shown separately ----------------------------------------

@pytest.fixture(scope="module")
def two_people(tmp_path_factory):
    root = tmp_path_factory.mktemp("two")
    sessions = []
    for name, subject in (("2026-01-01_000011_SIMA_full", "SIMA"), ("2026-01-01_000012_SIMD_full", "SIMD")):
        folder = simulate_session(root / name, order="solo_full", kappa_deg=(3.0, -1.0), subject=subject)
        base = folder / "processed" / "images_undistort-on"
        for run in ("images_undistort-on_detector-hough", "images_undistort-on_detector-blob"):
            shutil.copytree(base, folder / "processed" / run)
        sessions.append(folder)
    parts = ex.Participants({"SIMD": {"dark_iris": True}})
    return e4.run([ex.SessionData.load(f, parts) for f in sessions], parts)


def test_every_person_has_rows_per_detector_and_board(two_people):
    rows = [r for r in two_people.rows if r["level"] == "person"]
    assert {(r["detector"], r["subject"], r["distance_m"]) for r in rows} == {
        (d, s, b) for d in e4.DETECTORS for s in ("SIMA", "SIMD") for b in (1.0, 2.0, 3.0)}
    dark = {r["dark_iris"] for r in rows if r["subject"] == "SIMD"}
    assert dark == {True}
    assert all(r["sessions"] == 1 and r["sessions_failed"] == 0 for r in rows)


def test_pooled_without_the_dark_iris_leaves_that_person_out(two_people):
    rows = [r for r in two_people.rows if r["level"] == "pooled without dark iris"]
    person = {(r["detector"], r["distance_m"]): r["combined_deg"] for r in two_people.rows
              if r["level"] == "person" and r["subject"] == "SIMA"}
    assert {(r["detector"], r["distance_m"]) for r in rows} == set(person)
    for r in rows:
        assert r["combined_deg"] == pytest.approx(person[(r["detector"], r["distance_m"])])


def test_the_figure_has_a_per_person_panel_naming_the_dark_iris(two_people):
    titles = [a.text for a in two_people.figure.layout.annotations]
    assert any(t.startswith("5. Per person") for t in titles)
    xs = {x for t in two_people.figure.data if t.type == "bar" and t.xaxis == "x5" for x in t.x}
    assert "SIMD (dark iris)" in xs and "SIMA" in xs
    assert "waits for the five people" not in two_people.about


def test_a_person_whose_runs_cannot_be_calibrated_is_counted(tmp_path, monkeypatch):
    folder = simulate_session(tmp_path / "2026-01-01_000013_SIMF_full", order="solo_full", subject="SIMF")
    base = folder / "processed" / "images_undistort-on"
    shutil.copytree(base, folder / "processed" / "images_undistort-on_detector-hough")
    from et_analysis import e3
    real = e3.evaluate

    def fake(tr, *a, **k):
        if tr.settings.detector == "hough":
            raise SystemExit("No calibration target's tag or pupil was usable: kappa can't be measured.")
        return real(tr, *a, **k)
    monkeypatch.setattr(e3, "evaluate", fake)
    out = e4.run([ex.SessionData.load(folder, ex.Participants({}))], ex.Participants({}))
    failed = [r for r in out.rows if r["level"] == "person" and r["detector"] == "Hough"]
    assert failed and all(r["sessions"] == 0 and r["sessions_failed"] == 1 for r in failed)


def test_the_title_sits_above_the_legend(two_people):
    lay = two_people.figure.layout
    assert lay.title.yref == "container" and lay.title.yanchor == "top" and lay.legend.y > 1
