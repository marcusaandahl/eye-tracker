"""The report figures for a session (issue #7, DECISIONS 126, 151).

    uv run report-figures data/sessions/<session> [more sessions...]

Writes figures/<session>/report/ (overwritten each run):
- error_vs_distance.png  the explorer's graph (DECISIONS 126): the default pipeline, plus
                         one line per switch flipped: refraction, lens centre, fixed eyeball
- per_target.png         each target's error, by grid position, per board
- grid_position.png      per board: the centre target, the 4 edge targets, the 4 corners
- parallax.png           the parallax check: how far "assume 1 m" moves the gaze point,
                         against b × |1/d − 1/1 m|; and the signed vertical errors, since
                         parallax adds to (or cancels) an error that is already there
- summary.csv            per switch and board: kappa, median and worst error
- grid_position.csv, parallax.csv  the numbers behind those two figures

Parallax: the scene camera sits b mm from the eye. A gaze point put at 1 m instead of
its true depth d lies on the right line of sight, but the scene camera sees it from the
side: off by about b × |1/d − 1/1 m| radians (exact: the angle, seen from the scene
camera, between the target and the point at 1 m on the line from the eye to it).
Zero at 1 m, where kappa is fitted.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import replace
from pathlib import Path
from typing import Mapping, Sequence, TypedDict

import numpy as np
import plotly.graph_objects as go
from et_core.gaze import ErrorKey, Evaluation, GazeSettings, evaluate, track_eye
from et_core.named_types import Vector3Like
from plotly.subplots import make_subplots

from et_analysis.explorer import (BOARD_COLOURS, _boards, _target_rows, _write_png, figure_error_vs_distance,
                                  figure_per_target)

GROUPS: dict[str, tuple[int, ...]] = {"centre": (4,), "edges": (1, 3, 5, 7), "corners": (0, 2, 6, 8)}  # grid positions
KNOWN: ErrorKey = "error_known_depth_deg"
ASSUME: ErrorKey = "error_assume_1m_deg"


class ParallaxRow(TypedDict):
    """One board in the parallax check (a row of parallax.csv). Angles in degrees, medians of the targets."""

    distance_m: float
    depth_mm: float  # the targets' median depth, scene frame
    b_mm: float  # eye to scene camera, across the line of sight
    predicted_deg: float  # parallax, exact per target
    approx_deg: float  # b × |1/d − 1/1 m|
    shift_deg: float  # measured: how far "assume 1 m" moves the gaze point
    measured_deg: float  # "assume 1 m" error minus known-depth error (sizes)
    known_down_deg: float  # signed vertical error at known depth, + = below the target
    known_right_deg: float  # signed horizontal error at known depth, + = right of the target (DECISION 222)
    assume_1m_right_deg: float  # the same, assuming 1 m
    assume_1m_down_deg: float  # the same, assuming 1 m
    known_deg: float
    assume_1m_deg: float


def _num(v: float | None) -> float:
    """A result value as a number: NaN where there is none."""
    return np.nan if v is None else float(v)


def variant_evaluations(folder: Path, base: GazeSettings = GazeSettings()) -> dict[str, Evaluation]:
    """The base pipeline, then each switch flipped on its own."""
    variants = {
        "default": base,
        f"refraction {'off' if base.refraction else 'on'}": replace(base, refraction=not base.refraction),
        f"lens centre {'off' if base.lens_centre_correction else 'on'}":
            replace(base, lens_centre_correction=not base.lens_centre_correction),
        f"fixed eyeball {'off' if base.fixed_eyeball else 'on'}": replace(base, fixed_eyeball=not base.fixed_eyeball),
    }
    return {name: evaluate(track_eye(folder, s)) for name, s in variants.items()}


def grid_groups(ev: Evaluation, key: ErrorKey = KNOWN) -> dict[float, dict[str, float]]:
    """Per board: the median error of the centre target, the edge targets and the corners."""
    out = {}
    for d in _boards(ev):
        err = {r["grid_pos"]: _num(r[key]) for r in _target_rows(ev) if r["distance_m"] == d}
        out[d] = {g: float(np.nanmedian([err.get(p, np.nan) for p in pos])) for g, pos in GROUPS.items()}
    return out


def parallax_table(ev: Evaluation) -> list[ParallaxRow]:
    """Per board (medians of its targets): the measured 'assume 1 m' error minus the
    known-depth error; the parallax predicted exactly for each target (median eye position,
    scene frame); and the approximation b × |1/d − 1/1 m|, with b the eye's distance from
    the scene camera across the line of sight and d the target depth."""
    eye = np.median([[g["eye_x"], g["eye_y"], g["eye_z"]] for g in ev.gaze_rows], axis=0)
    b = float(np.hypot(eye[0], eye[1]))

    def exact(target: Vector3Like) -> float:
        t = np.asarray(target, float)
        at_1m = eye + (t - eye) * (1000.0 - eye[2]) / (t[2] - eye[2])
        cos = np.dot(t, at_1m) / np.linalg.norm(t) / np.linalg.norm(at_1m)
        return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))

    rows: list[ParallaxRow] = []
    for d in _boards(ev):
        targets = [r for r in _target_rows(ev) if r["distance_m"] == d and r["target_z"] is not None]
        depth = float(np.median([_num(r["target_z"]) for r in targets]))
        gap = [_num(r[ASSUME]) - _num(r[KNOWN]) for r in targets]
        gap = [x for x in gap if np.isfinite(x)]
        steps = {r["step"] for r in targets}
        g = [x for x in ev.gaze_rows if x["step"] in steps]
        known = np.array([[x["known_x"], x["known_y"], x["known_z"]] for x in g])
        at_1m = np.array([[x["assume1m_x"], x["assume1m_y"], x["assume1m_z"]] for x in g])
        target = np.array([[x["target_x"], x["target_y"], x["target_z"]] for x in g])
        cos = np.sum(known * at_1m, axis=1) / np.linalg.norm(known, axis=1) / np.linalg.norm(at_1m, axis=1)

        def right(p: np.ndarray) -> np.ndarray:  # signed horizontal angle from the target; + = right
            return np.degrees(np.arctan2(p[:, 0], p[:, 2]) - np.arctan2(target[:, 0], target[:, 2]))

        def down(p: np.ndarray) -> np.ndarray:  # p: (N, 3) points  # signed vertical angle from the target, seen from the scene camera; + = below
            return np.degrees(np.arctan2(p[:, 1], p[:, 2]) - np.arctan2(target[:, 1], target[:, 2]))
        rows.append({"distance_m": d, "depth_mm": depth, "b_mm": b,
                     "predicted_deg": 0.0 if d == 1.0 else float(np.median(
                         [exact((_num(r["target_x"]), _num(r["target_y"]), _num(r["target_z"]))) for r in targets])),
                     "approx_deg": float(np.degrees(b * abs(1 / depth - 1 / 1000))),
                     "shift_deg": float(np.median(np.degrees(np.arccos(np.clip(cos, -1, 1))))),
                     "measured_deg": float(np.median(gap)) if gap else np.nan,
                     "known_down_deg": float(np.median(down(known))),
                     "known_right_deg": float(np.median(right(known))),
                     "assume_1m_right_deg": float(np.median(right(at_1m))),
                     "assume_1m_down_deg": float(np.median(down(at_1m))),
                     "known_deg": float(np.nanmedian([_num(r[KNOWN]) for r in targets])),
                     "assume_1m_deg": float(np.nanmedian([_num(r[ASSUME]) for r in targets]))})
    return rows


def figure_grid_groups(ev: Evaluation) -> go.Figure:
    groups, pale = grid_groups(ev), grid_groups(ev, ASSUME)
    fig = go.Figure()
    for d, g in groups.items():
        fig.add_trace(go.Bar(x=list(GROUPS), y=list(g.values()), name=f"{d:g} m known depth",
                             marker_color=BOARD_COLOURS.get(d, "grey")))
        fig.add_trace(go.Bar(x=list(GROUPS), y=list(pale[d].values()), name=f"{d:g} m assume 1 m",
                             marker_color=BOARD_COLOURS.get(d, "grey"), opacity=0.4))
    fig.update_layout(title="Error by grid position (median: centre target, 4 edge targets, 4 corners)",
                      barmode="group", yaxis_title="error (°)", legend={"orientation": "h", "y": -0.15})
    return fig


def figure_parallax(ev: Evaluation) -> go.Figure:
    t = parallax_table(ev)
    d = [r["distance_m"] for r in t]
    fig = make_subplots(1, 2, horizontal_spacing=0.1, subplot_titles=[
        "how far 'assume 1 m' moves the gaze point", "vertical error, signed (+ = below the target)"])
    for trace in [
        go.Scatter(x=d, y=[r["predicted_deg"] for r in t], name="predicted parallax (exact, per target)",
                   mode="lines+markers", line={"dash": "dash", "color": "#444444"}),
        go.Scatter(x=d, y=[r["approx_deg"] for r in t], name=f"b × |1/d − 1/1 m|, b = {t[0]['b_mm']:.0f} mm",
                   mode="lines", line={"dash": "dot", "color": "#999999"}),
        go.Scatter(x=d, y=[r["shift_deg"] for r in t], name="measured move of the gaze point",
                   mode="lines+markers", line={"color": "#d62728"}),
        go.Scatter(x=d, y=[r["measured_deg"] for r in t], name="'assume 1 m' error minus known-depth error (sizes)",
                   mode="lines+markers", line={"color": "#ff9896"}),
    ]:
        fig.add_trace(trace, 1, 1)
    for key, name, dash in (("known_down_deg", "known depth", None), ("assume_1m_down_deg", "assume 1 m", "dash")):
        fig.add_trace(go.Scatter(x=d, y=[r[key] for r in t], name=f"vertical error: {name}", mode="lines+markers",
                                 line={"color": "#1f77b4", "dash": dash}), 1, 2)
    fig.add_hline(y=0, line_color="#999999", row=1, col=2)  # pyright: ignore[reportArgumentType]  # plotly's types say str
    fig.update_xaxes(title_text="target distance (m)")
    fig.update_yaxes(title_text="degrees", row=1, col=1)
    fig.update_layout(title="Parallax check (medians per board)", legend={"orientation": "h", "y": -0.25})
    return fig


def _write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def save_report(folder: Path, figures_root: Path = Path("figures"), base: GazeSettings = GazeSettings()) -> Path:
    folder = Path(folder)
    evs = variant_evaluations(folder, base)
    ev = evs["default"]
    out = Path(figures_root) / folder.name / "report"
    out.mkdir(parents=True, exist_ok=True)
    figures = {
        "error_vs_distance": figure_error_vs_distance(ev, [(n, e) for n, e in evs.items() if n != "default"]),
        "per_target": figure_per_target(ev),
        "grid_position": figure_grid_groups(ev),
        "parallax": figure_parallax(ev),
    }
    for name, fig in figures.items():
        fig.update_layout(title=f"{folder.name}: {fig.layout['title']['text']}")
        _write_png(fig, out / f"{name}.png")
    summary: list[dict[str, object]] = []
    for name, e in evs.items():
        for d in _boards(e):
            vals = [_num(r[KNOWN]) for r in _target_rows(e) if r["distance_m"] == d]
            summary.append({"variant": name, "distance_m": d, "kappa_h_deg": e.kappa.horizontal_deg,
                            "kappa_v_deg": e.kappa.vertical_deg, "median_known_deg": float(np.nanmedian(vals)),
                            "worst_known_deg": float(np.nanmax(vals)),
                            "median_assume_1m_deg": float(np.nanmedian(
                                [_num(r[ASSUME]) for r in _target_rows(e) if r["distance_m"] == d])),
                            "targets_missing": int(sum(not np.isfinite(v) for v in vals))})
    _write_csv(out / "summary.csv", summary)
    _write_csv(out / "parallax.csv", parallax_table(ev))
    _write_csv(out / "grid_position.csv", [{"distance_m": d, **g} for d, g in grid_groups(ev).items()])
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="+", type=Path)
    for folder in parser.parse_args().folders:
        print(f"wrote {save_report(folder)}")


if __name__ == "__main__":
    main()
