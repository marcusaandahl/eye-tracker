"""E8: parallax, known depth vs "assume 1 m" (issue #24, PRD 06, DECISIONS 203-205; findings F18).

    uv run experiment E8 [sessions...]

Three results per session and board, then per person and pooled:
1. the shift: how far "assume 1 m" moves the gaze point compared with known depth, against
   the geometry's prediction (exact, and b × |1/d − 1/1 m|);
2. the signed vertical error at known depth and assuming 1 m (+ = below the target);
3. a least-squares fit of the "assume 1 m" signed error to  c + b × (1/1 m − 1/d):
   c = the offset left at every distance, b = the eye-to-scene-camera offset the parallax
   behaves as if it had, next to the b measured on the rig.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData
from et_analysis.report_figures import parallax_table

D_CAL_MM = 1000.0  # where kappa is fitted and what "assume 1 m" assumes
BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
Y_LIM_DEG = 8.0  # panels 2 and 3 show ±this; session points beyond it are drawn at the edge as ▲ / ▼


def _clip(ys: list[float]) -> tuple[list[float], list[str]]:
    return ([float(np.clip(y, -Y_LIM_DEG * 0.97, Y_LIM_DEG * 0.97)) for y in ys],
            ["triangle-up" if y > Y_LIM_DEG else "triangle-down" if y < -Y_LIM_DEG else "circle" for y in ys])
MEASURES = ("shift_deg", "predicted_deg", "approx_deg", "known_down_deg", "assume_1m_down_deg", "known_right_deg",
            "assume_1m_right_deg", "depth_mm", "b_mm")


def _fit_row(level: str, subject: str, session: str, depths: list[float], down: list[float], right: list[float],
             b_measured: float) -> dict[str, object]:
    """Both fits for one level: vertical (b = the up/down offset of the camera) and horizontal (DECISION 222)."""
    v, h = fit_parallax(depths, down), fit_parallax(depths, right)
    return {"level": level, "subject": subject, "session": session, "b_fit_mm": v.b_mm, "b_measured_mm": b_measured,
            "c_fit_deg": v.c_deg, "rms_deg": v.rms_deg, "b_fit_h_mm": h.b_mm, "c_fit_h_deg": h.c_deg,
            "rms_h_deg": h.rms_deg}


@dataclass(frozen=True)
class ParallaxFit:
    b_mm: float  # the offset the parallax behaves as if it had
    c_deg: float  # the error left at every distance; − = above the target
    rms_deg: float  # how well the line fits


def fit_parallax(depths_mm: Sequence[float], errors_deg: Sequence[float], d_cal_mm: float = D_CAL_MM) -> ParallaxFit:
    """Least squares: error = c + degrees(b × (1/d_cal − 1/d)), for signed vertical errors (+ = below)."""
    x = np.degrees(1 / d_cal_mm - 1 / np.asarray(depths_mm, float))  # degrees per mm of b
    y = np.asarray(errors_deg, float)
    A = np.column_stack([np.ones_like(x), x])
    (c, b), *_ = np.linalg.lstsq(A, y, rcond=None)
    rms = float(np.sqrt(np.mean((A @ [c, b] - y) ** 2)))
    return ParallaxFit(float(b), float(c), rms)


ABOUT = """**What it shows.** What assuming every target is 1 m away (when it is really 1, 2 or 3 m) does to
the gaze, on a rig whose scene camera sits above the eye.

1. *The shift:* how far "assume 1 m" moves the gaze point compared with the known-depth gaze point. It
   does not involve the target, so it only checks that parallax behaves as geometry predicts (exact
   angle per target, and the approximation b × |1/d − 1/1 m|, b = eye to scene camera across the line
   of sight).
2. *The signed vertical error:* how far the gaze point is above (−) or below (+) the target, at known
   depth and assuming 1 m. Keeping the sign matters: the known-depth gaze already sits ~2° above the
   target, and parallax moves it down, so it first cancels that offset and then overshoots; the
   error's size alone hides this (findings F18).
3. *The fit:* least squares of the "assume 1 m" signed error against c + b × (1/1 m − 1/d), per
   session and pooled. c is the error left at every distance (the unexplained offset); b is the
   offset the parallax behaves as if it had, next to the b measured on the rig.

**How it is computed.** Per board: medians over its targets' frames. Per person: median of their
sessions; pooled: median over people (each once). The pooled fit is fitted to the people's medians.

