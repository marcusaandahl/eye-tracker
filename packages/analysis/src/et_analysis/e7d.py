"""E7 (d): checking Mardanbegi & Hansen 2012's parallax predictions (issue #32, PRD 08, DECISIONS 175, 267-273).

    uv run experiment E7d [sessions...]

A polynomial fitted at one distance and used at another is off by parallax. Mardanbegi & Hansen (2012) model the eye
and the scene camera as a stereo pair and predict:
1. the error is 0 at the fitting distance and grows faster for targets closer than it;
2. each target's error vector lies along its epipolar line, the line from the epipole (the eyeball centre seen from
   the scene camera) through the target; a camera offset only sideways / up-down puts the epipole at infinity, so the
   vector is the same everywhere; a forward offset brings the epipole into view and makes the vectors vary;
3. kappa barely changes the parallax.

Simulation (perfect sessions, "ellipse + size", the polynomial with the smallest own error, F29): the scene camera
only above the eyeball, then moved forward 0-50 mm, and the rig as is; kappa swept. Real (S01's pilot runs): E7(c)'s
vectors, swamped by the eye moving in the image between boards (F31), so each board's mean vector is also taken out
and the rest compared with the predicted variation (decision 268). Spreads in pixels and degrees: "the same vector
everywhere" is a statement in image pixels (decision 274). Kappa across people waits for #39 (decision 271).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e7 import BOARDS, FIT_DISTANCES, _pool, inputs_for, parallax, score
from et_analysis.experiments import EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData
from et_core.gaze import evaluate
from et_core.mapping import BASE, MAIN, direction_of, fit
from et_core.rig import Rig
from et_core.rig_geometry import RigGeometry
from et_sim.simulator import EYE_IN_EYE_CAMERA_MM, RIG_V1, SCENE_LENS, rig_with_scene_offset, simulate_session

SIM_METHOD = "ellipse + size"  # decision 267
REAL_METHODS = (SIM_METHOD, MAIN)
UP_MM = 195.0  # the simulated rig's eyeball-to-scene-camera height (scene frame), kept in the sweeps
FORWARD_MM = (0.0, 10.0, 25.0, 50.0)  # decision 270
KAPPA_H = (0.0, 2.0, 4.0, 6.0, 8.0)
KAPPA_V = (-4.0, -2.0, 0.0, 2.0, 4.0)
SIM_KAPPA = (3.0, -1.0)
ARROW_SCALE = 5.0  # simulated error vectors drawn ×5 (decision 272); the real ones ×1, they are 10-20°
MIN_ERROR_DEG = 0.2  # the epipolar angle is only taken where there is an error to point somewhere
BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}


def project(K: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """A scene-frame point (mm) into scene-image pixels (undistorted). Works for points behind the camera too:
    the epipole of an eyeball behind the scene camera is still where the epipolar lines meet."""
    q = np.asarray(K, float) @ np.asarray(p, float)
    return float(q[0] / q[2]), float(q[1] / q[2])


def epipolar(epipole: np.ndarray, target: np.ndarray, err: np.ndarray) -> tuple[float, float, float]:
    """(angle between the error and the epipolar line, 0-90°; the error's signed length along the line, + away from
    the epipole; across it, + clockwise in the image) for one target. err in degrees (horizontal, vertical)."""
    d = np.asarray(target, float) - np.asarray(epipole, float)
    d = d / np.linalg.norm(d)
    e = np.asarray(err, float)
    along, across = float(e @ d), float(d[0] * e[1] - d[1] * e[0])
    return float(np.degrees(np.arctan2(abs(across), abs(along)))), along, across


def true_epipole(rig: Rig, eye_centre_mm: tuple[float, float, float], K: np.ndarray = SCENE_LENS.K) -> tuple[float, float]:
    return project(K, RigGeometry.from_rig(rig).eye_to_scene(np.asarray(eye_centre_mm, float)))


def vectors(folder: Path, method: str, fit_m: float, inputs: str = "pupil") -> list[dict[str, object]]:
    """Per grid target: the polynomial's error vector when fitted on the fit_m board, its image position, the
    predicted exact parallax, and its epipolar components."""
    tr, targets = inputs_for(folder, inputs)
    K = tr.session.scene_lens.K
    ev = evaluate(tr)
    eye = np.median([[g["eye_x"], g["eye_y"], g["eye_z"]] for g in ev.gaze_rows], axis=0)
    epi = np.array(project(K, eye))
    grid = [t for t in targets if not t.is_calibration]
    segs = {g.step: g for g in tr.session.segments}
    on = [t for t in grid if t.distance_m == fit_m]
    p = BASE[method]
    if len(on) < p.n_terms:
        return []
    m = fit(p, [t.point for t in on], np.array([t.truth for t in on]))
    fit_depth = float(np.median([t.target[2] for t in on]))
    rows: list[dict[str, object]] = []
    for t in grid:
        combined, h, v = score(m, t)
        pred = np.median(m.predict_stacked(t.stacked), axis=0)
        tpx, gpx = np.array(project(K, t.target)), np.array(project(K, direction_of(pred)[0]))
        ph, pv = parallax(eye, t.target[None, :], fit_depth)[0]
        crossing = eye + (t.target - eye) * (fit_depth - eye[2]) / (t.target[2] - eye[2])  # where the eye's line meets
        ppx = np.array(project(K, crossing)) - tpx  # the fitting depth: the exact parallax in pixels (decision 274)
        ang, along, across = epipolar(epi, tpx, np.array([h, v]))
        rows.append({"session": folder.name, "subject": str(tr.session.info.get("subject", "?")), "method": method,
                     "fit_m": fit_m, "board_m": t.distance_m, "grid_pos": segs[t.step].grid_pos,
                     "combined": combined, "signed_h": h, "signed_v": v, "parallax_h": float(ph), "parallax_v": float(pv),
                     "target_px": (float(tpx[0]), float(tpx[1])), "gaze_px": (float(gpx[0]), float(gpx[1])),
                     "error_px_h": float(gpx[0] - tpx[0]), "error_px_v": float(gpx[1] - tpx[1]),
                     "parallax_px_h": float(ppx[0]), "parallax_px_v": float(ppx[1]),
                     "epipole_px": (float(epi[0]), float(epi[1])), "epipolar_angle": ang, "along": along,
                     "across": across, "image_size": tuple(tr.session.scene_lens.resolution)})
    return rows


def board_summary(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    """Per board: medians, the spread of the vectors over its targets (SD, horizontal and vertical), the epipolar
    angle (where the error is > 0.2°), and how well the variation after taking out the board's mean vector matches
    the predicted variation (decision 268)."""
    out: list[dict[str, object]] = []
    for b in BOARDS:
        rs = [r for r in rows if r["board_m"] == b]
        if not rs:
            continue
        h, v = np.array([r["signed_h"] for r in rs], float), np.array([r["signed_v"] for r in rs], float)
        ph, pv = np.array([r["parallax_h"] for r in rs], float), np.array([r["parallax_v"] for r in rs], float)
        angles = [float(r["epipolar_angle"]) for r in rs if float(np.hypot(float(r["signed_h"]), float(r["signed_v"])))  # type: ignore[arg-type]
                  > MIN_ERROR_DEG]
        out.append({k: rs[0][k] for k in ("session", "subject", "method", "fit_m")} | {
            "board_m": b, "combined": float(np.median([float(r["combined"]) for r in rs])),  # type: ignore[arg-type]
            "signed_h": float(np.median(h)), "signed_v": float(np.median(v)),
            "spread_h": float(np.std(h)), "spread_v": float(np.std(v)),
            "parallax_h": float(np.median(ph)), "parallax_v": float(np.median(pv)),
            "predicted_spread_h": float(np.std(ph)), "predicted_spread_v": float(np.std(pv)),
            **{f"{k}_{a}": float(np.std([float(r[f"{src}_{a}"]) for r in rs]))  # type: ignore[arg-type]
               for k, src in (("spread_px", "error_px"), ("predicted_spread_px", "parallax_px")) for a in "hv"},
            "epipolar_angle": float(np.median(angles)) if angles else float("nan"),
            "along": float(np.median([float(r["along"]) for r in rs])),  # type: ignore[arg-type]
            "across": float(np.median([float(r["across"]) for r in rs])),  # type: ignore[arg-type]
            "variation_rms_h": float(np.sqrt(np.mean(((h - h.mean()) - (ph - ph.mean())) ** 2))),
            "variation_rms_v": float(np.sqrt(np.mean(((v - v.mean()) - (pv - pv.mean())) ** 2)))})
    return out


BOARD_KEYS = ("combined", "signed_h", "signed_v", "spread_h", "spread_v", "parallax_h", "parallax_v",
              "predicted_spread_h", "predicted_spread_v", "spread_px_h", "spread_px_v", "predicted_spread_px_h",
              "predicted_spread_px_v", "epipolar_angle", "along", "across", "variation_rms_h",
              "variation_rms_v")


# ---- simulation ----

def sim_cases() -> list[tuple[str, str, float, Rig, tuple[float, float]]]:
    """(case, sweep, x value, rig, kappa) for every simulated setting (decision 270)."""
    cases = [(f"forward {f:g} mm", "forward", f, rig_with_scene_offset(RIG_V1, EYE_IN_EYE_CAMERA_MM, (0.0, -UP_MM, f)),
              SIM_KAPPA) for f in FORWARD_MM]
    as_is = -RigGeometry.from_rig(RIG_V1).eye_to_scene(np.asarray(EYE_IN_EYE_CAMERA_MM, float))
    cases.append(("rig as is", "forward", float(as_is[2]), RIG_V1, SIM_KAPPA))
    cases += [(f"kappa h {k:g}°", "kappa h", k, RIG_V1, (k, 0.0)) for k in KAPPA_H]
    cases += [(f"kappa v {k:g}°", "kappa v", k, RIG_V1, (0.0, k)) for k in KAPPA_V]
    return cases


def simulated(root: Path) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    targets: list[dict[str, object]] = []
    boards: list[dict[str, object]] = []
    for i, (case, sweep, x, rig, kappa) in enumerate(sim_cases()):
        folder = simulate_session(root / f"2026-01-01_{i:06d}_SIM1_full", order="solo_full", rig=rig, kappa_deg=kappa,
                                  subject="SIM1")
        true_epi = true_epipole(rig, EYE_IN_EYE_CAMERA_MM)
        for method in REAL_METHODS:
            for fit_m in FIT_DISTANCES:
                vs = vectors(folder, method, fit_m)
                extra = {"case": case, "sweep": sweep, "x": x, "true_epipole_px": true_epi}
                targets += [{**r, **extra} for r in vs]
                boards += [{**r, **extra} for r in board_summary(vs)]
    return targets, boards


# ---- figures ----

def _drawing(fig: go.Figure, rows: list[dict[str, object]], row: int, col: int, legend: bool, scale: float) -> None:
    w, h = rows[0]["image_size"]  # type: ignore[misc]
    fig.add_shape(type="rect", x0=0, y0=0, x1=w, y1=h, line=dict(color="#888"), row=row, col=col)
    ex, ey = rows[0]["epipole_px"]  # type: ignore[misc]
    lo_x, hi_x, lo_y, hi_y = -0.15 * w, 1.15 * w, -0.15 * h, 1.15 * h
    for r in rows:
        tx, ty = r["target_px"]  # type: ignore[misc]
        far = np.array([tx, ty]) + 3 * max(w, h) * (np.array([tx, ty]) - np.array([ex, ey])) / np.hypot(tx - ex, ty - ey)
        near = (ex, ey) if lo_x <= ex <= hi_x and lo_y <= ey <= hi_y else (tx - (far[0] - tx), ty - (far[1] - ty))
        fig.add_trace(go.Scatter(x=[near[0], far[0]], y=[near[1], far[1]], mode="lines", hoverinfo="skip",
                                 line=dict(color="#ccc", width=1), showlegend=False), row, col)
    for b, colour in BOARD_COLOURS.items():
        rs = [r for r in rows if r["board_m"] == b]
        if not rs:
            continue
        for r in rs:
            tx, ty = r["target_px"]  # type: ignore[misc]
            gx, gy = r["gaze_px"]  # type: ignore[misc]
            fig.add_trace(go.Scatter(x=[tx, tx + scale * (gx - tx)], y=[ty, ty + scale * (gy - ty)],
                                     mode="lines+markers", line=dict(color=colour, width=2),
                                     marker=dict(symbol=["circle", "arrow"], angleref="previous", size=[7, 12],
                                                 color=colour), legendgroup=f"b{b}", showlegend=False), row, col)
        if legend:
            fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines+markers", line=dict(color=colour, width=2),
                                     marker=dict(color=colour), name=f"{b:g} m board: target and its error",
                                     legendgroup=f"b{b}"), row, col)
    inside = lo_x <= ex <= hi_x and lo_y <= ey <= hi_y
    px, py = (ex, ey) if inside else (float(np.clip(ex, lo_x, hi_x)), float(np.clip(ey, lo_y, hi_y)))
    far_away = max(abs(ex), abs(ey)) > 1e5  # camera offset only sideways / up-down: the epipole is at infinity
    label = ("epipole" if inside else f"epipole at infinity ({'below' if ey > 0 else 'above'})" if far_away
             else f"epipole → ({ex:.0f}, {ey:.0f}) px")
    fig.add_trace(go.Scatter(x=[px], y=[py], mode="markers+text", text=[label],
                             textposition="bottom right" if py < 0 else "top right",
                             marker=dict(symbol="x" if inside else "triangle-down" if ey > hi_y else "triangle-up",
                                         size=14, color="black"),
                             name="epipole (eyeball seen from the scene camera)", legendgroup="epi",
                             showlegend=legend), row, col)
    fig.update_xaxes(range=[lo_x, hi_x], showgrid=False, title_text="scene image x (px)", row=row, col=col)
    fig.update_yaxes(range=[hi_y, lo_y], showgrid=False, scaleanchor=f"x{'' if (row, col) == (1, 1) else (row - 1) * 2 + col}",
                     title_text="scene image y (px)", row=row, col=col)


def _median_real(rows: list[dict[str, object]], fit_m: float) -> list[dict[str, object]]:
    """S01's runs: per target (board, grid position), the median image positions and error over the runs."""
    out = []
    rs = [r for r in rows if r["fit_m"] == fit_m and r["method"] == SIM_METHOD]
    for b in BOARDS:
        for g in range(9):
            t = [r for r in rs if r["board_m"] == b and r["grid_pos"] == g]
            if t:
                def med(k: str, t: list[dict[str, object]] = t) -> tuple[float, ...]:
                    return tuple(float(x) for x in np.median(np.array([r[k] for r in t], float), axis=0))
                out.append({"board_m": b, "target_px": med("target_px"), "gaze_px": med("gaze_px"),
                            "epipole_px": med("epipole_px"), "image_size": t[0]["image_size"]})
    return out


