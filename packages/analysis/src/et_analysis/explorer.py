"""The interactive explorer (issue #15, ADR 0007, DECISIONS 121–131).

    uv run explorer                         the newest session; pick others in the page
    uv run explorer data/sessions/<session> open this one first

A local Dash app in the browser: a session picker (one main session, any others to
compare) and knob sliders on the left; the 3D view, the eye camera's view, error vs
distance and per-target errors. Moving a knob re-runs
everything after pye3d in memory (et_core.gaze.evaluate); nothing in the session
folder is written. "Save snapshot" writes the knob values and the graphs to a new
figures/<session>/explorer/<date_time>/.

The figures come from one pure function, `explorer_figures` (DECISIONS 129);
the Dash part only wires sliders to it.
"""

from __future__ import annotations

import csv
import json
import threading
from dataclasses import asdict
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence, TypedDict

import kaleido
import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from et_core.gaze import ErrorKey, Evaluation, EyeTrack, GazeSettings, Knobs, ResultRow, evaluate, track_eye
from et_core.rig_geometry import RigGeometry
from plotly.subplots import make_subplots

from et_analysis.view_3d import BOARD_COLOURS, eye_pose, figure_3d, gaze_rays

if TYPE_CHECKING:  # only for the type names; dash itself is imported where the app is built
    from dash import Dash
    from dash.development.base_component import Component


class BoardHeadline(TypedDict):
    distance_m: float
    known_deg: float  # median error of the board's targets at known depth
    assume_1m_deg: float  # the same, assuming 1 m


class Headline(TypedDict):
    """The numbers to read first, above the knobs (DECISIONS 135)."""

    kappa_h_deg: float
    kappa_v_deg: float
    boards: list[BoardHeadline]

FIGURES: list[str] = ["view_3d", "error_vs_distance", "per_target", "eye_camera"]
REFERENCE_DEG = 0.5  # the ±0.5° band (PRD 04)
COMPARE_COLOURS: list[str] = ["#7f7f7f", "#e377c2", "#17becf", "#bcbd22", "#8c564b", "#9467bd"]  # one per compared session
PNG_SIZE: dict[str, int] = {"width": 1200, "height": 800, "scale": 2}
pio.defaults.mathjax = False  # pyright: ignore[reportAttributeAccessIssue]  # None would fetch MathJax from a CDN, which fails without network


@cache
def _truth(folder: Path) -> list[dict[str, str]] | None:
    """A simulated session's truth, read once (read-only)."""
    path = Path(folder) / "truth.csv"
    if not path.exists():
        return None
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


SESSION_ROOTS: tuple[str, ...] = ("sessions", "sim")  # under the data folder: real, simulated


def list_sessions(data: Path = Path("data")) -> list[Path]:
    """Every real and simulated session whose image stage has run, newest first
    (folder names start with the date and time; DECISIONS 134)."""
    image_run = GazeSettings().image_run
    found = [p for root in SESSION_ROOTS if (Path(data) / root).is_dir() for p in (Path(data) / root).iterdir()
             if (p / "processed" / image_run / "ellipses.csv").is_file()]
    return sorted(found, key=lambda p: p.name, reverse=True)


def _target_rows(ev: Evaluation) -> list[ResultRow]:
    """The results of the targets that are tested (not the warm-ups, not the calibration target)."""
    return [r for r in ev.results if r["tag_id"] is not None and not r["is_calibration"]]


def _boards(ev: Evaluation) -> list[float]:
    return sorted({d for r in _target_rows(ev) if (d := r["distance_m"]) is not None})


def _board_stats(ev: Evaluation, key: ErrorKey) -> tuple[list[float], list[float], list[float]]:
    """Per board: median of its targets' errors, and how far below and above it the
    lowest and highest target are (for error bars)."""
    med: list[float] = []
    lo: list[float] = []
    hi: list[float] = []
    for d in _boards(ev):
        vals = np.array([v for r in _target_rows(ev) if r["distance_m"] == d and (v := r[key]) is not None], float)
        vals = vals[np.isfinite(vals)]
        m = float(np.median(vals)) if len(vals) else np.nan
        med.append(m)
        lo.append(float(m - vals.min()) if len(vals) else 0.0)
        hi.append(float(vals.max() - m) if len(vals) else 0.0)
    return med, lo, hi