**results.csv.** `level` session / person / pooled per board (shift, predicted, approximation,
signed errors); `fit, session` / `fit, person` / `fit, pooled` (b fitted, b measured, c, rms)."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    per_session: dict[str, list[dict[str, float]]] = {}
    for s in sessions:
        table = parallax_table(s.evaluation)
        per_session[s.folder.name] = [dict(r) for r in table]  # type: ignore[arg-type]
        for r in table:
            rows.append({"level": "session", "subject": s.subject, "session": s.folder.name,
                         "distance_m": r["distance_m"], **{k: r[k] for k in MEASURES}})  # type: ignore[literal-required]
        rows.append(_fit_row("fit, session", s.subject, s.folder.name, [r["depth_mm"] for r in table],
                             [r["assume_1m_down_deg"] for r in table], [r["assume_1m_right_deg"] for r in table],
                             float(np.median([r["b_mm"] for r in table]))))

    # per person: median of their sessions per board; pooled: median over people
    subject_of = {s.folder.name: s.subject for s in sessions}
    subjects = sorted(set(subject_of.values()))
    person: dict[str, dict[float, dict[str, float]]] = {}
    for subject in subjects:
        tables = [t for name, t in per_session.items() if subject_of[name] == subject]
        for d in sorted({r["distance_m"] for t in tables for r in t}):
            vals = {k: float(np.median([r[k] for t in tables for r in t if r["distance_m"] == d])) for k in MEASURES}
            person.setdefault(subject, {})[d] = vals
            rows.append({"level": "person", "subject": subject, "session": "", "distance_m": d, **vals})
    for subject, boards in person.items():
        bs = list(boards.values())
        rows.append(_fit_row("fit, person", subject, "", [v["depth_mm"] for v in bs], [v["assume_1m_down_deg"] for v in bs],
                             [v["assume_1m_right_deg"] for v in bs], float(np.median([v["b_mm"] for v in bs]))))
    pooled: dict[float, dict[str, float]] = {}
    for d in sorted({d for b in person.values() for d in b}):
        pooled[d] = {k: float(np.median([b[d][k] for b in person.values() if d in b])) for k in MEASURES}
        rows.append({"level": "pooled", "subject": "", "session": "", "distance_m": d, **pooled[d]})
    ps = list(pooled.values())
    f = fit_parallax([p["depth_mm"] for p in ps], [p["assume_1m_down_deg"] for p in ps])
    fh = fit_parallax([p["depth_mm"] for p in ps], [p["assume_1m_right_deg"] for p in ps])
    rows.append(_fit_row("fit, pooled", "", "", [p["depth_mm"] for p in ps], [p["assume_1m_down_deg"] for p in ps],
                         [p["assume_1m_right_deg"] for p in ps], float(np.median([p["b_mm"] for p in ps]))))
    return ExperimentResult(rows, _figure(rows, pooled, f, fh), ABOUT)


