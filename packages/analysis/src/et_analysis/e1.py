"""E1: total error per person, distance and grid position (issue #21, PRD 06, DECISIONS 190-193).

    uv run experiment E1 [sessions...]

The baseline every other experiment is compared to. Known depth only, measured at the
scene camera (ADR 0003); "assume 1 m" is E8's. Statistics as in the runner: median per
target -> per board per session -> per person -> pooled over people (each person once).
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, per_person, pooled)
from et_analysis.report_figures import GROUPS

# A target "fails" when its error is over this line (DECISIONS 192). Not a literature value:
# it is the #18 criterion for "no flipped gaze" (DECISIONS 150), and the pilot runs have a gap
# there: no target between 9.2° and 13.5°, so any line from 9.5° to 13° gives the same count.
FAILURE_DEG = 10.0
Y_MAX_DEG = 15.0  # the left panel's height; sessions above it are drawn at the top as ▲ with their value
PERSON_COLOURS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b"]
GROUP_COLOURS = {"centre": "#4c72b0", "edges": "#dd8452", "corners": "#55a868"}

ABOUT = f"""**What it shows.** The error of the default pipeline at known depth (the angle at the scene
camera between the gaze point and the target, ADR 0003), per person and distance, and by grid
position.

**How it is computed.** Per target: the median over its frames after settling. Per board in a
session: the median of its grid targets (the calibration target is not counted). Per person: the
median of their sessions. Pooled: the median over people, each person once, so someone with more
sessions does not count more. "Pooled without dark iris" leaves that participant out.

**Failures.** A target with an error over {FAILURE_DEG:g}° counts as a failure (flipped or lost gaze).
Failures stay in the medians (DECISIONS 156) and are counted per board. The {FAILURE_DEG:g}° line is the
#18 criterion; on the pilot runs no target lies between 9.2° and 13.5°, so any line from 9.5° to
13° gives the same count.