PANELS: tuple[tuple[ErrorKey, str], ...] = (("error_known_depth_deg", "known depth"), ("error_assume_1m_deg", "assume 1 m"))


MAIN_LINE = "#444444"  # the main session's curve; its dots carry the board colours (DECISIONS 135)
BASELINE = "#b0b0b0"  # the faint "no knobs" curve


def _curve(ev: Evaluation, key: ErrorKey, name: str, dash: str | None = None, colour: str | None = None) -> go.Scatter:
    """colour None: the main session (dark line, one board colour per dot); else one colour for all."""
    med, lo, hi = _board_stats(ev, key)
    dots = [BOARD_COLOURS.get(d, "grey") for d in _boards(ev)] if colour is None else colour
    return go.Scatter(x=_boards(ev), y=med, name=name, mode="lines+markers",
                      line={"color": colour or MAIN_LINE, "dash": dash}, marker={"color": dots, "size": 9},
                      error_y={"type": "data", "symmetric": False, "array": hi, "arrayminus": lo,
                               "thickness": 1, "width": 4, "color": colour or MAIN_LINE})


def _baseline(ev: Evaluation, key: ErrorKey, name: str) -> go.Scatter:
    med, _, _ = _board_stats(ev, key)
    return go.Scatter(x=_boards(ev), y=med, name=f"no knobs: {name}", mode="lines+markers", opacity=0.7,
                      line={"color": BASELINE, "dash": "dot", "width": 2}, marker={"color": BASELINE, "size": 6},
                      hovertemplate="no knobs: %{y:.2f}°<extra></extra>")


def headline(ev: Evaluation) -> Headline:
    """The numbers to read first (DECISIONS 135): the fitted kappa and each board's median error."""
    known, _, _ = _board_stats(ev, "error_known_depth_deg")
    assume, _, _ = _board_stats(ev, "error_assume_1m_deg")
    return {"kappa_h_deg": ev.kappa.horizontal_deg, "kappa_v_deg": ev.kappa.vertical_deg,
            "boards": [{"distance_m": d, "known_deg": k, "assume_1m_deg": a}
                       for d, k, a in zip(_boards(ev), known, assume)]}


def figure_error_vs_distance(ev: Evaluation, compare: Sequence[tuple[str, Evaluation]] = (),
                             baseline: Evaluation | None = None) -> go.Figure:
    """Two panels with their own scales: the 'assume 1 m' error (several degrees) would
    otherwise flatten the known-depth curve. `baseline`: the same session without knobs,
    drawn faintly so a knob's effect shows (DECISIONS 135)."""
    fig = make_subplots(1, 2, subplot_titles=[f"{name}" for _, name in PANELS], horizontal_spacing=0.08)
    for col, (key, name) in enumerate(PANELS, start=1):
        if baseline is not None:
            fig.add_trace(_baseline(baseline, key, name), 1, col)
        fig.add_trace(_curve(ev, key, name, None if col == 1 else "dash"), 1, col)
        for i, (other, other_ev) in enumerate(compare):  # compared sessions (DECISIONS 133)
            fig.add_trace(_curve(other_ev, key, f"{other}: {name}", None if col == 1 else "dash",
                                 COMPARE_COLOURS[i % len(COMPARE_COLOURS)]), 1, col)
        fig.add_hrect(y0=0, y1=REFERENCE_DEG, fillcolor="#2ca02c", opacity=0.12, line_width=0, row=1, col=col)  # pyright: ignore[reportArgumentType]  # plotly's types say str
        fig.update_xaxes(title_text="target distance (m)", row=1, col=col)
        fig.update_yaxes(rangemode="tozero", row=1, col=col)
    fig.update_yaxes(title_text="error at the scene camera (°); green: within 0.5°", row=1, col=1)
    fig.update_layout(title="Error vs distance (median of each board's targets; bars: lowest to highest target)",
                      legend={"orientation": "h", "y": -0.25})
    return fig


