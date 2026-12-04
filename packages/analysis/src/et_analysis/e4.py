"""E4: EllSeg next to non-ML pupil detectors (issue #35, PRD 07, DECISIONS 11, 165, 291-296).

    uv run process-all --also-detector-hough --also-detector-blob     (the image runs, once)
    uv run experiment E4 [sessions...]

Hough (circle → the pupil's ellipse from its dark pixels) and a dark-blob detector (one grey level, the largest round
blob off the image border), each on its own pupil-following crop, against EllSeg on today's crop. Same pupil checks
and pipeline after them. Per detector and board: combined, signed horizontal and signed vertical error, the share of
target frames dropped by the checks, and the failures (targets > 10°). Per person with the dark iris shown separately
once the five people are recorded (#43); today only S01.
"""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e3 import BOARDS, _failed_note, compare
from et_analysis.experiments import EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData

DETECTORS: dict[str, dict[str, object] | None] = {"EllSeg": None, "Hough": {"detector": "hough"},
                                                  "dark blob": {"detector": "blob"}}
COLOURS = {"EllSeg": "#1f77b4", "Hough": "#d62728", "dark blob": "#2ca02c"}
LABELLED = ("On the 10 good labelled frames (data/labelled/, S01, 20 Nov), with the fixed settings: Hough within "
            "0.6 px of the labelled centre on all 10 (median 0.31 px), the dark blob within 0.6 px (median 0.25 px); "
            "EllSeg is the label's source (0 px by construction). On the 3 eye-closed frames neither finds a pupil "
            "that passes the checks; on the 5 \"not the eye\" frames (EllSeg on a dark patch beside the eye) both find "
            "the real pupil or nothing.")


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows, missing = compare(sessions, DETECTORS, "detector")
    dark = sorted(participants.dark_iris & {s.subject for s in sessions})
    about = (ABOUT + f"\n\n**Labelled frames.** {LABELLED}" + ("\n\n**Dark iris:** " + ", ".join(dark) if dark else
             "\n\n**Dark iris:** nobody in these sessions; the per-person comparison waits for the five people (#43).")
             + ("" if not missing else "\n\n**Missing image runs** (left out): " +
                "; ".join(f"{d}: {', '.join(v)}" for d, v in missing.items()))
             + _failed_note(rows, "detector"))
    return ExperimentResult(rows, figure(rows), about)


def figure(rows: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=1, cols=4, horizontal_spacing=0.07, subplot_titles=(
        "1. Combined error per board", "2. Signed error<br>(solid horizontal + right, dashed vertical + below)",
        "3. Target frames dropped by the checks", "4. Failures (targets > 10°) per session"))
    sess = [r for r in rows if r["level"] == "session"]
    pool = [r for r in rows if r["level"] == "pooled"]
    for i, det in enumerate(DETECTORS):
        c = COLOURS[det]
        p = sorted((r for r in pool if r["detector"] == det), key=lambda r: float(r["distance_m"]))  # type: ignore[arg-type]
        if not p:
            continue
        x = [r["distance_m"] for r in p]
        ys = [float(r["combined_deg"]) for r in p]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=x, y=[min(y, 14.5) for y in ys], mode="lines+markers+text", line=dict(color=c, width=3),
                                 marker=dict(size=[12 if y > 15 else 6 for y in ys],
                                             symbol=["triangle-up" if y > 15 else "circle" for y in ys]),
                                 text=[f"{y:.1f}°" if y > 15 else "" for y in ys], textposition="bottom center",
                                 name=det, legendgroup=det), 1, 1)
        ss = [r for r in sess if r["detector"] == det]
        fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + 0.06 * (i - 1) for r in ss],  # type: ignore[arg-type]
                                 y=[min(float(r["combined_deg"]), 14.5) for r in ss], mode="markers",  # type: ignore[arg-type]
                                 marker=dict(color=c, size=6, opacity=0.5, symbol=["triangle-up" if float(r["combined_deg"])  # type: ignore[arg-type]
                                             > 15 else "circle" for r in ss]), showlegend=False, legendgroup=det), 1, 1)
        fig.add_trace(go.Scatter(x=x, y=[r["signed_h_deg"] for r in p], mode="lines+markers", line=dict(color=c),
                                 showlegend=False, legendgroup=det), 1, 2)
        fig.add_trace(go.Scatter(x=x, y=[r["signed_v_deg"] for r in p], mode="lines+markers", line=dict(color=c, dash="dash"),
                                 showlegend=False, legendgroup=det), 1, 2)
        fig.add_trace(go.Bar(x=[f"{float(r['distance_m']):g} m" for r in p], y=[100 * float(r["dropped_share"]) for r in p],  # type: ignore[arg-type]
                             marker_color=c, showlegend=False, legendgroup=det), 1, 3)
        fig.add_trace(go.Bar(x=[f"{float(r['distance_m']):g} m" for r in p], y=[r["failures"] for r in p],  # type: ignore[arg-type]
                             marker_color=c, showlegend=False, legendgroup=det), 1, 4)
    for col in (1, 2):
        fig.update_xaxes(title_text="board (m)", tickvals=list(BOARDS), row=1, col=col)
    fig.update_yaxes(title_text="median error (°)", range=[0, 15], row=1, col=1)
    fig.update_yaxes(title_text="signed error (°)", row=1, col=2)
    fig.update_yaxes(title_text="% of target frames", rangemode="tozero", row=1, col=3)
    fig.update_yaxes(title_text="targets > 10° (median per person)", rangemode="tozero", row=1, col=4)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=2)  # type: ignore[arg-type]
    fig.update_layout(title="E4 · EllSeg next to non-ML pupil detectors (Hough, dark blob)", width=1800, height=700,
                      template="plotly_white", barmode="group", margin=dict(t=170, b=140),
                      legend=dict(orientation="h", y=1.08, yanchor="bottom", font=dict(size=12)))
    fig.add_annotation(text="<b>How to read:</b> lines pooled (median per person, then over people), dots sessions "
                            "(▲ above 15°, drawn at the edge; the value written under a pooled ▲). Each detector runs on its own pupil-following crop, then the same pupil "
                            "checks and gaze pipeline.<br>Hough and the dark blob were tuned once on 10 labelled frames "
                            "and fixed for everyone (decision 292). The dark iris is shown separately once the five "
                            "people are recorded.",
                       xref="paper", yref="paper", x=0, y=-0.2, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** E4: whether a classic, non-ML pupil detector does as well as EllSeg on our eye images:
Hough (a circle transform finds the pupil, its dark pixels give the ellipse pye3d needs) and a dark-blob detector
(one grey level, the largest round dark blob off the image border).

**How it is computed.** Each detector is its own image run (`uv run process-all --also-detector-hough
--also-detector-blob`) on its own 320×240 crop around its previous good pupil (the whole image when there is none),
then the same pupil checks (darker than around it; no iris, so no size check) and gaze pipeline. Per session and
board: the median error of the grid targets (combined) and the median signed errors, the share of target frames the
checks drop, and the targets above 10°. Pooled: the median per person, then over people.

**results.csv.** `level` session / pooled, per detector and board."""


EXPERIMENTS["E4"] = Experiment("E4", "Does a simple non-ML pupil detector do as well as EllSeg?", run)
