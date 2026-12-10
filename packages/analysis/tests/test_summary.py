"""Issue #43 (decisions 422, 424, Q354, Q356): one table of every experiment's headline on both pipelines.
Seams: which run folder is read, a missing pipeline, the markdown table, each headline's numbers."""

import csv
from pathlib import Path

from et_analysis import summary


def _write(root: Path, exp: str, folder: str, rows: list[dict[str, object]]) -> Path:
    out = root / exp / folder
    out.mkdir(parents=True)
    with open(out / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return out


def _e1_rows(value: float, fails: int) -> list[dict[str, object]]:
    return [{"level": "pooled", "subject": "", "distance_m": d, "median_deg": value + i, "failures": fails}
            for i, d in enumerate((1.0, 2.0, 3.0))]


def test_the_latest_run_of_each_pipeline_is_read(tmp_path):
    _write(tmp_path, "E1", "2026-12-09_220930_final", _e1_rows(9.0, 9))
    newest = _write(tmp_path, "E1", "2026-12-10_080000_final", _e1_rows(3.0, 1))
    _write(tmp_path, "E1", "2026-12-09_222840_original", _e1_rows(4.0, 5))
    assert summary.latest_run(tmp_path, "E1", "final") == newest
    assert summary.latest_run(tmp_path, "E1", "nothing") is None


def test_e1_headline_gives_three_distances_and_failures(tmp_path):
    _write(tmp_path, "E1", "2026-12-10_080000_final", _e1_rows(3.0, 1))
    cell = summary.headline("E1", summary.latest_run(tmp_path, "E1", "final"))
    assert cell == "3.00 / 4.00 / 5.00°; 3 failures"


def test_a_missing_pipeline_is_a_dash_and_the_table_has_every_experiment(tmp_path):
    _write(tmp_path, "E1", "2026-12-10_080000_final", _e1_rows(3.0, 1))
    _write(tmp_path, "E1", "2026-12-10_080000_original", _e1_rows(4.0, 2))
    table = summary.table(tmp_path)
    lines = table.splitlines()
    e1 = next(line for line in lines if line.startswith("| E1 "))
    assert "4.00 / 5.00 / 6.00°; 6 failures" in e1 and "3.00 / 4.00 / 5.00°; 3 failures" in e1
    assert "F50" in e1
    for name in summary.ROWS:
        assert any(line.startswith(f"| {name} ") for line in lines), name
    remain = next(line for line in lines if line.startswith("| REMAIN "))
    assert "| — |" in remain


def test_a_headline_that_cannot_be_read_says_so_instead_of_crashing(tmp_path):
    _write(tmp_path, "E2", "2026-12-10_080000_final", [{"level": "pooled", "unexpected": 1}])
    assert summary.headline("E2", summary.latest_run(tmp_path, "E2", "final")).startswith("(could not read")


def test_the_table_is_written_where_asked(tmp_path):
    _write(tmp_path, "E1", "2026-12-10_080000_final", _e1_rows(3.0, 1))
    out = tmp_path / "summary.md"
    summary.write(tmp_path, out)
    text = out.read_text()
    assert text.startswith("# ") and "| E1 " in text


def test_e10_takes_each_error_at_the_size_nearest_its_measured_one(tmp_path):
    rows = []
    for err, real, sizes in (("kappa horizontal", 0.83, (0.5, 0.75, 1.0)), ("target offset", 12.0, (-12.0, 12.0))):
        for s in sizes:
            rows.append({"error": err, "unit": "°", "size": s, "distance_m": 2.0, "median_deg": abs(s), "realistic": real})
    _write(tmp_path, "E10", "2026-12-10_080000_final", rows)
    cell = summary.headline("E10", summary.latest_run(tmp_path, "E10", "final"))
    assert cell.startswith("alone at the measured size, 2 m: target offset 12.00°; kappa horizontal 0.75°")
