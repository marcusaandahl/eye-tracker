"""The interactive explorer (issue #15, ADR 0007, DECISIONS 121–131).

    uv run explorer data/sim/<session>
    uv run explorer data/sessions/<session> --overlay data/sim/<session>

A local Dash app in the browser: knob sliders on the left; the 3D view, the eye
camera's view, error vs distance and per-target errors. Moving a knob re-runs
everything after pye3d in memory (et_core.gaze.evaluate); nothing in the session
folder is written. "Save snapshot" writes the knob values and the graphs to a new
figures/<session>/explorer/<date_time>/.

The figures come from one pure function, `explorer_figures` (DECISIONS 129);
the Dash part only wires sliders to it.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime
from functools import cache
from pathlib import Path

import kaleido
import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from et_core.gaze import Evaluation, EyeTrack, Knobs, evaluate, track_eye
from et_core.rig_geometry import RigGeometry
from plotly.subplots import make_subplots

from et_analysis.view_3d import BOARD_COLOURS, eye_pose, figure_3d

FIGURES = ["view_3d", "error_vs_distance", "per_target", "eye_camera"]
REFERENCE_DEG = 0.5  # the ±0.5° band (PRD 04)
PNG_SIZE = {"width": 1200, "height": 800, "scale": 2}
pio.defaults.mathjax = False  # None would fetch MathJax from a CDN, which fails without network


@cache
def _truth(folder: Path) -> list[dict] | None:
    """A simulated session's truth, read once (read-only)."""
    path = Path(folder) / "truth.csv"
    if not path.exists():
        return None
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _target_rows(ev: Evaluation) -> list[dict]:
    return [r for r in ev.results if r["tag_id"] is not None and not r["is_calibration"]]


def _boards(ev: Evaluation) -> list[float]:
    return sorted({r["distance_m"] for r in _target_rows(ev)})


def _board_stats(ev: Evaluation, key: str):
    """Per board: median of its targets' errors, and the lowest and highest target."""
    med, lo, hi = [], [], []
    for d in _boards(ev):
        vals = np.array([r[key] for r in _target_rows(ev) if r["distance_m"] == d and r[key] is not None], float)
        vals = vals[np.isfinite(vals)]
        m = float(np.median(vals)) if len(vals) else np.nan
        med.append(m)
        lo.append(m - vals.min() if len(vals) else 0.0)
        hi.append(vals.max() - m if len(vals) else 0.0)
    return med, lo, hi


PANELS = (("error_known_depth_deg", "known depth"), ("error_assume_1m_deg", "assume 1 m"))


def _curve(ev: Evaluation, key: str, name: str, dash=None, colour="#1f77b4") -> go.Scatter:
    med, lo, hi = _board_stats(ev, key)
    return go.Scatter(x=_boards(ev), y=med, name=name, mode="lines+markers", line={"color": colour, "dash": dash},
                      error_y={"type": "data", "symmetric": False, "array": hi, "arrayminus": lo,
                               "thickness": 1, "width": 4})


