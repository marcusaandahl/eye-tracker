"""Issue #23 (E5, DECISIONS 199-201): fixed eyeball vs pye3d as is vs fresh per board.
Seams: the four variants, rows per variant/board/level with failures and pye3d's eyeball
distance, the figure's three panels."""

import pytest

from et_analysis import e5
from et_analysis import experiments as ex
from et_sim.people import simulate_people


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    folders = simulate_people(root, n=2)
    parts = ex.load_participants(root / "participants.json")
    sessions = [ex.SessionData.load(f, parts) for f in folders]
    return sessions, e5.run(sessions, parts)


def test_four_variants():
    names = [v.name for v in e5.VARIANTS]
    assert names == ["as is", "fixed (default)", "fresh per board", "fresh per board, fixed"]
    assert [(v.fixed, v.fresh) for v in e5.VARIANTS] == [(False, False), (True, False), (False, True), (True, True)]


def test_rows_per_variant_board_and_level(run):
    _, result = run
    for v in e5.VARIANTS:
        rows = [r for r in result.rows if r["variant"] == v.name]
        assert {r["level"] for r in rows} == {"session", "person", "pooled"}
        assert {r["distance_m"] for r in rows} == {1.0, 2.0, 3.0}
        assert all(r["median_deg"] < 0.5 and r["failures"] == 0 for r in rows), v.name  # a perfect eye


def test_eyeball_distance_is_where_the_simulated_eye_is(run):
    sessions, result = run
    truth = {s.folder.name: float(sum(x * x for x in ex.load_session(s.folder).info["eye_in_eye_camera_mm"]) ** 0.5)
             for s in sessions}
    for r in result.rows:
        if r["level"] == "session":
            assert r["eyeball_distance_mm"] == pytest.approx(truth[r["session"]], abs=1.0)


def test_figure_has_three_labelled_panels(run):
    _, result = run
    titles = [a.text for a in result.figure.layout.annotations]
    assert any("Error vs distance" in t for t in titles)
    assert any("Failures" in t for t in titles)
    assert any("eyeball" in t.lower() for t in titles)
    assert {v.name for v in e5.VARIANTS} <= {t.name for t in result.figure.data}


def test_signed_errors_per_variant_and_a_lean_panel(run):
    _, result = run
    for r in result.rows:
        assert abs(r["signed_h_deg"]) < 0.5 and abs(r["signed_v_deg"]) < 0.5, r  # a perfect eye
    titles = " ".join(a.text for a in result.figure.layout.annotations if a.text)
    assert "Lean" in titles
