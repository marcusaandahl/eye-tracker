"""SIZES: realistic error sizes measured from real sessions (issue #26, PRD 09, DECISIONS 210-212).

    uv run experiment SIZES [sessions...]

Each person sits in the same chin rest for several sessions, so their real eyeball and kappa
hardly change: how much the pipeline's estimates move between their sessions is measurement
error. That spread (SD, with MAD × 1.48 beside it) is the realistic size of the eyeball and kappa
errors. The ellipse's frame-to-frame wobble while holding still on a target sizes the pupil
noise. Scene camera and target errors cannot be measured from the data: literature values
(research/2026-12-01-realistic-error-sizes.md). E10 sweeps each error to twice the larger of the
measured and literature size.
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData, track
from et_analysis.report_figures import GROUPS
from et_core.gaze import SETTLE_S, EyeTrack

# error -> (unit, literature size, source, measured here?)
ERRORS: dict[str, tuple[str, float, str, bool]] = {
    "eyeball x": ("mm", 1.0, "~1 mm, reasoned (no measured value found; Świrski 2013, Dierkes 2018/19)", True),
    "eyeball y": ("mm", 1.0, "~1 mm, reasoned (as x)", True),
    "eyeball z": ("mm", 1.0, "~1 mm, reasoned (as x)", True),
    "kappa horizontal": ("°", 1.0, "0.6–1° RMS after a 1-point calibration (Guestrin & Eizenman)", True),
    "kappa vertical": ("°", 1.0, "0.6–1° RMS after a 1-point calibration (Guestrin & Eizenman)", True),
    "ellipse centre": ("px", 1.7, "EllSeg 0.3–1.7 px median centre error (Kothari 2021)", True),
    "ellipse axes": ("px", 1.7, "taken as the centre's (no separate value found)", True),
    "ellipse angle": ("°", 5.0, "no value found; a guess", True),
    "scene camera position": ("mm", 1.0, "tape ±0.5 mm + sighting (OIML R 35-1, not verified)", False),
    "scene camera tilt": ("°", 1.0, "~1°, no source", False),
    "target depth": ("mm", 12.0, "AprilTag depth ~1–12 mm at 1–3 m (from Abbas 2019, Wang & Olson 2016)", False),
}


def spread(values: Iterable[float]) -> tuple[float, float]:
    """(SD, MAD × 1.4826) of a person's sessions; NaN with fewer than two."""
    v = np.asarray([x for x in values if np.isfinite(x)], float)
    if len(v) < 2:
        return float("nan"), float("nan")
    return float(np.std(v, ddof=1)), float(1.4826 * np.median(np.abs(v - np.median(v))))


def _wrap(angles_deg: np.ndarray) -> np.ndarray:
    """Ellipse angles are only defined up to 180°: deviations from the median, wrapped into ±90°."""
    d = angles_deg - np.median(angles_deg)
    return (d + 90.0) % 180.0 - 90.0


def ellipse_wobble(tr: EyeTrack, positions: Iterable[int] | None = None) -> dict[str, float]:
    """Median over the targets (optionally only some grid positions) of the ellipse's SD within
    each hold, after settling: centre (mean of x and y), axes (mean of major and minor), angle."""
    keep = set(positions) if positions is not None else None
    per: dict[str, list[float]] = {"centre_px": [], "axes_px": [], "angle_deg": []}
    for g in tr.session.segments:
        if g.tag_id is None or (keep is not None and g.grid_pos not in keep):
            continue
        es = [f.eye.ellipse for f in tr.frames if f.eye is not None and g.start + SETTLE_S <= f.t < g.end]
        if len(es) < 5:
            continue
        c = np.array([e.center for e in es])
        ax = np.array([[e.major, e.minor] for e in es])
        per["centre_px"].append(float(np.mean(c.std(axis=0, ddof=1))))
        per["axes_px"].append(float(np.mean(ax.std(axis=0, ddof=1))))
        per["angle_deg"].append(float(np.std(_wrap(np.array([e.angle for e in es])), ddof=1)))
    return {k: float(np.median(v)) if v else float("nan") for k, v in per.items()}


ABOUT = """**What it shows.** How big each error really is, to size the simulated errors of E10 and E11.

**How it is measured.** Each person's sessions are repeats in the same chin rest, so the spread of the
pipeline's estimates between them is measurement error: the SD over a person's sessions (MAD × 1.48
beside it, which ignores a single failed run), then the median over people. Eyeball centre: pye3d's
fixed eyeball in the eye camera's axes (x right, y down, z out of the lens). Kappa: the fitted angles.
Ellipse: the SD within each target's hold after settling, median over targets and sessions. This
wobble also holds the eye's own small movements (drift, micro-saccades), so it is an **upper bound**
on the detection noise. Scene camera and target errors cannot be measured from the data: their
literature values are used (`kind` = literature).

**Sweep size.** E10 sweeps each error from 0 to twice the larger of the measured SD and the literature
value.

**results.csv.** `level` person / pooled per error: measured SD and MAD, literature value and source,
sweep size; `level` grid per grid group for the ellipse wobble."""