def figure_vectors(real: list[dict[str, object]], sim: list[dict[str, object]], real_only: bool = False) -> go.Figure:
    up = [r for r in sim if r["case"] == "forward 0 mm" and r["fit_m"] == 1.0 and r["method"] == SIM_METHOD]
    fwd = [r for r in sim if r["case"] == "forward 50 mm" and r["fit_m"] == 1.0 and r["method"] == SIM_METHOD]
    panels = [(_median_real(real, 1.0), "Real S01 (median of the runs), fitted at 1 m · errors ×1", 1.0),
              (_median_real(real, 2.0), "Real S01 (median of the runs), fitted at 2 m · errors ×1", 1.0),
              (up, f"Simulated, camera only above the eyeball, fitted at 1 m · errors ×{ARROW_SCALE:g}", ARROW_SCALE),
              (fwd, f"Simulated, camera 50 mm forward, fitted at 1 m · errors ×{ARROW_SCALE:g}", ARROW_SCALE)]
    if real_only:  # PCCR: the simulator has no glints
        panels = panels[:2]
    fig = make_subplots(rows=len(panels) // 2, cols=2, subplot_titles=[t for _, t, _ in panels],
                        horizontal_spacing=0.08, vertical_spacing=0.12)
    for i, (rows, _, scale) in enumerate(panels):
        if rows:
            _drawing(fig, rows, i // 2 + 1, i % 2 + 1, legend=i == 0, scale=scale)
    fig.update_layout(title="E7d · Parallax error vectors and epipolar lines (polynomial: ellipse + size)", width=1700,
                      height=900 if real_only else 1400, template="plotly_white",
                      margin=dict(t=200, b=260 if real_only else 150),
                      legend=dict(orientation="h", y=1.04, yanchor="bottom", font=dict(size=12)))
    fig.add_annotation(text="<b>How to read:</b> each dot is a target in the scene image (grey box: the image), its arrow "
                            f"the polynomial's error, scaled as each title says (real 10-20°, simulated 5-7°), from the target to where the gaze lands.<br>Grey lines: "
                            "epipolar lines, from the epipole (the eyeball seen from the scene camera) through each target. "
                            "Mardanbegi & Hansen 2012: errors point along these lines;<br>with the camera only above the eye "
                            "the epipole is far away and every arrow is the same; a forward offset brings it in and makes them "
                            "vary. Real arrows also carry the eye moving between boards (F31).",
                       xref="paper", yref="paper", x=0, y=-0.2 if real_only else -0.05, yanchor="top", xanchor="left",
                       showarrow=False, align="left", font=dict(size=12, color="#444"))
    return fig


def figure_sweeps(boards: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=2, cols=3, horizontal_spacing=0.07, vertical_spacing=0.18, subplot_titles=(
        "Forward offset: spread over a board, horizontal", "Forward offset: spread over a board, vertical",
        "Forward offset: angle to the epipolar line", "Kappa: combined parallax", "Kappa: signed horizontal (+ right)",
        "Kappa: signed vertical (+ below)"))
    rs = [r for r in boards if r["method"] == SIM_METHOD and r["fit_m"] == 1.0]
    for b in (2.0, 3.0):
        colour = BOARD_COLOURS[b]
        fw = sorted((r for r in rs if r["sweep"] == "forward" and r["board_m"] == b), key=lambda r: float(r["x"]))  # type: ignore[arg-type]
        for col, key in enumerate(("spread_h", "spread_v", "epipolar_angle"), start=1):
            fig.add_trace(go.Scatter(x=[r["x"] for r in fw], y=[r[key] for r in fw], mode="lines+markers",
                                     line=dict(color=colour), name=f"{b:g} m board (fitted at 1 m)", legendgroup=f"b{b}",
                                     showlegend=col == 1), 1, col)
        for sweep, dash in (("kappa h", "solid"), ("kappa v", "dash")):
            kp = sorted((r for r in rs if r["sweep"] == sweep and r["board_m"] == b), key=lambda r: float(r["x"]))  # type: ignore[arg-type]
            for col, key in enumerate(("combined", "signed_h", "signed_v"), start=1):
                fig.add_trace(go.Scatter(x=[r["x"] for r in kp], y=[r[key] for r in kp], mode="lines+markers",
                                         line=dict(color=colour, dash=dash), legendgroup=f"{sweep}{b}",
                                         name=f"{b:g} m board, {'horizontal' if sweep == 'kappa h' else 'vertical'} kappa "
                                              f"swept", showlegend=col == 1), 2, col)
    for col in (1, 2, 3):
        fig.update_xaxes(title_text="scene camera forward of the eyeball (mm)", row=1, col=col)
        fig.update_xaxes(title_text="kappa (°)", row=2, col=col)
    fig.update_yaxes(title_text="SD over the board (°)", rangemode="tozero", row=1, col=1)
    fig.update_yaxes(rangemode="tozero", row=1, col=2)
    fig.update_yaxes(title_text="median angle (°)", range=[0, 90], row=1, col=3)
    fig.update_yaxes(title_text="parallax (°)", rangemode="tozero", row=2, col=1)
    fig.update_layout(title="E7d · Simulated: what a forward offset and kappa do to parallax (polynomial: ellipse + size)",
                      width=1700, height=1100, template="plotly_white", margin=dict(t=200, b=150),
                      legend=dict(orientation="h", y=1.04, yanchor="bottom", font=dict(size=12)))
    fig.add_annotation(text="<b>How to read:</b> perfect simulated sessions, the polynomial fitted at 1 m and tested on the "
                            "2 m and 3 m boards. Top: the scene camera kept 195 mm above the eyeball and moved forward (the last "
                            "point is the rig as it is):<br>the spread of the error vectors over a board's 9 targets (0 = the "
                            "same vector everywhere) and their median angle to the epipolar line (0 = along it). Bottom: "
                            "kappa swept, the rig as is (solid: horizontal kappa, dashed: vertical).",
                       xref="paper", yref="paper", x=0, y=-0.1, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** E7(d): Mardanbegi & Hansen 2012's three predictions for the parallax of a mapping
fitted at one distance: (1) 0 at the fitting distance, growing faster for closer targets; (2) error vectors along
the epipolar lines, the same everywhere when the scene camera is offset only sideways or up/down, varying with a
forward offset; (3) kappa barely changes parallax.

**How it is computed.** Simulation: perfect sessions (`solo_full`) with the scene camera 195 mm above the eyeball and
0-50 mm forward, the rig as is, and kappa swept (horizontal 0-8° with vertical 0; vertical −4…4° with horizontal 0);
the "ellipse + size" polynomial (smallest own error, F29), also the 6-term, fitted on all 9 targets at 1 m or 2 m.
Real: S01's pilot runs, the same polynomials (E7(c)'s vectors). Per target: the signed error (horizontal + right,
vertical + below), the exact predicted parallax, the angle to the epipolar line and the error's length along and
across it. Per board: medians, the spread (SD over its targets), and `variation_rms`: after taking out the board's
mean vector (on real data, the re-seating shift, F31), the RMS difference between measured and predicted variation.
Kappa across people waits for the five people (#43).

**results.csv.** `level` target / board for `source` real and sim (sim: `case`, `sweep`, `x`), `pooled` (real,
per method, fit and board)."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    real_t: list[dict[str, object]] = []
    real_b: list[dict[str, object]] = []
    for s in sessions:
        for method in REAL_METHODS:
            for fit_m in FIT_DISTANCES:
                vs = vectors(s.folder, method, fit_m)
                real_t += vs
                real_b += board_summary(vs)
    pooled = []
    for method in REAL_METHODS:
        for fit_m in FIT_DISTANCES:
            for b in BOARDS:
                rs = [r for r in real_b if r["method"] == method and r["fit_m"] == fit_m and r["board_m"] == b]
                if rs:
                    pooled.append({"level": "pooled", "source": "real", "method": method, "fit_m": fit_m, "board_m": b,
                                   **_pool(rs, BOARD_KEYS)})
    with tempfile.TemporaryDirectory() as tmp:
        sim_t, sim_b = simulated(Path(tmp))
    rows = ([{"level": "target", "source": "real", **r} for r in real_t] + [{"level": "board", "source": "real", **r}
            for r in real_b] + pooled + [{"level": "target", "source": "sim", **r} for r in sim_t]
            + [{"level": "board", "source": "sim", **r} for r in sim_b])
    return ExperimentResult(rows, figure_vectors(real_t, sim_t), ABOUT, extra_figures={"figure_sweeps": figure_sweeps(sim_b)})


EXPERIMENTS["E7d"] = Experiment("E7d", "Does the parallax behave as Mardanbegi & Hansen 2012 predict?", run)