**results.csv.** One row per session × board, per person × board and pooled × board (`level`):
median and worst target error, targets used, failures."""


def failures(values: Iterable[float]) -> int:
    return int(sum(v > FAILURE_DEG for v in values if np.isfinite(v)))


def _grid_values(s: SessionData) -> list[tuple[float, int, float]]:
    """(distance, grid position, error) of every usable grid target."""
    out = []
    for r in s.evaluation.results:
        v, d, g = r[KNOWN], r["distance_m"], r["grid_pos"]
        if (r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in s.target_faults or v is None
                or d is None or g is None or not np.isfinite(v)):
            continue
        out.append((d, g, v))
    return out


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    targets = {s.folder.name: _grid_values(s) for s in sessions}
    boards = [m for s in sessions for m in board_medians(s)]
    subject_of = {s.folder.name: s.subject for s in sessions}

    # sessions
    for m in boards:
        vals = [v for d, _, v in targets[m.session] if d == m.distance_m]
        rows.append({"level": "session", "subject": m.subject, "session": m.session, "distance_m": m.distance_m,
                     "median_deg": m.value, "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals),
                     "sessions": 1})
    # people
    for (subject, d), med in per_person(boards).items():
        vals = [v for name, ts in targets.items() if subject_of[name] == subject for dd, _, v in ts if dd == d]
        n = len({m.session for m in boards if m.subject == subject and m.distance_m == d})
        rows.append({"level": "person", "subject": subject, "session": "", "distance_m": d, "median_deg": med,
                     "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals), "sessions": n})
    # pooled, with and without the dark iris
    for level, leave_out in (("pooled", set()), ("pooled without dark iris", participants.dark_iris)):
        for d, med in pooled(boards, leave_out).items():
            vals = [v for name, ts in targets.items() if subject_of[name] not in leave_out for dd, _, v in ts if dd == d]
            rows.append({"level": level, "subject": "", "session": "", "distance_m": d, "median_deg": med,
                         "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals),
                         "sessions": len({m.session for m in boards if m.subject not in leave_out})})
    return ExperimentResult(rows, _figure(rows, sessions, targets, participants), ABOUT)


def _figure(rows: list[dict[str, object]], sessions: list[SessionData], targets: dict[str, list],
            participants: Participants) -> go.Figure:
    pooled_rows = [r for r in rows if r["level"] == "pooled"]
    n_fail = sum(int(r["failures"]) for r in pooled_rows)  # type: ignore[arg-type]
    n_targets = sum(int(r["targets"]) for r in pooled_rows)  # type: ignore[arg-type]
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.1, subplot_titles=(
        "Error vs distance: each person (line), each session (dots), pooled (black)",
        "Error by grid position (pooled over people)"))

    subjects = sorted({s.subject for s in sessions})
    for i, subject in enumerate(subjects):
        colour = PERSON_COLOURS[i % len(PERSON_COLOURS)]
        sess = [r for r in rows if r["level"] == "session" and r["subject"] == subject]
        low = [r for r in sess if float(r["median_deg"]) <= Y_MAX_DEG]  # type: ignore[arg-type]
        high = [r for r in sess if float(r["median_deg"]) > Y_MAX_DEG]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in low], y=[r["median_deg"] for r in low], mode="markers",
                                 marker=dict(color=colour, size=7, opacity=0.4), name=f"{subject} sessions",
                                 legendgroup=subject, showlegend=False), 1, 1)
        if high:  # off the scale: a failed session (flipped gaze), shown at the top with its value
            fig.add_trace(go.Scatter(x=[r["distance_m"] for r in high], y=[Y_MAX_DEG * 0.97] * len(high),
                                     mode="markers+text", marker=dict(color=colour, size=9, symbol="triangle-up"),
                                     text=[f"{float(r['median_deg']):.0f}°" for r in high],  # type: ignore[arg-type]
                                     textposition="middle right", name=f"{subject} off the scale",
                                     legendgroup=subject, showlegend=False), 1, 1)
        person = [r for r in rows if r["level"] == "person" and r["subject"] == subject]
        dark = " (dark iris)" if subject in participants.dark_iris else ""
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in person], y=[r["median_deg"] for r in person],
                                 mode="lines+markers", line=dict(color=colour, width=2), name=subject + dark,
                                 legendgroup=subject), 1, 1)
    fig.add_trace(go.Scatter(x=[r["distance_m"] for r in pooled_rows], y=[r["median_deg"] for r in pooled_rows],
                             mode="lines+markers", line=dict(color="black", width=4), name="pooled (everyone)"), 1, 1)
    if participants.dark_iris & set(subjects):
        without = [r for r in rows if r["level"] == "pooled without dark iris"]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in without], y=[r["median_deg"] for r in without],
                                 mode="lines+markers", line=dict(color="black", width=3, dash="dash"),
                                 name="pooled without dark iris"), 1, 1)
    else:  # nobody marked: the line is the same as everyone's, listed so the legend is always the same
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color="black", width=3, dash="dash"),
                                 name="pooled without dark iris"), 1, 1)

    # grid position: per session, board and group -> per person -> pooled
    for group, positions in GROUPS.items():
        xs, ys = [], []
        for d in sorted({r["distance_m"] for r in pooled_rows}):  # type: ignore[type-var]
            per_subject: dict[str, list[float]] = {}
            for s in sessions:
                vals = [v for dd, g, v in targets[s.folder.name] if dd == d and g in positions]
                if vals:
                    per_subject.setdefault(s.subject, []).append(float(np.median(vals)))
            if per_subject:
                xs.append(f"{d:g} m")
                ys.append(float(np.median([np.median(v) for v in per_subject.values()])))
        fig.add_trace(go.Bar(x=xs, y=ys, name=group, marker_color=GROUP_COLOURS[group]), 1, 2)

    fig.update_xaxes(title_text="target distance (m)", tickvals=[1, 2, 3], row=1, col=1)
    fig.update_xaxes(title_text="board", row=1, col=2)
    fig.update_yaxes(title_text="median error at known depth (°)", range=[0, Y_MAX_DEG], row=1, col=1)
    fig.update_yaxes(title_text="median error (°)", rangemode="tozero", row=1, col=2)
    fig.update_layout(
        title=f"E1 · Total error — {len(subjects)} {'person' if len(subjects) == 1 else 'people'}, "
              f"{len(sessions)} sessions · "
              f"failures (target > {FAILURE_DEG:g}°): {n_fail} of {n_targets} targets",
        barmode="group", width=1300, height=600, template="plotly_white", margin=dict(b=150),
        legend=dict(orientation="h", y=-0.16))
    fig.add_annotation(text="Median per target after settling → per board → per person → pooled (each person once). "
                            "Centre = grid position 4, edges = 1, 3, 5, 7, corners = 0, 2, 6, 8. "
                            f"▲ = a session above {Y_MAX_DEG:g}° (value shown).",
                       xref="paper", yref="paper", x=0, y=-0.26, showarrow=False, font=dict(size=11, color="#555"),
                       xanchor="left")
    return fig


EXPERIMENTS["E1"] = Experiment("E1", "How large is the error, per person, distance and grid position?", run)