def _figure(rows: list[dict[str, object]], pooled: dict[float, dict[str, float]], fit: ParallaxFit,
            fit_h: ParallaxFit | None = None) -> go.Figure:
    fig = make_subplots(rows=1, cols=3, horizontal_spacing=0.08, subplot_titles=(
        "1. Does assuming 1 m move the gaze<br>as geometry predicts?",
        "2. Where does the gaze land? Vertical (black:<br>+ = below) and horizontal (blue: + = right)",
        "3. Which camera offset b and constant<br>offset c explain the errors?"))
    sess = [r for r in rows if r["level"] == "session"]
    # 1. the shift
    for d, colour in BOARD_COLOURS.items():
        pts = [r for r in sess if r["distance_m"] == d]
        fig.add_trace(go.Scatter(x=[r["predicted_deg"] for r in pts], y=[r["shift_deg"] for r in pts], mode="markers",
                                 marker=dict(color=colour, size=9, opacity=0.7), name=f"{d:g} m board"), 1, 1)
    top = max([float(r["shift_deg"]) for r in sess] + [float(r["predicted_deg"]) for r in sess] + [1.0]) * 1.1  # type: ignore[arg-type]
    fig.add_trace(go.Scatter(x=[0, top], y=[0, top], mode="lines", line=dict(color="black", dash="dot", width=1),
                             name="y = x (as predicted)"), 1, 1)
    # 2. signed vertical error
    ds = sorted(pooled)
    for key, name, dash in (("known_down_deg", "known depth", "solid"), ("assume_1m_down_deg", "assume 1 m", "dash")):
        ys, sym = _clip([float(r[key]) for r in sess])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in sess], y=ys, mode="markers",
                                 marker=dict(color="#555", size=6, opacity=0.3, symbol=sym), showlegend=False,
                                 name=f"{name}, each session"), 1, 2)
        fig.add_trace(go.Scatter(x=ds, y=[pooled[d][key] for d in ds], mode="lines+markers",
                                 line=dict(color="black", width=3, dash=dash), name=f"{name} (pooled)"), 1, 2)
    for key, name, dash in (("known_right_deg", "known depth", "solid"), ("assume_1m_right_deg", "assume 1 m", "dash")):
        if key not in pooled[ds[0]]:
            continue
        ys, sym = _clip([float(r[key]) for r in sess])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + 0.04 for r in sess], y=ys, mode="markers",  # type: ignore[arg-type]
                                 marker=dict(color="#1f77b4", size=6, opacity=0.3, symbol=sym), showlegend=False,
                                 name=f"{name}, horizontal, each session"), 1, 2)
        fig.add_trace(go.Scatter(x=ds, y=[pooled[d][key] for d in ds], mode="lines+markers",
                                 line=dict(color="#1f77b4", width=3, dash=dash), name=f"{name}, horizontal (pooled)"), 1, 2)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=2)  # type: ignore[arg-type]
    # 3. the fit
    xs = np.linspace(0, max(1 / D_CAL_MM - 1 / pooled[d]["depth_mm"] for d in ds) * 1000 * 1.05, 50)  # 1/m units
    for r in [r for r in rows if r["level"] == "fit, session"]:
        pts = [p for p in sess if p["session"] == r["session"]]
        x = [1000 * (1 / D_CAL_MM - 1 / float(p["depth_mm"])) for p in pts]  # type: ignore[arg-type]
        ys, sym = _clip([float(p["assume_1m_down_deg"]) for p in pts])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=x, y=ys, mode="markers",
                                 marker=dict(color="#555", size=6, opacity=0.35, symbol=sym), showlegend=False,
                                 name=str(r["session"])), 1, 3)
        fig.add_trace(go.Scatter(x=xs, y=float(r["c_fit_deg"]) + np.degrees(float(r["b_fit_mm"]) * xs / 1000),  # type: ignore[arg-type]
                                 mode="lines", line=dict(color="#555", width=1), opacity=0.35, showlegend=False,
                                 name=f"fit {r['session']}"), 1, 3)
    b_measured = float(np.median([p["b_mm"] for p in pooled.values()]))
    fig.add_trace(go.Scatter(x=xs, y=fit.c_deg + np.degrees(fit.b_mm * xs / 1000), mode="lines",
                             line=dict(color="#d62728", width=3),
                             name=f"pooled fit: b = {fit.b_mm:.0f} mm (rig: {b_measured:.0f} mm), "
                                  f"c = {fit.c_deg:+.1f}°"), 1, 3)
    if fit_h is not None and "assume_1m_right_deg" in pooled[ds[0]]:
        xp = [1000 * (1 / D_CAL_MM - 1 / pooled[d]["depth_mm"]) for d in ds]
        fig.add_trace(go.Scatter(x=xp, y=[pooled[d]["assume_1m_right_deg"] for d in ds], mode="markers",
                                 marker=dict(color="#1f77b4", size=9), showlegend=False, name="horizontal (pooled)"), 1, 3)
        fig.add_trace(go.Scatter(x=xs, y=fit_h.c_deg + np.degrees(fit_h.b_mm * xs / 1000), mode="lines",
                                 line=dict(color="#1f77b4", width=3),
                                 name=f"horizontal fit: b = {fit_h.b_mm:.0f} mm (rig: ~0), c = {fit_h.c_deg:+.1f}°"),
                      1, 3)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=3)  # type: ignore[arg-type]

    fig.update_xaxes(title_text="predicted shift (°), from the rig's geometry", row=1, col=1)
    fig.update_yaxes(title_text="measured shift (°): assume-1 m point vs known-depth point", row=1, col=1)
    fig.update_xaxes(title_text="target distance (m)", tickvals=[1, 2, 3], row=1, col=2)
    fig.update_yaxes(title_text="signed error (°): vertical + = below, horizontal + = right",
                     range=[-Y_LIM_DEG, Y_LIM_DEG],
                     row=1, col=2)
    fig.update_xaxes(title_text="1/(1 m) − 1/d: 0, 0.5, 0.67 per metre  ·  slope = b", tickvals=[0, 0.5, 2 / 3],
                     ticktext=["1 m", "2 m", "3 m"], tickangle=0, row=1, col=3)
    fig.update_yaxes(title_text="signed error assuming 1 m (°)", range=[-Y_LIM_DEG, Y_LIM_DEG], row=1, col=3)
    fig.update_layout(title="E8 · Parallax: what assuming 1 m does, and what the numbers fit",
                      width=1700, height=1050, template="plotly_white", margin=dict(b=350, t=140),
                      legend=dict(orientation="h", y=-0.13))
    fig.add_annotation(text="<b>Why:</b> the scene camera sits b ≈ 16 cm above the eye. A gaze point placed at 1 m "
                            "instead of at its true distance d is seen by the camera<br>shifted by about "
                            "b × (1/(1 m) − 1/d) radians: 0 at 1 m, b/2 at 2 m, 2b/3 at 3 m.<br>"
                            "<b>1:</b> one dot per session and board; on the dotted line = parallax exactly as "
                            "predicted.<br>"
                            "<b>2:</b> black lines pooled over people (each once), grey dots sessions; known depth has "
                            "no parallax, so its offset is the pipeline's own.<br>"
                            "<b>3:</b> grey = each session's points and fitted line, red = the pooled vertical fit, blue = the "
                            "horizontal fit (the camera sits straight above the eye, so its b should be ≈ 0); c = error "
                            "left at every distance, b = the camera offset the errors behave as if it had.<br>"
                            f"▲ / ▼ = a session point beyond ±{Y_LIM_DEG:g}° (a failed session; values in results.csv).",
                       xref="paper", yref="paper", x=0, y=-0.42, showarrow=False, align="left",
                       font=dict(size=11, color="#555"), xanchor="left")
    return fig


EXPERIMENTS["E8"] = Experiment("E8", "Does assuming 1 m move the gaze as parallax predicts, and what do the errors "
                                     "fit?", run)
