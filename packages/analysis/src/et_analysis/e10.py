"""E10: one simulated error at a time, swept (issue #27, PRD 09, DECISIONS 213-216).

    uv run experiment E10 [sessions...]

A perfect simulation of today's rig (S01's measured eye and kappa) gets one error at a time,
from 0 to beyond its realistic size (SIZES, measured from the given real sessions). Fixed
errors are swept both ways; random ones (ellipse noise, target depth noise) from 0 up, each
size run with 5 seeds. Per size: the median error at known depth at 1, 2 and 3 m, and for the
fixed errors the signed vertical error. Next to it: the realistic size (shaded) and the real
pooled error (E1), so it shows which error could explain how much of reality.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis import sizes as sizes_mod
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, board_signed, pooled)
from et_core.gaze import EyeTrack, Evaluation, GazeSettings, Knobs, evaluate, track_eye
from et_core.rig_geometry import RigGeometry
from et_core.session import load_session
from et_sim.simulator import simulate_current_rig

BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
SEEDS = 5
STEPS = 8


@dataclass(frozen=True)
class Error:
    unit: str
    random: bool
    sizes_key: str  # where SIZES has its size
    what: str  # the panel's explanation


ERRORS: dict[str, Error] = {
    "eyeball x": Error("mm", False, "eyeball x", "pye3d's eyeball centre off to the side (eye camera's x)"),
    "eyeball y": Error("mm", False, "eyeball y", "eyeball centre off up/down (eye camera's y, + = down)"),
    "eyeball z": Error("mm", False, "eyeball z", "eyeball centre off in depth (+ = further from the eye camera)"),
    "kappa horizontal": Error("°", False, "kappa horizontal", "kappa fitted wrong sideways (one-point calibration)"),
    "kappa vertical": Error("°", False, "kappa vertical", "kappa fitted wrong up/down (+ = gaze turned up)"),
    "scene camera height": Error("mm", False, "scene camera position", "scene camera measured too high/low (+ = lower)"),
    "scene camera tilt": Error("°", False, "scene camera tilt", "scene camera's tilt measured wrong"),
    "target offset": Error("mm", False, "target depth", "every target measured too high/low (+ = lower)"),
    "target depth noise": Error("mm", True, "target depth", "each target's distance off by its own random amount (SD)"),
    "ellipse centre": Error("px", True, "ellipse centre", "pupil centre noise per frame (SD)"),
    "ellipse axes": Error("px", True, "ellipse axes", "pupil ellipse size noise per frame (SD)"),
    "ellipse angle": Error("°", True, "ellipse angle", "pupil ellipse angle noise per frame (SD)"),
}

SETTINGS = GazeSettings(refraction=False)  # the simulator has no cornea (findings F2)


def base_session(folder: Path) -> Path:
    """A perfect session of today's rig with S01's eye and kappa (DECISIONS 213)."""
    return simulate_current_rig(Path(folder) / "2026-01-01_000000_SIM_full")


def _knobs(name: str, size: float, geo: RigGeometry, seed: int) -> Knobs:
    if name.startswith("eyeball"):
        axis = np.eye(3)["xyz".index(name[-1])]
        return Knobs(eyeball_offset_mm=tuple(float(x) for x in geo.eye_dir_to_rig(axis * size)))  # type: ignore[arg-type]
    return {"kappa horizontal": Knobs(kappa_error_deg=(size, 0.0)),
            "kappa vertical": Knobs(kappa_error_deg=(0.0, size)),
            "scene camera height": Knobs(scene_camera_offset_mm=(0.0, size, 0.0)),
            "scene camera tilt": Knobs(scene_camera_tilt_error_deg=size),
            "target offset": Knobs(target_offset_mm=(0.0, size, 0.0)),
            "target depth noise": Knobs(target_noise_sd_mm=size, seed=seed)}.get(name, Knobs())


def sweep_all(base: Path, sizes: dict[str, tuple[float, float]], steps: int = STEPS,
              seeds: int = SEEDS) -> list[dict[str, object]]:
    """Every error in `sizes` (name -> (realistic, sweep to)), swept. One row per error, size and board."""
    session = load_session(base)
    geo = RigGeometry.from_rig(session.require_rig())
    clean = track_eye(base, SETTINGS)
    rows: list[dict[str, object]] = []
    for name, (_, top) in sizes.items():
        err = ERRORS[name]
        values = np.linspace(0, top, steps + 1) if err.random else np.linspace(-top, top, 2 * steps + 1)
        for size in values:
            size = float(round(size, 9))
            per_seed: list[dict[float, tuple[float, float, float]]] = []
            for seed in (range(seeds) if err.random and size else [0]):
                if name.startswith("ellipse") and size:
                    noise = {"ellipse centre": (size, 0.0, 0.0), "ellipse axes": (0.0, size, 0.0),
                             "ellipse angle": (0.0, 0.0, size)}[name]
                    tr: EyeTrack = track_eye(base, replace(SETTINGS, ellipse_noise=noise, seed=seed))
                    ev = evaluate(tr)
                else:
                    ev = evaluate(clean, _knobs(name, size, geo, seed))
                s = SessionData(base, "SIM", False, ev, {}, list(session.segments))
                meds = {m.distance_m: m.value for m in board_medians(s, KNOWN)}
                sg = board_signed(s)  # signed horizontal, vertical per board (DECISION 222)
                nan = (float("nan"), float("nan"))
                per_seed.append({d: (meds.get(d, float("nan")), sg.get(d, nan)[0], sg.get(d, nan)[1])
                                 for d in BOARD_COLOURS})
            for d in BOARD_COLOURS:
                errs = [p[d][0] for p in per_seed]
                rows.append({"error": name, "unit": err.unit, "size": size, "distance_m": d,
                             "median_deg": float(np.median(errs)), "spread_min_deg": float(np.min(errs)),
                             "spread_max_deg": float(np.max(errs)),
                             "signed_horizontal_deg": float(np.median([p[d][1] for p in per_seed])),
                             "signed_vertical_deg": float(np.median([p[d][2] for p in per_seed])),
                             "seeds": len(per_seed)})
    return rows


def at_realistic(rows: list[dict[str, object]], name: str, realistic: float) -> dict[float, float]:
    """Per board: the median error at the realistic size (the worse of ± for fixed errors), interpolated."""
    out = {}
    for d in BOARD_COLOURS:
        pts = sorted((float(r["size"]), float(r["median_deg"])) for r in rows  # type: ignore[arg-type]
                     if r["error"] == name and r["distance_m"] == d)
        if not pts:
            continue
        xs, ys = zip(*pts)
        sides = [realistic] if ERRORS[name].random else [-realistic, realistic]
        out[d] = float(max(np.interp(x, xs, ys) for x in sides))
    return out


def figure(rows: list[dict[str, object]], sizes: dict[str, tuple[float, float]], real_error_deg: float) -> go.Figure:
    names = list(sizes)
    cols = 3
    nrows = -(-len(names) // cols)
    titles = [f"<b>{n}</b> ({ERRORS[n].unit})<br><span style='font-size:11px'>{ERRORS[n].what}</span>" for n in names]
    fig = make_subplots(rows=nrows, cols=cols, subplot_titles=titles, vertical_spacing=0.09, horizontal_spacing=0.07)
    for i, name in enumerate(names):
        r, c = i // cols + 1, i % cols + 1
        realistic = sizes[name][0]
        lo = 0.0 if ERRORS[name].random else -realistic
        fig.add_vrect(x0=lo, x1=realistic, fillcolor="#2ca02c", opacity=0.15, line_width=0,  # type: ignore[arg-type]
                      row=r, col=c, exclude_empty_subplots=False)  # type: ignore[arg-type]
        at = at_realistic(rows, name, realistic)
        worst = max(at.values()) if at else float("nan")
        share = f"{100 * worst / real_error_deg:.0f} %" if real_error_deg == real_error_deg and real_error_deg else "?"
        xref = "x domain" if i == 0 else f"x{i + 1} domain"
        yref = "y domain" if i == 0 else f"y{i + 1} domain"
        fig.add_annotation(text=f"at its realistic size ({realistic:.2g} {ERRORS[name].unit}): "
                                + " · ".join(f"{d:g} m {v:.2f}°" for d, v in at.items())
                                + f"<br><b>at most {share} of the real {real_error_deg:.1f}°</b>",
                           xref=xref, yref=yref, x=0.02, y=0.98, xanchor="left", yanchor="top", showarrow=False,
                           align="left", font=dict(size=11, color="#2c6e2c"), bgcolor="rgba(255,255,255,0.8)")
        for d, colour in BOARD_COLOURS.items():
            pts = sorted((float(x["size"]), x) for x in rows if x["error"] == name and x["distance_m"] == d)  # type: ignore[arg-type]
            xs = [p[0] for p in pts]
            fig.add_trace(go.Scatter(x=xs, y=[p[1]["median_deg"] for p in pts], mode="lines+markers",
                                     line=dict(color=colour, width=2), marker=dict(size=4), name=f"{d:g} m: error",
                                     legendgroup=f"e{d}", showlegend=i == 0), r, c)
            if ERRORS[name].random:
                fig.add_trace(go.Scatter(x=xs + xs[::-1], y=[p[1]["spread_max_deg"] for p in pts]
                                         + [p[1]["spread_min_deg"] for p in pts][::-1], fill="toself",
                                         fillcolor=colour, opacity=0.12, line=dict(width=0), hoverinfo="skip",
                                         showlegend=False), r, c)
        sizes_here = sorted({float(x["size"]) for x in rows if x["error"] == name})  # type: ignore[arg-type]
        for key, label, dash in (("signed_horizontal_deg", "signed horizontal (+ = right)", "dot"),
                                 ("signed_vertical_deg", "signed vertical (+ = below)", "dash")):
            ys = [float(np.nanmedian([float(x[key]) for x in rows  # type: ignore[arg-type]
                                      if x["error"] == name and float(x["size"]) == z])) for z in sizes_here]  # type: ignore[arg-type]
            fig.add_trace(go.Scatter(x=sizes_here, y=ys, mode="lines", line=dict(color="black", width=1.5, dash=dash),
                                     name=f"{label}, mean of boards", legendgroup=key, showlegend=i == 0), r, c)
        fig.update_xaxes(title_text=f"size of the error ({ERRORS[name].unit})", title_font=dict(size=11),
                         row=r, col=c)
        fig.update_yaxes(title_text="error (°)", title_font=dict(size=11), row=r, col=c)
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color="#2ca02c", opacity=0.3, size=12,
                                                                             symbol="square"),
                             name="realistic size (SIZES)"))
    fig.update_layout(title="E10 · One error at a time in a perfect simulation of today's rig: how much error does "
                            "each one cause?", width=1700, height=420 * nrows + 260, template="plotly_white",
                      margin=dict(t=200, b=200), legend=dict(orientation="h", y=1.035, yanchor="bottom"))
    fig.add_annotation(text="<b>How to read:</b> each panel puts one error into a perfect simulation (today's rig, "
                            "S01's measured eye and kappa) and sweeps its size along the x-axis. Solid lines: median "
                            "combined error at known depth per board.<br>Black lines: the signed error averaged over "
                            "the boards, horizontal dotted (+ = right), vertical dashed (+ = below). Shaded bands (random errors): the spread over 5 seeds. Green area: "
                            "the realistic size measured by SIZES.<br>Green text: the error each board gets at that "
                            "realistic size, and what share of the real pooled error (E1) that is. A small share = "
                            "this error cannot explain the real error on its own.",
                       xref="paper", yref="paper", x=0, y=-0.065, showarrow=False, align="left",
                       font=dict(size=12, color="#444"), xanchor="left")
    return fig


ABOUT = """**What it shows.** Each error from the error budget put alone into a perfect simulation of today's
rig (calibration/, S01's measured eye and kappa, the real 1-2-3 m protocol; refraction off, as the
simulator has no cornea), and swept from 0 to twice the larger of its measured and literature size
(SIZES). Fixed errors are swept both ways; random ones from 0 up, 5 seeds per size.

