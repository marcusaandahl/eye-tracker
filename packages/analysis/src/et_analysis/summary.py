"""One table: every experiment's headline on the original and the final pipeline (#43, decisions 422, 424).

    uv run experiment-summary [--figures figures/experiments] [--out research/results-summary.md]

Reads the newest `<date>_original` and `<date>_final` run of each experiment (the overnight run,
decision 419) and fills in the claim the experiment's finding makes (F19-F50), pooled over people
(each person once) at 1 / 2 / 3 m where it applies. A run that is missing shows "—"; a results.csv
that cannot be read shows why, so one odd file never stops the table.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable
from pathlib import Path

import numpy as np

Rows = list[dict[str, str]]
PIPELINES = ("original", "final")
D = (1.0, 2.0, 3.0)


def latest_run(root: Path, exp: str, pipeline: str) -> Path | None:
    runs = sorted(p for p in (root / exp).glob(f"*_{pipeline}") if (p / "results.csv").exists())
    return runs[-1] if runs else None


def _rows(folder: Path) -> Rows:
    with open(folder / "results.csv", newline="") as f:
        return list(csv.DictReader(f))


def _f(x: str | float | None) -> float:
    try:
        return float(x)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return float("nan")


def _deg(vals: list[float], digits: int = 2) -> str:
    return " / ".join("—" if not np.isfinite(v) else f"{v:.{digits}f}" for v in vals) + "°"


def _pick(rows: Rows, **match: str) -> Rows:
    return [r for r in rows if all(r.get(k) == v for k, v in match.items())]


def _by_distance(rows: Rows, col: str, dcol: str = "distance_m") -> list[float]:
    out = []
    for d in D:
        vals = [_f(r[col]) for r in rows if _f(r.get(dcol)) == d]
        out.append(vals[0] if vals else float("nan"))
    return out


def _pooled(rows: Rows, col: str) -> float:
    """Median per person, then over people (each person once)."""
    per: dict[str, list[float]] = {}
    for r in rows:
        v = _f(r.get(col))
        if np.isfinite(v):
            per.setdefault(r.get("subject", ""), []).append(v)
    return float(np.median([np.median(v) for v in per.values()])) if per else float("nan")


# --- one function per experiment: its finding's claim, from its results.csv ------------------------------

def _e1(rows: Rows) -> str:
    p = _pick(rows, level="pooled")
    return f"{_deg(_by_distance(p, 'median_deg'))}; {sum(int(_f(r['failures'])) for r in p)} failures"


def _e2(rows: Rows) -> str:
    p = _pick(rows, level="pooled")
    worst: dict[str, list[float]] = {}
    for r in p:
        worst.setdefault(r["switch"], []).append(_f(r["change_deg"]))
    top = sorted(worst, key=lambda s: -float(np.nanmean(worst[s])))[:2]
    parts = [f"{s} off: {_deg(_by_distance(_pick(p, switch=s), 'change_deg'), 1).replace('°', '')} worse" for s in top]
    return "; ".join(parts) + " (°)"


def _crops_or_detectors(col: str, names: tuple[str, ...]) -> Callable[[Rows], str]:
    def f(rows: Rows) -> str:
        p = _pick(rows, level="pooled")
        return "; ".join(f"{n} {_deg(_by_distance(_pick(p, **{col: n}), 'combined_deg'))}" for n in names)
    return f


def _e5(rows: Rows) -> str:
    p = _pick(rows, level="pooled")
    return "; ".join(f"{label} {_deg(_by_distance(_pick(p, variant=v), 'median_deg'))}"
                     for label, v in (("fixed", "fixed (default)"), ("fresh per board", "fresh per board")))


def _e6(rows: Rows) -> str:
    p = _pick(rows, level="pooled", scheme="any targets")
    def at(n: str) -> list[float]:
        r = _pick(p, n=n)
        return [_f(r[0][f"combined_{d:g}m"]) for d in D] if r else [float("nan")] * 3
    best = max((int(_f(r["n"])) for r in p), default=0)
    return f"kappa on 1 target {_deg(at('1'))}; on {best} {_deg(at(str(best)))}"


def _e7a(n: str, method_col: str = "method", extra: dict[str, str] | None = None) -> Callable[[Rows], str]:
    def f(rows: Rows) -> str:
        p = _pick(rows, level="pooled", n=n, **(extra or {}))
        methods = {r[method_col] for r in p if r[method_col] and "calibration recording" not in r[method_col]
                   and r[method_col] != "geometry"}
        geo = _deg(_by_distance(_pick(p, method="geometry"), "combined", "board_m"))
        best = min(methods, key=lambda m: float(np.nanmedian(_by_distance(_pick(p, method=m), "combined", "board_m"))),
                   default=None)
        if best is None:
            return f"geometry {geo}"
        return f"geometry {geo}; best polynomial ({best}) {_deg(_by_distance(_pick(p, method=best), 'combined', 'board_m'))}"
    return f


def _e7b(rows: Rows, extra: dict[str, str] | None = None) -> str:
    p = _pick(rows, level="pooled lobo", **(extra or {}))
    def left_out(method: str) -> list[float]:
        out = []
        for d in D:
            others = " + ".join(f"{x:g}" for x in D if x != d) + " m"
            r = _pick(p, method=method, fit_on=others, left_out_m=str(d))
            out.append(_f(r[0]["combined"]) if r else float("nan"))
        return out
    return f"left-out board, 6-term + depth {_deg(left_out('6-term + depth'), 1)}; without depth {_deg(left_out('6-term'), 1)}"


def _e7c(rows: Rows, extra: dict[str, str] | None = None) -> str:
    p = _pick(rows, level="pooled", method="6-term", **(extra or {}))
    pairs = (("1.0", "2.0"), ("1.0", "3.0"), ("2.0", "1.0"))
    measured = [_f(r[0]["measured"]) if (r := _pick(p, fit_m=a, board_m=b)) else float("nan") for a, b in pairs]
    parallax = [float(np.hypot(_f(r[0]["parallax_h"]), _f(r[0]["parallax_v"]))) if (r := _pick(p, fit_m=a, board_m=b))
                else float("nan") for a, b in pairs]
    return f"6-term at the wrong distance (1→2, 1→3, 2→1 m) {_deg(measured, 1)}; parallax alone {_deg(parallax, 1)}"


def _e7d(rows: Rows) -> str:
    p = _pick(rows, level="pooled", source="real", method="ellipse + size", fit_m="1.0")
    err = _by_distance(p, "combined", "board_m")
    angle = [_f(r["epipolar_angle"]) for r in _pick(rows, level="pooled", source="real")]
    return (f"fitted at 1 m: {_deg(err, 1)} (1: grows away from the fit); angle to the epipolar line "
            f"{min(angle):.0f}–{max(angle):.0f}° (2: predicted ~0)")


def _e7c_pccr(rows: Rows) -> str:
    v = _pick(rows, level="verdict")
    closed = sum(r["closes"] == "True" for r in v)
    pccr = float(np.median([_f(r["pccr_combined"]) for r in v])) if v else float("nan")
    pupil = float(np.median([_f(r["pupil_combined"]) for r in v])) if v else float("nan")
    return f"wrong distance: PCCR {pccr:.1f}° vs pupil {pupil:.1f}° (median of polynomials); gap closed for {closed} of {len(v)}"


def _e7d_pccr(rows: Rows) -> str:
    pairs = (("1.0", "2.0"), ("1.0", "3.0"), ("2.0", "1.0"))
    def err(inp: str) -> list[float]:
        p = _pick(rows, level="pooled", method="6-term", input=inp)
        return [_f(r[0]["combined"]) if (r := _pick(p, fit_m=a, board_m=b)) else float("nan") for a, b in pairs]
    p = _pick(rows, level="pooled", method="6-term", input="pccr")
    parallax = [float(np.hypot(_f(r[0]["parallax_h"]), _f(r[0]["parallax_v"]))) if (r := _pick(p, fit_m=a, board_m=b))
                else float("nan") for a, b in pairs]
    return (f"6-term at the wrong distance (1→2, 1→3, 2→1 m): PCCR {_deg(err('pccr'), 1)}, pupil "
            f"{_deg(err('pupil, glint frames'), 1)}; parallax alone {_deg(parallax, 1)}")


def _e8(rows: Rows) -> str:
    fit = _pick(rows, level="fit, pooled")
    p = _pick(rows, level="pooled")
    shift = _by_distance(p, "shift_deg")
    pred = _by_distance(p, "predicted_deg")
    b = _f(fit[0]["b_fit_mm"]) if fit else float("nan")
    b_rig = _f(p[0]["b_mm"]) if p else float("nan")
    c = _f(fit[0]["c_fit_deg"]) if fit else float("nan")
    return (f"shift at 2 / 3 m {shift[1]:.1f} / {shift[2]:.1f}° (predicted {pred[1]:.1f} / {pred[2]:.1f}°); "
            f"fit b = {b:.0f} mm (rig {b_rig:.0f}), offset c = {c:+.2f}°")


def _e9(rows: Rows) -> str:
    p = _pick(rows, level="pooled", table="middle and bottom rows", image_run="EllSeg crop")
    geo = _by_distance(_pick(p, mapping="geometric, eyeball fixed"), "combined_deg")
    pccr = _by_distance(_pick(p, mapping="PCCR"), "combined_deg")
    return f"EllSeg crop, middle + bottom rows: geometry (fixed eyeball) {_deg(geo, 1)}; PCCR {_deg(pccr, 1)}"


def _e10(rows: Rows) -> str:
    real: dict[str, float] = {}
    for err in {r["error"] for r in rows}:
        mine = [r for r in rows if r["error"] == err and _f(r["distance_m"]) == 2.0]
        target = abs(_f(mine[0]["realistic"])) if mine else float("nan")
        best = min(mine, key=lambda r: abs(abs(_f(r["size"])) - target), default=None)
        if best is not None:
            real[err] = _f(best["median_deg"])
    top = sorted(real, key=lambda e: -real[e])[:2]
    return "alone at the measured size, 2 m: " + "; ".join(f"{e} {real[e]:.2f}°" for e in top)


def _e11(rows: Rows) -> str:
    s = _pick(rows, level="summary")
    share = [_f(r["share_explained"]) * 100 for r in s]
    k = [_f(r["k_to_match"]) for r in s]
    return f"share explained {' / '.join(f'{v:.0f}' for v in share)} %; k to match {' / '.join(f'{v:.1f}' for v in k)}"


def _sizes(rows: Rows) -> str:
    p = {r["error"]: _f(r["measured_sd"]) for r in _pick(rows, level="pooled")}
    return (f"SD between sessions: kappa h / v {p.get('kappa horizontal', float('nan')):.2f} / "
            f"{p.get('kappa vertical', float('nan')):.2f}°; eyeball x / y / z {p.get('eyeball x', float('nan')):.1f} / "
            f"{p.get('eyeball y', float('nan')):.1f} / {p.get('eyeball z', float('nan')):.1f} mm")


def _cal(rows: Rows) -> str:
    shift = _pooled(_pick(rows, test="0 pupil"), "kappa_v_shift_deg")
    offset = _pooled(_pick(rows, test="default"), "offset_c_deg")
    prog = {v: _pooled(_pick(rows, test="5 progressive", variant=v), "error_deg")
            for v in ("start: calibration step", "start: first grid target, no calibration step")}
    return (f"kappa v, calibration recording vs grid {shift:+.2f}°; offset c {offset:+.2f}°; progressive from the "
            f"calibration step / first grid target {prog['start: calibration step']:.2f} / "
            f"{prog['start: first grid target, no calibration step']:.2f}°")


def _pye3d(rows: Rows) -> str:
    today = _pick(rows, level="run", source="real", variant="today")
    v = _pick(rows, level="verdict")
    return (f"eyeball miss today: warm-up {_pooled(today, 'miss_warmup_px'):.0f} px, after "
            f"{_pooled(today, 'miss_after_px'):.0f} px; variants that explain it {sum(r.get('found') == 'True' for r in v)} "
            f"of {len(v)}")


def _remain(rows: Rows) -> str:
    people = _pick(rows, level="person")
    err = float(np.median([_f(r["error_deg"]) for r in people]))
    noise = float(np.median([_f(r["noise_left_deg"]) for r in people]))
    share = [_f(r["position_share"]) * 100 for r in people]
    corr = [_f(r["pattern_correlation"]) for r in _pick(rows, level="people")]
    return (f"per target {err:.2f}°, noise left {noise:.2f}°; pattern by gaze direction {min(share):.0f}–{max(share):.0f} % "
            f"of the rest; between people r = {min(corr):+.2f} … {max(corr):+.2f}")


# name, question, what the headline is, finding, extractor
ROWS: dict[str, tuple[str, str, Callable[[Rows], str]]] = {
    "E1": ("total error, pooled 1 / 2 / 3 m", "F19, F50", _e1),
    "E2": ("the two parts that matter most: error change when turned off, 1 / 2 / 3 m", "F20", _e2),
    "E3": ("crop: combined 1 / 2 / 3 m", "F34", _crops_or_detectors("crop", ("EllSeg crop", "glint crop", "whole image"))),
    "E4": ("detector: combined 1 / 2 / 3 m", "F36", _crops_or_detectors("detector", ("EllSeg", "Hough", "dark blob"))),
    "E5": ("eyeball: fixed vs fresh per board, 1 / 2 / 3 m", "F21", _e5),
    "E6": ("kappa on 1 vs most targets, combined 1 / 2 / 3 m", "F27", _e6),
    "E7a": ("same board, leave one out (N = 8): geometry vs best polynomial", "F30", _e7a("8")),
    "E7b": ("distance as input, board left out (1 / 2 / 3 m)", "F32", _e7b),
    "E7c": ("wrong distance vs parallax", "F31", _e7c),
    "E7d": ("Mardanbegi & Hansen's predictions (1), (2)", "F33", _e7d),
    "E7a-pccr": ("same board, PCCR, leave one out (N = 5)", "F35", _e7a("5", extra={"input": "pccr"})),
    "E7b-pccr": ("distance as input, PCCR", "F35", lambda r: _e7b(r, {"input": "pccr"})),
    "E7c-pccr": ("wrong distance: does PCCR close the gap?", "F35", _e7c_pccr),
    "E7d-pccr": ("Mardanbegi & Hansen with PCCR: wrong distance vs parallax", "F35", _e7d_pccr),
    "E8": ("assume 1 m: shift vs parallax; fitted b and offset", "F22", _e8),
    "E9": ("combinations: geometry vs PCCR", "F39", _e9),
    "E10": ("simulation: largest single errors at the measured size", "F24", _e10),
    "E11": ("simulation with every measured error vs real, 1 / 2 / 3 m", "F26", _e11),
    "SIZES": ("spread between sessions", "F23", _sizes),
    "CAL": ("the calibration recording", "F27–F28", _cal),
    "PYE3D": ("pye3d's eyeball vs the pupil it sees", "F37", _pye3d),
    "REMAIN": ("what the remaining error is", "F49", _remain),
}


def headline(exp: str, folder: Path | None) -> str:
    if folder is None:
        return "—"
    try:
        return ROWS[exp][2](_rows(folder))
    except Exception as e:  # one odd results.csv must not stop the table
        return f"(could not read {folder.name}: {type(e).__name__})"


def table(root: Path) -> str:
    lines = ["| Experiment | Headline | Original | Final | Finding |", "|---|---|---|---|---|"]
    for exp, (what, finding, _) in ROWS.items():
        cells = [headline(exp, latest_run(root, exp, p)) for p in PIPELINES]
        lines.append(f"| {exp} | {what} | {cells[0]} | {cells[1]} | {finding} |")
    return "\n".join(lines)


def write(root: Path, out: Path) -> None:
    runs = {exp: {p: (r.name if (r := latest_run(root, exp, p)) else "—") for p in PIPELINES} for exp in ROWS}
    text = (
        "# Every experiment on the original and the final pipeline\n\n"
        "Generated by `uv run experiment-summary` (#43, decisions 422, 424) from the newest run of each experiment and "
        "pipeline in `figures/experiments/`. Five people (S01–S05, 25 sessions) unless the experiment is simulation "
        "only. Pooled = median per person, then over people. Original = refraction on, pye3d's own gaze; final = "
        "decision 399. Signed errors: + right, + below. The polynomial and PCCR rows (E7a–E7d, E7*-pccr) map the "
        "pupil or glint directly, without the pipeline's gaze, so they match on both except where the eyeball's place "
        "enters (parallax). E10 and E11 are simulations whose error sizes come from each pipeline's SIZES; the simulated eye sits where the final pipeline places S01's eye, 83 mm from the eye camera (decision 428).\n\n"
        + table(root) + "\n\n## Runs read\n\n"
        + "\n".join(f"- {exp}: `{r['original']}`, `{r['final']}`" for exp, r in runs.items()) + "\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)


def main() -> None:
    ap = argparse.ArgumentParser(description="One table of every experiment on both pipelines (#43).")
    ap.add_argument("--figures", type=Path, default=Path("figures/experiments"))
    ap.add_argument("--out", type=Path, default=Path("research/results-summary.md"))
    a = ap.parse_args()
    write(a.figures, a.out)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