def figure_error_vs_distance(ev: Evaluation, overlay: Evaluation | None = None) -> go.Figure:
    """Two panels with their own scales: the 'assume 1 m' error (several degrees) would
    otherwise flatten the known-depth curve."""
    fig = make_subplots(1, 2, subplot_titles=[f"{name}" for _, name in PANELS], horizontal_spacing=0.08)
    for col, (key, name) in enumerate(PANELS, start=1):
        fig.add_trace(_curve(ev, key, name, None if col == 1 else "dash"), 1, col)
        if overlay is not None:  # a simulated session's curves on top (DECISIONS 125)
            fig.add_trace(_curve(overlay, key, f"simulated {name}", "dot" if col == 1 else "dashdot", "#7f7f7f"),
                          1, col)
        fig.add_hrect(y0=0, y1=REFERENCE_DEG, fillcolor="#2ca02c", opacity=0.12, line_width=0, row=1, col=col)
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
        rows = sorted((r for r in _target_rows(ev) if r["distance_m"] == d), key=lambda r: r["grid_pos"])
        for key, name, opacity in (("error_known_depth_deg", "known depth", 1.0),
                                   ("error_assume_1m_deg", "assume 1 m", 0.45)):
            fig.add_trace(go.Bar(x=[f"{r['grid_pos']}" for r in rows], y=[r[key] for r in rows],
                                 name=f"{d:g} m {name}", marker_color=BOARD_COLOURS.get(d, "grey"),
                                 opacity=opacity, showlegend=False,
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
    by_board: dict[float, list] = {}
    for f in track.frames:
        g = seg_of.get(f["frame"])
        if f["kept"] and g is not None:
            by_board.setdefault(step[g["step"]].distance_m, []).append(f["ellipse"].center)
    for d in sorted(by_board):
        c = np.array(by_board[d])
        fig.add_trace(go.Scattergl(x=c[:, 0], y=c[:, 1], mode="markers", name=f"pupil centres, {d:g} m",
                                   marker={"size": 3, "color": BOARD_COLOURS.get(d, "grey")}))
    cal = next(g for g in s.segments if g.is_calibration)
    cal_frames = [f for f in track.frames if f["kept"] and cal.start <= f["t"] < cal.end]
    if cal_frames:
        e = cal_frames[len(cal_frames) // 2]["ellipse"]
        t = np.linspace(0, 2 * np.pi, 80)
        a, b, th = e.major / 2, e.minor / 2, np.radians(e.angle)
        fig.add_trace(go.Scatter(x=e.center[0] + a * np.cos(t) * np.cos(th) - b * np.sin(t) * np.sin(th),
                                 y=e.center[1] + a * np.cos(t) * np.sin(th) + b * np.sin(t) * np.cos(th),
                                 mode="lines", name="pupil at the calibration target", line={"color": "black"}))
    # the eyeball centre pye3d settled on, plus the knob's offset, seen by the eye camera
    geo = RigGeometry.from_rig(s.rig)
    ready = [f["eye_cam"] for f in track.frames if f["kept"] and f["warmed_up"]]
    if ready:
        eye_cam = np.median(ready, axis=0) + geo.eye_R.T @ np.asarray(knobs.eyeball_offset_mm, float)
        px = s.eye_lens.K @ (eye_cam / eye_cam[2])
        fig.add_trace(go.Scatter(x=[px[0]], y=[px[1]], mode="markers", name="eyeball centre in use",
                                 marker={"symbol": "x", "size": 12, "color": "#d62728"}))
    fig.update_layout(title="Eye camera (undistorted pixels)", legend={"orientation": "h", "y": -0.15},
                      xaxis={"range": [0, w], "constrain": "domain"},
                      yaxis={"range": [h, 0], "scaleanchor": "x"})
    return fig


def explorer_figures(track: EyeTrack, knobs: Knobs = Knobs(), overlay: EyeTrack | None = None) -> dict[str, go.Figure]:
    """Every explorer figure for these knobs, in memory (DECISIONS 129). `overlay`: a
    simulated session, evaluated with the same knobs, drawn on the error graph."""
    ev = evaluate(track, knobs)
    s = track.session
    eye, optical, sight = eye_pose(s, ev.gaze_rows, ev.eyeball_rows, ev.kappa.as_dict(), _truth(s.folder))
    return {
        "view_3d": figure_3d(s, ev.gaze_rows, eye, optical, sight).update_layout(
            title="3D view: eye, cameras, targets and gaze rays (level rig frame, mm)"),
        "error_vs_distance": figure_error_vs_distance(ev, None if overlay is None else evaluate(overlay, knobs)),
        "per_target": figure_per_target(ev),
        "eye_camera": figure_eye_camera(track, ev, knobs),
    }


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
            fig.write_image(path, **PNG_SIZE)
            return
        except Exception as e:  # kaleido's JavascriptError
            kaleido.stop_sync_server(silence_warnings=True)
            if "kaleido_scopes" not in str(e) or attempt == tries - 1:
                raise


# ---- the Dash app: sliders wired to explorer_figures (DECISIONS 121, 129) ----

# slider id -> (label, lowest, highest, step)
KNOB_SLIDERS = {
    "eyeball_x": ("eyeball centre: right (mm)", -5.0, 5.0, 0.1),
    "eyeball_y": ("eyeball centre: down (mm)", -5.0, 5.0, 0.1),
    "eyeball_z": ("eyeball centre: forward (mm)", -5.0, 5.0, 0.1),
    "kappa_h": ("kappa error: horizontal (°)", -2.0, 2.0, 0.05),
    "kappa_v": ("kappa error: vertical (°)", -2.0, 2.0, 0.05),
    "scenecam_x": ("scene camera position: right (mm)", -10.0, 10.0, 0.5),
    "scenecam_y": ("scene camera position: down (mm)", -10.0, 10.0, 0.5),
    "scenecam_z": ("scene camera position: forward (mm)", -10.0, 10.0, 0.5),
    "scenetilt": ("scene camera tilt error (°)", -3.0, 3.0, 0.1),
}


def knobs_from(values: dict, after_kappa: bool) -> Knobs:
    v = {k: float(values.get(k) or 0.0) for k in KNOB_SLIDERS}
    return Knobs(eyeball_offset_mm=(v["eyeball_x"], v["eyeball_y"], v["eyeball_z"]),
                 eyeball_offset_before_kappa=not after_kappa,
                 kappa_error_deg=(v["kappa_h"], v["kappa_v"]),
                 scene_camera_offset_mm=(v["scenecam_x"], v["scenecam_y"], v["scenecam_z"]),
                 scene_camera_tilt_error_deg=v["scenetilt"])


def create_app(track: EyeTrack, overlay: EyeTrack | None = None, figures_root: Path = Path("figures")):
    from dash import Dash, Input, Output, State, dcc, html

    session = track.session.folder.name
    app = Dash(__name__, title=f"Explorer: {session}")
    figs = explorer_figures(track, Knobs(), overlay)

    def slider(knob_id):
        label, lo, hi, step = KNOB_SLIDERS[knob_id]
        return html.Div([html.Label(label, style={"fontSize": "13px"}),
                         dcc.Slider(id=knob_id, min=lo, max=hi, step=step, value=0.0, marks={lo: f"{lo:g}", 0: "0",
                                    hi: f"{hi:g}"}, tooltip={"placement": "bottom", "always_visible": False})],
                        style={"marginBottom": "10px"})

    def graph(name, height):
        return dcc.Graph(id=name, figure=figs[name], style={"height": height},
                         config={"toImageButtonOptions": {"format": "png", "filename": name, "scale": 3}})

    knob_panel = html.Div([
        html.H3(session, style={"fontSize": "15px", "wordBreak": "break-all"}),
        html.P("Knobs act after pye3d, in memory; the session folder is only read.", style={"fontSize": "12px"}),
        *[slider(k) for k in KNOB_SLIDERS],
        dcc.Checklist(id="eyeball_after_kappa", options=[{"label": " eyeball offset after the kappa fit (raw error)",
                                                          "value": "after"}], value=[],
                      style={"fontSize": "13px", "marginBottom": "12px"}),
        html.Button("Reset knobs", id="reset", style={"marginRight": "8px"}),
        html.Button("Save snapshot", id="snapshot"),
        html.Div(id="status", style={"fontSize": "12px", "marginTop": "8px", "wordBreak": "break-all"}),
    ], style={"width": "300px", "flex": "none", "padding": "12px", "overflowY": "auto", "height": "100vh",
              "boxSizing": "border-box", "borderRight": "1px solid #ddd"})
    main = html.Div([
        html.Div([html.Div(graph("view_3d", "560px"), style={"flex": "3", "minWidth": 0}),
                  html.Div(graph("eye_camera", "560px"), style={"flex": "2", "minWidth": 0})],
                 style={"display": "flex"}),
        graph("error_vs_distance", "420px"),
        graph("per_target", "380px"),
    ], style={"flex": "1", "overflowY": "auto", "height": "100vh", "minWidth": 0})
    app.layout = html.Div([knob_panel, main], style={"display": "flex", "fontFamily": "sans-serif"})

    knob_inputs = [Input(k, "value") for k in KNOB_SLIDERS] + [Input("eyeball_after_kappa", "value")]

    @app.callback([Output(name, "figure") for name in FIGURES], knob_inputs)
    def update(*values):
        knobs = knobs_from(dict(zip(KNOB_SLIDERS, values[:-1])), "after" in (values[-1] or []))
        out = explorer_figures(track, knobs, overlay)
        for f in out.values():
            f.update_layout(uirevision="keep")  # keep the user's zoom and 3D camera
        return [out[name] for name in FIGURES]

    @app.callback([Output(k, "value") for k in KNOB_SLIDERS] + [Output("eyeball_after_kappa", "value")],
                  Input("reset", "n_clicks"), prevent_initial_call=True)
    def reset(_):
        return [0.0] * len(KNOB_SLIDERS) + [[]]

    @app.callback(Output("status", "children"), Input("snapshot", "n_clicks"),
                  [State(k, "value") for k in KNOB_SLIDERS] + [State("eyeball_after_kappa", "value")],
                  prevent_initial_call=True)
    def snapshot(_, *values):
        knobs = knobs_from(dict(zip(KNOB_SLIDERS, values[:-1])), "after" in (values[-1] or []))
        out = save_snapshot(figures_root, session, knobs, explorer_figures(track, knobs, overlay))
        return f"Saved {out}"

    return app


def _track(folder: Path) -> EyeTrack:
    from et_core.gaze import GazeSettings
    from et_core.session import load_session

    simulated = bool(load_session(folder).info.get("simulated"))
    settings = GazeSettings(refraction=not simulated)  # the default run (as view-3d)
    if not (folder / "processed" / settings.image_run / "ellipses.csv").exists():
        raise SystemExit(f"No image-stage output in {folder}: run uv run process-session {folder} first.")
    return track_eye(folder, settings)


def main() -> None:
    import argparse
    import threading
    import webbrowser

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="a session (simulated or real) with its image stage done")
    parser.add_argument("--overlay", type=Path, help="a simulated session whose curves are drawn on top")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    a = parser.parse_args()
    print("Running pye3d once (a few seconds)...", flush=True)
    app = create_app(_track(a.folder), _track(a.overlay) if a.overlay else None)
    url = f"http://127.0.0.1:{a.port}/"
    if not a.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    print(f"Explorer at {url} (Ctrl+C to stop)", flush=True)
    app.run(host="127.0.0.1", port=a.port, debug=False)


if __name__ == "__main__":
    main()