def figure_per_target(ev: Evaluation) -> go.Figure:
    boards = _boards(ev)
    fig = make_subplots(1, len(boards), shared_yaxes=True, subplot_titles=[f"{d:g} m" for d in boards])
    for i, d in enumerate(boards, start=1):
        rows = sorted((r for r in _target_rows(ev) if r["distance_m"] == d), key=lambda r: r["grid_pos"] or 0)
        for key, name, opacity in (("error_known_depth_deg", "known depth", 1.0),
                                   ("error_assume_1m_deg", "assume 1 m", 0.45)):
            fig.add_trace(go.Bar(x=[f"{r['grid_pos']}" for r in rows], y=[r[key] for r in rows],
                                 name=f"{d:g} m {name}", marker_color=BOARD_COLOURS.get(d, "grey"),
                                 opacity=opacity,
                                 hovertemplate=f"{name}<br>grid %{{x}}: %{{y:.2f}}°<extra></extra>"), 1, i)
        fig.update_xaxes(title_text="grid position", row=1, col=i)
    fig.update_yaxes(title_text="error (°): known depth, assume 1 m (pale)", row=1, col=1)
    fig.update_layout(title="Per-target errors of each board", barmode="group")
    return fig


def figure_eye_camera(track: EyeTrack, ev: Evaluation, knobs: Knobs) -> go.Figure:
    """The eye camera's image: every pupil centre on a target, the calibration pupil's
    ellipse, and the eyeball centre in use (moves with the eyeball knob)."""
    s = track.session
    w, h = s.eye_lens.resolution
    step = {g.step: g for g in s.segments}
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0, y0=0, x1=w, y1=h, line={"color": "black"})
    seg_of = {r["frame"]: r for r in ev.gaze_rows}
    by_board: dict[float, list[tuple[float, float]]] = {}  # board -> pupil centres (pixels)
    for f in track.frames:
        g = seg_of.get(f.frame)
        d = None if g is None else step[g["step"]].distance_m
        if f.eye is not None and d is not None:
            by_board.setdefault(d, []).append(f.eye.ellipse.center)
    for d in sorted(by_board):
        c = np.array(by_board[d])
        fig.add_trace(go.Scattergl(x=c[:, 0], y=c[:, 1], mode="markers", name=f"pupil centres, {d:g} m",
                                   marker={"size": 3, "color": BOARD_COLOURS.get(d, "grey")}))
    cal = next(g for g in s.segments if g.is_calibration)
    cal_ellipses = [f.eye.ellipse for f in track.frames if f.eye is not None and cal.start <= f.t < cal.end]
    if cal_ellipses:
        e = cal_ellipses[len(cal_ellipses) // 2]
        t = np.linspace(0, 2 * np.pi, 80)
        a, b, th = e.major / 2, e.minor / 2, np.radians(e.angle)
        fig.add_trace(go.Scatter(x=e.center[0] + a * np.cos(t) * np.cos(th) - b * np.sin(t) * np.sin(th),
                                 y=e.center[1] + a * np.cos(t) * np.sin(th) + b * np.sin(t) * np.cos(th),
                                 mode="lines", name="pupil at the calibration target", line={"color": "black"}))
    # the eyeball centre pye3d settled on, plus the knob's offset, seen by the eye camera
    geo = RigGeometry.from_rig(s.require_rig())
    ready = [f.eye.eye_cam for f in track.frames if f.eye is not None and f.eye.warmed_up]
    if ready:
        eye_cam = np.median(ready, axis=0) + geo.eye_R.T @ np.asarray(knobs.eyeball_offset_mm, float)
        px = s.eye_lens.K @ (eye_cam / eye_cam[2])
        fig.add_trace(go.Scatter(x=[px[0]], y=[px[1]], mode="markers", name="eyeball centre in use",
                                 marker={"symbol": "x", "size": 12, "color": "#d62728"}))
    fig.update_layout(title="Eye camera (undistorted pixels)", legend={"orientation": "h", "y": -0.15},
                      xaxis={"range": [0, w], "constrain": "domain"},
                      yaxis={"range": [h, 0], "scaleanchor": "x"})
    return fig


def explorer_figures(track: EyeTrack, knobs: Knobs = Knobs(), compare: Sequence[EyeTrack] = ()) -> dict[str, go.Figure]:
    """Every explorer figure for these knobs, in memory (DECISIONS 129). `compare`: other
    sessions (real or simulated), evaluated with the same knobs; their curves and rays are
    added, named '<session>: ...' (DECISIONS 133)."""
    return explore(track, knobs, compare)[0]


def explore(track: EyeTrack, knobs: Knobs = Knobs(),
            compare: Sequence[EyeTrack] = ()) -> tuple[dict[str, go.Figure], Headline]:
    """The figures and the headline numbers (one evaluation for both)."""
    ev = evaluate(track, knobs)
    baseline = None if knobs == Knobs() else evaluate(track, Knobs())
    s = track.session
    eye, optical, sight = eye_pose(s, ev.gaze_rows, ev.eyeball_rows, ev.kappa.as_dict(), _truth(s.folder))
    others = [(t.session.folder.name, t, evaluate(t, knobs)) for t in compare]
    view = figure_3d(s, ev.gaze_rows, eye, optical, sight).update_layout(
        title="3D view: eye, cameras, targets and gaze rays (level rig frame, mm)")
    for i, (name, t, other_ev) in enumerate(others):
        view.add_traces(gaze_rays(t.session, other_ev.gaze_rows, f"{name}: ", COMPARE_COLOURS[i % len(COMPARE_COLOURS)]))
    return {
        "view_3d": view,
        "error_vs_distance": figure_error_vs_distance(ev, [(name, e) for name, _, e in others], baseline),
        "per_target": figure_per_target(ev),
        "eye_camera": figure_eye_camera(track, ev, knobs),
    }, headline(ev)


def save_snapshot(figures_root: Path, session_name: str, knobs: Knobs, figures: dict[str, go.Figure],
                  now: datetime | None = None) -> Path:
    """knobs.json and one PNG per graph in a new figures/<session>/explorer/<date_time>/
    (DECISIONS 130): -2, -3, ... if that folder exists already. Never overwrites."""
    base = Path(figures_root) / session_name / "explorer"
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M%S")
    n = 1
    while True:
        out = base / (stamp if n == 1 else f"{stamp}-{n}")
        try:
            out.mkdir(parents=True, exist_ok=False)
            break
        except FileExistsError:
            n += 1
    (out / "knobs.json").write_text(json.dumps({**asdict(knobs), "name": knobs.name}, indent=2))
    for name, fig in figures.items():
        _write_png(fig, out / f"{name}.png")
    return out


def _write_png(fig: go.Figure, path: Path, tries: int = 6) -> None:
    """One kaleido Chrome is kept running for all exports. Its start sometimes races
    its own page load ('kaleido_scopes is not defined', a kaleido 1.5 bug); then it is
    restarted and the export retried."""
    for attempt in range(tries):
        kaleido.start_sync_server(silence_warnings=True)
        try:
            size = dict(PNG_SIZE)  # a figure that sets its own size (the experiments) keeps it
            for key in ("width", "height"):
                own = getattr(fig.layout, key, None)  # plotly's type hints don't list layout's fields
                if own:
                    size[key] = int(own)
            fig.write_image(path, **size)
            return
        except Exception as e:  # kaleido's JavascriptError
            kaleido.stop_sync_server(silence_warnings=True)
            if "kaleido_scopes" not in str(e) or attempt == tries - 1:
                raise


# ---- the Dash app: sliders wired to explorer_figures (DECISIONS 121, 129) ----

# slider id -> (label, lowest, highest, step)
# ranges 10x the first ones (24 Nov): big errors must be visible too; the box takes exact values
KNOB_SLIDERS: dict[str, tuple[str, float, float, float]] = {
    "eyeball_x": ("eyeball centre: right (mm)", -50.0, 50.0, 0.1),
    "eyeball_y": ("eyeball centre: down (mm)", -50.0, 50.0, 0.1),
    "eyeball_z": ("eyeball centre: forward (mm)", -50.0, 50.0, 0.1),
    "kappa_h": ("kappa error: horizontal (°)", -20.0, 20.0, 0.05),
    "kappa_v": ("kappa error: vertical (°)", -20.0, 20.0, 0.05),
    "scenecam_x": ("scene camera position: right (mm)", -100.0, 100.0, 0.5),
    "scenecam_y": ("scene camera position: down (mm)", -100.0, 100.0, 0.5),
    "scenecam_z": ("scene camera position: forward (mm)", -100.0, 100.0, 0.5),
    "scenetilt": ("scene camera tilt error (°)", -30.0, 30.0, 0.1),
}


def knobs_from(values: Mapping[str, float | None], after_kappa: bool) -> Knobs:
    """The knobs from the sliders' values (slider id -> value; empty = 0)."""
    v = {k: float(values.get(k) or 0.0) for k in KNOB_SLIDERS}
    return Knobs(eyeball_offset_mm=(v["eyeball_x"], v["eyeball_y"], v["eyeball_z"]),
                 eyeball_offset_before_kappa=not after_kappa,
                 kappa_error_deg=(v["kappa_h"], v["kappa_v"]),
                 scene_camera_offset_mm=(v["scenecam_x"], v["scenecam_y"], v["scenecam_z"]),
                 scene_camera_tilt_error_deg=v["scenetilt"])


PANEL_TITLES: dict[str, str] = {"view_3d": "3D view", "eye_camera": "Eye camera", "error_vs_distance": "Error vs distance",
                "per_target": "Per-target errors"}

HELP: dict[str, str] = {
    "sessions": "Session: the one whose eye, rays and per-target errors are shown, real (data/sessions) or "
                "simulated (data/sim). Compare with: other sessions drawn on top in their own colour, their error "
                "curves and gaze rays. A session is run through pye3d the first time it is picked (a few seconds); "
                "after that, switching is instant. The knobs act on every session shown.",
    "eyeball": "Moves pye3d's eyeball centre by this much (mm; right, down, forward in the level rig frame). "
               "By default the kappa fit at the 1 m centre target sees the moved eye, as in a real recording, so "
               "the error is hidden near 1 m and grows towards 0.5 m and 3 m. Tick 'after the kappa fit' for the "
               "raw error, which shrinks with distance as offset / distance.",
    "kappa": "Adds an error to the fitted kappa, the angle between the eye's optical axis and its line of sight. "
             "Fick angles: a vertical error moves the gaze by that angle everywhere; a horizontal one turns it "
             "about the vertical axis, so it moves the gaze by the angle times cos(elevation).",
    "rig": "Pretends the rig was measured wrongly: processing uses a scene camera moved by this much (mm) and "
           "tilted by this much (deg) from the measured rig. The kappa fit at 1 m hides most of it at 1 m; it "
           "shows at 0.5, 2 and 3 m.",
    "view_3d": "The rig, eye and targets in 3D (mm; x right, y forward, z up). Grey sphere: eyeball. Black: pupil "
               "and optical axis. Red: line of sight at the calibration target. Pyramids: what each camera sees. "
               "Squares: the targets at their measured size, coloured by board (0.5, 1, 2, 3 m). Lines: the median "
               "gaze ray to each target, ending at the target's known depth. Simulated sessions show the true eye; "
               "real ones the eye pye3d measured. The dropdown at its top left highlights one target's ray. Drag to rotate.",
    "eye_camera": "The eye camera's image (undistorted pixels, 0,0 top left). Dots: the pupil centre on every "
                  "frame used, coloured by board. Black ellipse: the pupil at the calibration target. Red x: the "
                  "eyeball centre in use, pye3d's plus the eyeball knob.",
    "error_vs_distance": "Angular error at the scene camera for each board. Dot (board colour): the median of the board's "
                         "targets; bar: lowest to highest target. Left: the gaze point found at the target's known "
                         "depth (the eye model's own error). Right: the gaze point assumed at 1 m, as a tracker "
                         "without depth does (adds parallax away from 1 m). Green: within 0.5 deg. Compared "
                         "sessions are in their own colours. Faint dotted grey: the same session with no knobs, shown while a knob is set.",
    "per_target": "Each target's error: the median over its hold, after the first 0.5 s. One plot per "
                  "board; grid positions 0-8 run row by row from the subject's top left (4 = centre). Dark: "
                  "known depth; pale: assume 1 m.",
}

PAGE = """<!DOCTYPE html>
<html><head>{%metas%}<title>{%title%}</title>{%favicon%}{%css%}<style>/*CSS*/</style></head>
<body>{%app_entry%}<footer>{%config%}{%scripts%}{%renderer%}</footer></body></html>"""

CSS = """
body { margin: 0; font-family: sans-serif; background: #f4f4f4; }
.page { display: flex; align-items: flex-start; }
.controls { width: 320px; flex: none; padding: 10px; box-sizing: border-box; position: sticky; top: 0;
            background: #fff; border-right: 1px solid #ddd; min-height: 100vh; }
.main { flex: 1; min-width: 0; }
.panels { display: flex; flex-wrap: wrap; gap: 8px; padding: 8px; }
.panel { flex: 1 1 480px; min-width: 0; background: #fff; border: 1px solid #ddd; border-radius: 6px;
         padding: 4px 8px; box-sizing: border-box; }
.panel.wide, .panel:not([open]) { flex-basis: 100%; }
summary { cursor: pointer; font-weight: bold; font-size: 14px; padding: 4px 0; }
.group { border-bottom: 1px solid #eee; padding: 4px 0 8px; }
.group summary { font-size: 13px; }
.legend-switch { font-size: 12px; color: #555; }
.help { display: inline-block; width: 16px; height: 16px; border-radius: 50%; background: #888; color: #fff;
        font-size: 11px; line-height: 16px; text-align: center; cursor: help; position: relative;
        margin-left: 6px; font-weight: bold; }
.help:hover::after { content: attr(data-help); position: absolute; top: 22px; left: -8px; width: 300px;
        background: #222; color: #fff; padding: 8px 10px; border-radius: 6px; font-size: 12px;
        font-weight: normal; line-height: 1.4; z-index: 1000; text-align: left; white-space: normal; }
.help.right:hover::after { left: auto; right: -8px; }
.knob-head { display: flex; justify-content: space-between; align-items: center; }
.knob-box { width: 64px; font-size: 13px; padding: 1px 4px; text-align: right; }
.headline { width: 100%; border-collapse: collapse; font-size: 12px; margin: 4px 0 8px; }
.headline th, .headline td { padding: 2px 4px; text-align: right; border-bottom: 1px solid #eee; }
.headline th:first-child, .headline td:first-child { text-align: left; }
.updating { position: fixed; top: 10px; right: 16px; background: #222; color: #fff; padding: 6px 12px;
            border-radius: 6px; font-size: 13px; z-index: 2000; }
"""


class Tracks:
    """pye3d's output per session, run the first time a session is picked and kept
    in memory (DECISIONS 134). Thread-safe: the page may ask twice at once."""

    def __init__(self) -> None:
        self._tracks: dict[Path, EyeTrack] = {}
        self._lock = threading.Lock()

    def get(self, folder: Path) -> EyeTrack:
        folder = Path(folder).resolve()
        with self._lock:
            if folder not in self._tracks:
                self._tracks[folder] = _track(folder)
            return self._tracks[folder]


def _track(folder: Path) -> EyeTrack:
    from et_core.session import load_session

    simulated = bool(load_session(folder).info.get("simulated"))
    settings = GazeSettings(refraction=not simulated)  # the default run (as view-3d)
    if not (folder / "processed" / settings.image_run / "ellipses.csv").exists():
        raise SystemExit(f"No image-stage output in {folder}: run uv run process-session {folder} first.")
    return track_eye(folder, settings)


def headline_table(head: Headline) -> Component:
    """The fitted kappa and each board's median error, above the knobs (DECISIONS 135)."""
    from dash import html

    def deg(v: float | None) -> str:
        return "–" if v is None or not np.isfinite(v) else f"{v:.2f}°"

    rows = [html.Tr([html.Td(f"{b['distance_m']:g} m"), html.Td(deg(b["known_deg"])), html.Td(deg(b["assume_1m_deg"]))])
            for b in head["boards"]]
    return html.Div([
        html.Div(f"kappa: {head['kappa_h_deg']:+.2f}° horizontal, {head['kappa_v_deg']:+.2f}° vertical",
                 style={"fontSize": "12px", "fontWeight": "bold"}),
        html.Table([html.Thead(html.Tr([html.Th("median error"), html.Th("known depth"), html.Th("assume 1 m")])),
                    html.Tbody(rows)], className="headline"),
    ])


def _label(folder: Path) -> str:
    return f"{folder.name} ({'simulated' if folder.parent.name == 'sim' else 'real'})"


def create_app(sessions: list[Path], first: Path, tracks: Tracks | None = None,
               figures_root: Path = Path("figures")) -> Dash:
    from dash import Dash, Input, Output, State, dcc, html

    tracks = tracks or Tracks()
    app = Dash(__name__, title="Explorer")
    options = [{"label": _label(p), "value": str(p)} for p in sessions]
    figs = explorer_figures(tracks.get(first), Knobs())

    app.index_string = PAGE.replace("/*CSS*/", CSS)
    small = {"fontSize": "13px"}

    def help_icon(key: str, right: bool = False) -> Component:
        return html.Span("?", id=f"{key}_help", className="help right" if right else "help",
                         **{"data-help": HELP[key]})  # pyright: ignore[reportArgumentType]  # a data- attribute

    def slider(knob_id: str) -> Component:
        """The slider and a box showing its value, where an exact value can be typed (DECISIONS 135)."""
        label, lo, hi, step = KNOB_SLIDERS[knob_id]
        return html.Div([html.Div([html.Label(label, style=small),
                                   dcc.Input(id=f"{knob_id}_box", type="number", value=0.0, min=lo, max=hi,
                                             step=step, debounce=True, className="knob-box")], className="knob-head"),
                         dcc.Slider(id=knob_id, min=lo, max=hi, step=step, value=0.0, marks={lo: f"{lo:g}", 0: "0",
                                    hi: f"{hi:g}"}, tooltip={"placement": "bottom", "always_visible": False})],
                        style={"marginBottom": "6px"})

    def group(key: str, title: str, children: list[Component]) -> Component:
        return html.Details([html.Summary([title, help_icon(key)]), *children], open=True, className="group")

    controls = html.Div([
        html.Div(id="headline"),
        group("sessions", "Sessions", [
            html.Label("Session", style=small),
            dcc.Dropdown(id="main_session", options=options, value=str(first), clearable=False,
                         style={**small, "marginBottom": "6px"}),
            html.Label("Compare with", style=small),
            dcc.Dropdown(id="compare_sessions", options=options, value=[], multi=True,
                         placeholder="any real or simulated sessions", style=small),
        ]),
        group("eyeball", "Knob: eyeball", [
            *[slider(k) for k in ("eyeball_x", "eyeball_y", "eyeball_z")],
            dcc.Checklist(id="eyeball_after_kappa", options=[{"label": " after the kappa fit (raw error)",
                                                              "value": "after"}], value=[], style=small),
        ]),
        group("kappa", "Knob: kappa", [slider(k) for k in ("kappa_h", "kappa_v")]),
        group("rig", "Knob: rig measurements", [slider(k) for k in ("scenecam_x", "scenecam_y", "scenecam_z",
                                                                    "scenetilt")]),
        html.Div([html.Button("Reset knobs", id="reset", style={"marginRight": "8px"}),
                  html.Button("Save snapshot", id="snapshot")], style={"marginTop": "10px"}),
        html.Div(id="status", style={"fontSize": "12px", "marginTop": "8px", "wordBreak": "break-all"}),
    ], className="controls")

    def panel(name: str, height: str, wide: bool = False, right: bool = False) -> Component:
        return html.Details([
            html.Summary([PANEL_TITLES[name], help_icon(name, right)]),
            dcc.Checklist(id=f"{name}_legend", options=[{"label": " legend", "value": "show"}], value=["show"],
                          className="legend-switch"),
            dcc.Graph(id=name, figure=figs[name], style={"height": height}, responsive=True,
                      config={"toImageButtonOptions": {"format": "png", "filename": name, "scale": 3}}),
        ], id=f"{name}_panel", open=True, className="panel wide" if wide else "panel")

    graphs = dcc.Loading(html.Div([
        panel("view_3d", "720px", wide=True), panel("eye_camera", "520px"),
        panel("error_vs_distance", "440px", wide=True), panel("per_target", "400px", wide=True),
    ], className="panels"), delay_show=300, overlay_style={"visibility": "visible", "opacity": 0.6},
        custom_spinner=html.Div("Updating…", className="updating"))
    app.layout = html.Div([controls, html.Div(graphs, className="main")], className="page")

    def figures_for(main_session: str, compare: list[str] | None,
                    values: Sequence[Any]) -> tuple[Knobs, dict[str, go.Figure], Headline]:
        """values: the knob sliders in KNOB_SLIDERS order, then the "after kappa" checklist."""
        knobs = knobs_from(dict(zip(KNOB_SLIDERS, values[:-1])), "after" in (values[-1] or []))
        others = [tracks.get(Path(c)) for c in (compare or []) if c != main_session]
        figs, head = explore(tracks.get(Path(main_session)), knobs, others)
        return knobs, figs, head

    knob_ids = [(k, "value") for k in KNOB_SLIDERS] + [("eyeball_after_kappa", "value")]

    @app.callback([Output(name, "figure") for name in FIGURES] + [Output("headline", "children")],
                  [Input("main_session", "value"), Input("compare_sessions", "value")]
                  + [Input(i, p) for i, p in knob_ids] + [Input(f"{n}_legend", "value") for n in FIGURES])
    def update(main_session: str, compare: list[str] | None, *values: Any) -> list[Any]:
        knob_values, legends = values[:len(knob_ids)], values[len(knob_ids):]
        _, out, head = figures_for(main_session, compare, knob_values)
        for name, shown in zip(FIGURES, legends):
            # the panel heading is the title; uirevision keeps the user's zoom and 3D camera
            out[name].update_layout(title=None, showlegend="show" in (shown or []), uirevision="keep",
                                    margin={"t": 30})
        return [out[name] for name in FIGURES] + [headline_table(head)]

    for knob in KNOB_SLIDERS:  # slider and box show the same value, whichever was moved
        def sync(slider_value: float | None, box_value: float | None, knob: str = knob) -> tuple[float, float]:
            from dash import ctx

            v = box_value if ctx.triggered_id == f"{knob}_box" else slider_value
            v = 0.0 if v is None else v
            return v, v

        app.callback([Output(knob, "value", allow_duplicate=True), Output(f"{knob}_box", "value")],
                     [Input(knob, "value"), Input(f"{knob}_box", "value")], prevent_initial_call=True)(sync)

    @app.callback([Output(i, p, allow_duplicate=True) for i, p in knob_ids], Input("reset", "n_clicks"),
                  prevent_initial_call=True)
    def reset(_: int | None) -> list[Any]:
        return [0.0] * len(KNOB_SLIDERS) + [[]]

    @app.callback(Output("status", "children"), Input("snapshot", "n_clicks"),
                  [State("main_session", "value"), State("compare_sessions", "value")]
                  + [State(i, p) for i, p in knob_ids], prevent_initial_call=True)
    def snapshot(_: int | None, main_session: str, compare: list[str] | None, *values: Any) -> str:
        knobs, out, _head = figures_for(main_session, compare, values)
        return f"Saved {save_snapshot(figures_root, Path(main_session).name, knobs, out)}"

    return app


def main() -> None:
    import argparse
    import webbrowser

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, nargs="?", help="the session to open first (default: the newest)")
    parser.add_argument("--data", type=Path, default=Path("data"), help="where sessions/ and sim/ are")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    a = parser.parse_args()
    sessions = list_sessions(a.data)
    if a.folder is not None and a.folder.resolve() not in [p.resolve() for p in sessions]:
        sessions.insert(0, a.folder)
    if not sessions:
        raise SystemExit(f"No sessions with image-stage output in {a.data}/sessions or {a.data}/sim.")
    first = a.folder or sessions[0]
    print(f"Running pye3d on {first.name} (a few seconds)...", flush=True)
    app = create_app(sessions, first)
    url = f"http://127.0.0.1:{a.port}/"
    if not a.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    print(f"Explorer at {url} (Ctrl+C to stop)", flush=True)
    app.run(host="127.0.0.1", port=a.port, debug=False)


if __name__ == "__main__":
    main()
