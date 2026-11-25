"""3D view of a processed simulated session (issue #11, PRD 04 story 6, DECISIONS 117).

    uv run view-3d data/sim/<session>          (also written by uv run null-test)
    uv run view-3d data/sessions/<session>     real session: the eye as pye3d measured it (Q76)

Simulated sessions use the truth for the eye; real ones use what processing
measured (pye3d's median eyeball centre, the line of sight at the calibration
target, and the optical axis from it minus kappa).

An interactive page, figures/<session>/3d_view.html: rotate, zoom, and use the
camera icon in its toolbar to save a report-quality PNG of the current view.
Shows, in the level rig frame (x right, forward, up; mm): the eyeball, pupil,
optical axis and line of sight, both cameras as view pyramids from their K, every
target at its tag size, and the median gaze ray per target. A slider steps
through the targets and highlights one ray at a time.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from numpy.typing import ArrayLike
import plotly.graph_objects as go
from et_core.gaze import GazeSettings
from et_core.kappa import direction, fick_angles
from et_core.lens import LensCalibration
from et_core.named_types import Direction, PointMM, Rotation, Vector3Like
from et_core.rig_geometry import RigGeometry
from et_core.session import Session, load_session

EYE_RADIUS_MM = 12.0
PUPIL_DISTANCE_MM = 10.39  # pye3d's eyeball centre -> pupil centre
PUPIL_RADIUS_MM = 2.0
AXIS_LENGTH_MM = 60.0
PYRAMID_DEPTH_MM = 60.0
Row = Mapping[str, Any]
"""A gaze, eyeball or truth row: read from a CSV (text) or made in memory (numbers);
_vec turns either into numbers."""

BOARD_COLOURS: dict[float, str] = {0.5: "#9467bd", 1.0: "#1f77b4", 2.0: "#2ca02c", 3.0: "#ff7f0e"}
PNG_EXPORT = {"toImageButtonOptions": {"format": "png", "filename": "3d_view", "scale": 3}}


def _show(p: ArrayLike) -> np.ndarray:
    """One point (3,) or N points (N, 3), rig frame (x right, y down, z forward) -> display (x right, y forward, z up)."""
    p = np.atleast_2d(np.asarray(p, float))
    return np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])


def _line(points: ArrayLike, name: str, colour: str, width: float = 3, dash: str | None = None,
          legend: bool = True) -> go.Scatter3d:
    q = _show(points)
    return go.Scatter3d(x=q[:, 0], y=q[:, 1], z=q[:, 2], mode="lines", name=name, showlegend=legend,
                        line={"color": colour, "width": width, "dash": dash}, hoverinfo="name")


def _rows(path: Path) -> list[dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _vec(r: Row, prefix: str) -> np.ndarray:
    return np.array([float(r[f"{prefix}_{a}"]) for a in "xyz"])


def _sphere(centre: PointMM, radius: float, name: str) -> go.Surface:
    u, v = np.mgrid[0:2 * np.pi:30j, 0:np.pi:15j]
    pts = np.stack([np.cos(u) * np.sin(v), np.sin(u) * np.sin(v), np.cos(v)], -1).reshape(-1, 3) * radius + centre
    q = _show(pts).reshape(30, 15, 3)
    return go.Surface(x=q[..., 0], y=q[..., 1], z=q[..., 2], name=name, showscale=False, opacity=0.35,
                      colorscale=[[0, "#dddddd"], [1, "#dddddd"]], showlegend=True, hoverinfo="name")


def _circle(centre: PointMM, normal: Direction, radius: float, n: int = 40) -> np.ndarray:
    normal = normal / np.linalg.norm(normal)
    a = np.cross(normal, [0.0, 1.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(normal, a)
    t = np.linspace(0, 2 * np.pi, n)
    return centre + radius * (np.outer(np.cos(t), a) + np.outer(np.sin(t), b))


def _camera(lens: LensCalibration, origin: PointMM, R: Rotation, name: str, colour: str) -> go.Scatter3d:
    """A view pyramid: the lens tip and the four image corners at PYRAMID_DEPTH_MM."""
    w, h = lens.resolution
    Kinv = np.linalg.inv(lens.K)
    corners = [R @ (Kinv @ [u, v, 1.0]) * PYRAMID_DEPTH_MM + origin for u, v in ((0, 0), (w, 0), (w, h), (0, h))]
    o = np.asarray(origin, float)
    path = [o, corners[0], corners[1], o, corners[2], corners[3], o, corners[0], corners[1], corners[2], corners[3],
            corners[0]]
    return _line(path, name, colour, width=4)


def eye_pose(s: Session, gaze: Sequence[Row], eyeball: Sequence[Row], kappa: Mapping[str, float],
             truth: Sequence[Row] | None) -> tuple[PointMM, Direction, Direction]:
    """Eyeball centre, optical axis and line of sight at the calibration target (level rig frame).
    Simulated (truth given): the true eye. Real (Q76): what processing measured."""
    geo = RigGeometry.from_rig(s.require_rig())
    cal = next(g for g in s.segments if g.is_calibration)
    if truth:
        eye = geo.scene_origin + geo.scene_R @ _vec(truth[0], "eye")
        t_mid = (cal.start + cal.end) / 2
        at_cal = min(truth, key=lambda r: abs(float(r["t"]) - t_mid))
        return eye, geo.scene_R @ _vec(at_cal, "optical"), geo.scene_R @ _vec(at_cal, "sight")
    ready = [r for r in eyeball if str(r["warmed_up"]) == "True"]
    eye = geo.scene_origin + geo.scene_R @ np.median([_vec(r, "eye") for r in ready], axis=0)
    sight = geo.scene_R @ np.median([_vec(r, "sight") for r in gaze if int(r["step"]) == cal.step], axis=0)
    sight /= np.linalg.norm(sight)
    h, v = fick_angles(sight)
    optical = direction(h - float(kappa["horizontal_deg"]), v - float(kappa["vertical_deg"]))  # kappa taken back off
    return eye, optical, sight


def build_3d_view(session_folder: Path, run_dir: Path) -> go.Figure:
    """From a processed run on disk."""
    s = load_session(session_folder)
    run_dir = Path(run_dir)
    truth_file = Path(session_folder) / "truth.csv"
    gaze = _rows(run_dir / "gaze.csv")
    eye, optical, sight = eye_pose(s, gaze, _rows(run_dir / "eyeball.csv"),
                                   json.loads((run_dir / "kappa.json").read_text()),
                                   _rows(truth_file) if truth_file.exists() else None)
    return figure_3d(s, gaze, eye, optical, sight)


def gaze_rays(s: Session, gaze: Sequence[Row], prefix: str, colour: str) -> list[go.Scatter3d]:
    """Another session's median gaze ray per target, named '<prefix>gaze N', one colour,
    and one legend entry '<prefix>gaze rays' that shows or hides them all (compared
    sessions in the explorer, DECISIONS 133)."""
    geo = RigGeometry.from_rig(s.require_rig())
    by_tag: dict[int, list[Row]] = {}
    for r in gaze:
        by_tag.setdefault(int(r["tag_id"]), []).append(r)
    out = [go.Scatter3d(x=[None], y=[None], z=[None], mode="lines", name=f"{prefix}gaze rays",
                        line={"color": colour, "width": 2}, legendgroup=prefix, hoverinfo="skip")]
    for tag in sorted(by_tag):
        rows = by_tag[tag]
        start = geo.scene_origin + geo.scene_R @ np.median([_vec(r, "eye") for r in rows], axis=0)
        hit = geo.scene_origin + geo.scene_R @ np.median([_vec(r, "known") for r in rows], axis=0)
        line = _line([start, hit], f"{prefix}gaze {tag}", colour, 2, legend=False)
        line.update(legendgroup=prefix)
        out.append(line)
    return out


def figure_3d(s: Session, gaze: Sequence[Row], eye: PointMM, optical: Direction, sight: Direction) -> go.Figure:
    """The 3D view from gaze rows in memory (also used by the explorer, DECISIONS 129)."""
    geo = RigGeometry.from_rig(s.require_rig())

    def to_rig(p: Vector3Like) -> PointMM:
        return geo.scene_origin + geo.scene_R @ np.asarray(p, float)

    traces = [
        _sphere(eye, EYE_RADIUS_MM, "eyeball"),
        _line(_circle(eye + PUPIL_DISTANCE_MM * optical, optical, PUPIL_RADIUS_MM), "pupil", "black", 5),
        _line([eye, eye + AXIS_LENGTH_MM * optical], "optical axis (calibration target)", "black", 3, "dash"),
        _line([eye, eye + AXIS_LENGTH_MM * sight], "line of sight (calibration target)", "#d62728", 3),
        _camera(s.eye_lens, geo.eye_origin, geo.eye_R, "eye camera", "#d62728"),
        _camera(s.scene_lens, geo.scene_origin, geo.scene_R, "scene camera", "#8c564b"),
    ]

    by_tag: dict[int, list[Row]] = {}
    for r in gaze:
        by_tag.setdefault(int(r["tag_id"]), []).append(r)
    distance = {g.tag_id: g.distance_m for g in s.segments if g.tag_id is not None and g.distance_m is not None}
    tag_sizes = s.tag_sizes
    if tag_sizes is None:
        raise SystemExit(f"No tags.json in {s.folder}")
    tags = sorted(by_tag)
    for tag in tags:  # targets: squares at tag size, facing the scene camera
        rows = by_tag[tag]
        c = np.median([_vec(r, "target") for r in rows], axis=0)
        h = tag_sizes.measured_mm(tag) / 2
        square = [to_rig(c + [dx, dy, 0]) for dx, dy in ((-h, -h), (h, -h), (h, h), (-h, h), (-h, -h))]
        traces.append(_line(square, f"target {tag}", BOARD_COLOURS.get(distance[tag], "grey"), 4, legend=False))
    first_ray = len(traces)
    for tag in tags:
        rows = by_tag[tag]
        start = to_rig(np.median([_vec(r, "eye") for r in rows], axis=0))
        hit = to_rig(np.median([_vec(r, "known") for r in rows], axis=0))
        traces.append(_line([start, hit], f"gaze {tag}", BOARD_COLOURS.get(distance[tag], "grey"), 2, legend=False))

    fig = go.Figure(traces)
    ray_idx = list(range(first_ray, len(traces)))
    # a dropdown, not a slider: 27-36 target labels crowd a slider (DECISIONS 135)
    steps = [{"label": "gaze rays: all", "method": "restyle",
              "args": [{"line.width": [2] * len(tags), "opacity": [1] * len(tags)}, ray_idx]}]
    for k, tag in enumerate(tags):
        steps.append({"label": f"gaze ray: tag {tag} ({distance[tag]:g} m)", "method": "restyle",
                      "args": [{"line.width": [8 if i == k else 1 for i in range(len(tags))],
                                "opacity": [1 if i == k else 0.25 for i in range(len(tags))]}, ray_idx]})
    fig.update_layout(
        title=f"{s.folder.name}: eye, cameras, targets and gaze rays (level rig frame, mm)",
        scene={"aspectmode": "data", "xaxis_title": "right (mm)", "yaxis_title": "forward (mm)",
               "zaxis_title": "up (mm)"},
        updatemenus=[{"buttons": steps, "direction": "down", "active": 0, "x": 0, "y": 1, "xanchor": "left",
                      "yanchor": "top", "showactive": True}],
        legend={"orientation": "h", "x": 0, "y": 0, "yanchor": "top"}, margin={"l": 0, "r": 0, "t": 40, "b": 0},
    )
    return fig


def save_3d_view(fig: go.Figure, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "3d_view.html"
    fig.write_html(path, include_plotlyjs=True, config=PNG_EXPORT)  # self-contained: opens offline
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="a processed session (simulated or real)")
    parser.add_argument("--run", help="which processed run (a folder in <session>/processed/); default: the "
                                      "default run (refraction on for real sessions, off for simulated)")
    a = parser.parse_args()
    simulated = bool(load_session(a.folder).info.get("simulated"))
    run = a.folder / "processed" / (a.run or GazeSettings(refraction=not simulated).run_name)
    if not (run / "gaze.csv").exists():
        raise SystemExit(f"Not processed yet ({run.name}): uv run process-session {a.folder}"
                         + (" --no-refraction" if simulated else ""))
    print(f"wrote {save_3d_view(build_3d_view(a.folder, run), Path('figures') / a.folder.name)}")


if __name__ == "__main__":
    main()