**How it is computed.** Per size: the median error at known depth per board (as E1) and, for fixed
errors, the median signed vertical error (+ = below). The realistic size and the sweep size come from
SIZES run on the same real sessions; the red line is E1's pooled error on them.

**results.csv.** One row per error × size × board: median error, the spread over seeds, signed vertical
error, seeds."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    table = [r for r in sizes_mod.run(sessions, participants).rows if r["level"] == "pooled"]
    by_name = {str(r["error"]): r for r in table}
    sizes: dict[str, tuple[float, float]] = {}
    for name, err in ERRORS.items():
        r = by_name[err.sizes_key]
        measured = float(r["measured_sd"])  # type: ignore[arg-type]
        realistic = measured if np.isfinite(measured) else float(r["literature"])  # type: ignore[arg-type]
        sizes[name] = (realistic, float(r["sweep_to"]))  # type: ignore[arg-type]
    real = pooled([m for s in sessions for m in board_medians(s)])
    real_error = float(np.median(list(real.values()))) if real else float("nan")
    with tempfile.TemporaryDirectory() as tmp:
        rows = sweep_all(base_session(Path(tmp)), sizes)
    for r in rows:
        r["realistic"], r["sweep_to"] = sizes[str(r["error"])]
    return ExperimentResult(rows, figure(rows, sizes, real_error), ABOUT)


EXPERIMENTS["E10"] = Experiment("E10", "How much error does each error cause, alone, at realistic sizes?", run)
