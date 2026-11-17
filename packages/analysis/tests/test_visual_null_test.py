"""Issue #8 seam (DECISIONS 116): `uv run null-test` runs the simulator's null session
through processing and saves one figure per step. What the figures show is checked
by eye; this checks they are written and that the numbers are the null result."""

from et_analysis.null_test import STEP_FIGURES, run_null_test


def test_null_test_writes_the_four_step_figures_and_comes_out_at_zero(tmp_path):
    result = run_null_test(sim_root=tmp_path / "sim", figures_root=tmp_path / "figures", order="solo_1m")

    assert [p.name for p in result.figures] == STEP_FIGURES
    for p in result.figures:
        assert p.parent == tmp_path / "figures" / result.session.name
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and p.stat().st_size > 10_000, p
    assert result.worst_error_known_depth_deg <= 0.1
    assert result.worst_error_at_eye_deg <= 0.1
    assert result.worst_eyeball_centre_mm <= 0.5