def _eyeball(tr: EyeTrack) -> np.ndarray:
    """The fixed eyeball (median over warmed-up frames), eye camera axes, mm."""
    return np.median([f.eye.eye_cam for f in tr.frames if f.eye is not None and f.eye.warmed_up], axis=0)


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    by_person: dict[str, list[SessionData]] = {}
    for s in sessions:
        by_person.setdefault(s.subject, []).append(s)
    rows: list[dict[str, object]] = []
    measured: dict[str, dict[str, tuple[float, float]]] = {}  # error -> subject -> (SD, MAD)
    for subject, ss in sorted(by_person.items()):
        tracks = [track(s.folder) for s in ss]
        eyes = np.array([_eyeball(t) for t in tracks])
        kappas = np.array([[s.evaluation.kappa.horizontal_deg, s.evaluation.kappa.vertical_deg] for s in ss])
        wob = [ellipse_wobble(t) for t in tracks]
        values = {"eyeball x": spread(eyes[:, 0]), "eyeball y": spread(eyes[:, 1]), "eyeball z": spread(eyes[:, 2]),
                  "kappa horizontal": spread(kappas[:, 0]), "kappa vertical": spread(kappas[:, 1])}
        for key, name in (("centre_px", "ellipse centre"), ("axes_px", "ellipse axes"), ("angle_deg", "ellipse angle")):
            v = float(np.median([w[key] for w in wob]))
            values[name] = (v, v)  # already a within-hold SD
        for name, (sd, mad) in values.items():
            measured.setdefault(name, {})[subject] = (sd, mad)
            rows.append({"level": "person", "subject": subject, "error": name, "unit": ERRORS[name][0],
                         "measured_sd": sd, "measured_mad": mad, "sessions": len(ss)})
        for group, positions in GROUPS.items():
            w = [ellipse_wobble(t, positions) for t in tracks]
            rows.append({"level": "grid", "subject": subject, "error": f"ellipse wobble, {group}", "unit": "px / °",
                         "centre_px": float(np.median([x["centre_px"] for x in w])),
                         "axes_px": float(np.median([x["axes_px"] for x in w])),
                         "angle_deg": float(np.median([x["angle_deg"] for x in w]))})

    for name, (unit, lit, source, is_measured) in ERRORS.items():
        per = measured.get(name, {})
        sd = float(np.nanmedian([v[0] for v in per.values()])) if per and is_measured else float("nan")
        mad = float(np.nanmedian([v[1] for v in per.values()])) if per and is_measured else float("nan")
        biggest = max(v for v in (sd, lit) if np.isfinite(v))
        rows.append({"level": "pooled", "subject": "", "error": name, "unit": unit, "kind":
                     "measured" if is_measured else "literature", "measured_sd": sd, "measured_mad": mad,
                     "literature": lit, "literature_source": source, "sweep_to": 2 * biggest})
    return ExperimentResult(rows, _figure(rows), ABOUT)


def _figure(rows: list[dict[str, object]]) -> go.Figure:
    pooled = [r for r in rows if r["level"] == "pooled"]
    units = ["mm", "°", "px"]
    fig = make_subplots(rows=1, cols=3, horizontal_spacing=0.12,
                        subplot_titles=[f"Errors in {u}" for u in ("mm", "degrees", "pixels")])
    for col, unit in enumerate(units, start=1):
        rs = [r for r in pooled if r["unit"] == unit]
        names = [str(r["error"]) for r in rs]
        for key, label, colour in (("measured_sd", "measured: SD between sessions (or within a hold)", "#1f77b4"),
                                   ("measured_mad", "measured: MAD × 1.48", "#9ecae1"),
                                   ("literature", "literature", "#ff7f0e"),
                                   ("sweep_to", "E10 sweeps to", "#bbbbbb")):
            fig.add_trace(go.Bar(y=names, x=[r[key] for r in rs], orientation="h", name=label, marker_color=colour,
                                 legendgroup=key, showlegend=col == 1), 1, col)
        fig.update_xaxes(title_text=unit, row=1, col=col)
    fig.update_layout(title="SIZES · How big is each error? Measured from repeat sessions vs the literature",
                      barmode="group", width=1600, height=600, template="plotly_white", margin=dict(l=160, b=190),
                      legend=dict(orientation="h", y=-0.15))
    fig.add_annotation(text="Measured = spread of a person's estimates between their sessions in the same chin rest "
                            "(median over people).<br>Ellipse: wobble within a target's hold, an upper bound on "
                            "detection noise. No blue bar = not measurable from the data (scene camera, target "
                            "depth): the literature value is used.",
                       xref="paper", yref="paper", x=-0.08, y=-0.32, showarrow=False, align="left",
                       font=dict(size=11, color="#555"), xanchor="left")
    return fig


EXPERIMENTS["SIZES"] = Experiment("SIZES", "How big is each error, measured from repeat sessions?", run)
