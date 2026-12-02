"""Issue #22 (E2, DECISIONS 194-197): one component at a time. Seams: the switch list,
the change vs the default (0 when nothing changes), switches without their image stage
skipped and said so, the figure's rows."""

import pytest

from et_analysis import e2
from et_analysis import experiments as ex
from et_core.gaze import GazeSettings
from et_sim.people import simulate_people


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    parts = ex.load_participants((folders := simulate_people(root, n=2))[0].parent / "participants.json")
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    return sessions, e2.run(sessions, parts)


def test_the_eight_switches_each_flip_one_setting():
    base = GazeSettings()
    assert [s.name for s in e2.SWITCHES] == ["refraction", "undistortion", "lens centre", "square pixels", "crop",
                                            "pupil check: darker", "pupil check: size", "fixed eyeball"]
    for s in e2.SWITCHES:
        flipped = s.apply(base)
        assert flipped != base and s.apply(flipped) == base  # flips exactly one thing, both ways


def test_rows_give_the_change_per_switch_board_and_level(run):
    sessions, result = run
    rows = [r for r in result.rows if r["switch"] == "pupil check: darker"]  # the simulator has no contrast: no change
    assert {r["level"] for r in rows} == {"session", "person", "pooled"}
    assert all(r["change_deg"] == pytest.approx(0, abs=1e-9) and r["failures_change"] == 0 for r in rows)
    assert all("kappa_change_h_deg" in r and "kappa_change_v_deg" in r for r in rows)


def test_switches_without_their_image_stage_are_skipped_and_listed(run):
    _, result = run
    switched = {r["switch"] for r in result.rows}
    assert "undistortion" not in switched and "crop" not in switched  # no such image stage in a simulated session
    assert "refraction" in switched and "lens centre" in switched
    assert "undistortion" in result.about and "skipped" in result.about.lower()


def test_figure_has_a_row_per_switch_and_a_zero_line(run):
    _, result = run
    labels = {y for t in result.figure.data for y in (t.y or []) if isinstance(y, str)}
    assert any("<b>refraction</b>" in label and "lean: right" in label for label in labels)
    assert any("<b>lens centre</b>" in label for label in labels)
    assert any(s.x0 == 0 for s in result.figure.layout.shapes)


def test_signed_changes_are_reported(run):
    _, result = run
    for r in result.rows:
        assert "signed_h_change_deg" in r and "signed_v_change_deg" in r
        if r["switch"] == "pupil check: darker":
            assert r["signed_h_change_deg"] == pytest.approx(0, abs=1e-9)
