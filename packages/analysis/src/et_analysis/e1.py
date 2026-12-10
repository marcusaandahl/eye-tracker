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

from et_analysis import experiments
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, board_signed, per_person, pooled, target_signed)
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
    rows, targets = _rows(sessions, participants)
    return ExperimentResult(rows, _figure(rows, sessions, targets, participants, grid_bias(sessions)), ABOUT)


def _rows(sessions: list[SessionData], participants: Participants
          ) -> tuple[list[dict[str, object]], dict[str, list[tuple[float, int, float]]]]:
    """E1's results table (session, person and pooled rows) and every session's grid targets."""
    rows: list[dict[str, object]] = []
    targets = {s.folder.name: _grid_values(s) for s in sessions}
    boards = [m for s in sessions for m in board_medians(s)]
    subject_of = {s.folder.name: s.subject for s in sessions}

    signed = {s.folder.name: board_signed(s) for s in sessions}  # (horizontal, vertical) per board (DECISION 222)

    def signed_median(names: list[str], d: float, axis: int, by_person: bool) -> float:
        """Median signed error of these sessions' boards; by_person: median per person first."""
        vals: dict[str, list[float]] = {}
        for n in names:
            if d in signed[n]:
                vals.setdefault(subject_of[n] if by_person else n, []).append(signed[n][d][axis])
        return float(np.median([np.median(v) for v in vals.values()])) if vals else float("nan")

    # sessions
    for m in boards:
        vals = [v for d, _, v in targets[m.session] if d == m.distance_m]
        hv = signed[m.session].get(m.distance_m, (float("nan"), float("nan")))
        rows.append({"level": "session", "subject": m.subject, "session": m.session, "distance_m": m.distance_m,
                     "median_deg": m.value, "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals),
                     "sessions": 1, "signed_h_deg": hv[0], "signed_v_deg": hv[1]})
    # people
    for (subject, d), med in per_person(boards).items():
        vals = [v for name, ts in targets.items() if subject_of[name] == subject for dd, _, v in ts if dd == d]
        n = len({m.session for m in boards if m.subject == subject and m.distance_m == d})
        mine = [x for x in signed if subject_of[x] == subject]
        rows.append({"level": "person", "subject": subject, "session": "", "distance_m": d, "median_deg": med,
                     "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals), "sessions": n,
                     "signed_h_deg": signed_median(mine, d, 0, False), "signed_v_deg": signed_median(mine, d, 1, False)})
    # pooled, with and without the dark iris
    for level, leave_out in (("pooled", set()), ("pooled without dark iris", participants.dark_iris)):
        for d, med in pooled(boards, leave_out).items():
            vals = [v for name, ts in targets.items() if subject_of[name] not in leave_out for dd, _, v in ts if dd == d]
            rows.append({"level": level, "subject": "", "session": "", "distance_m": d, "median_deg": med,
                         "worst_deg": max(vals), "targets": len(vals), "failures": failures(vals),
                         "sessions": len({m.session for m in boards if m.subject not in leave_out}),
                         "signed_h_deg": signed_median([x for x in signed if subject_of[x] not in leave_out], d, 0, True),
                         "signed_v_deg": signed_median([x for x in signed if subject_of[x] not in leave_out], d, 1, True)})
    return rows, targets


def grid_bias(sessions: list[SessionData]) -> dict[tuple[float, int], tuple[float, float, float, float]]:
    """Per (board, grid position): where the target is and where the gaze lands on average, as angles seen
    from the scene camera: (target right, target up, gaze right, gaze up) in degrees; median per session,
    then per person, then over people (each person once)."""
    per: dict[tuple[float, int], dict[str, list[tuple[float, float, float, float]]]] = {}
    for s in sessions:
        signed = target_signed(s)
        for r in s.evaluation.results:
            d, g, step = r["distance_m"], r["grid_pos"], r["step"]
            if (r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in s.target_faults or d is None or g is None
                    or step not in signed or r["target_x"] is None or r["target_y"] is None or r["target_z"] is None):
                continue
            tx, ty, tz = float(r["target_x"]), float(r["target_y"]), float(r["target_z"])
            right, up = float(np.degrees(np.arctan2(tx, tz))), float(-np.degrees(np.arctan2(ty, tz)))
            h, v = signed[step]
            per.setdefault((d, g), {}).setdefault(s.subject, []).append((right, up, right + h, up - v))
    out: dict[tuple[float, int], tuple[float, float, float, float]] = {}
    for k, people in sorted(per.items()):
        med = [np.median(np.array(v), axis=0) for v in people.values()]  # per person
        a, b, c, d = (float(x) for x in np.median(np.array(med), axis=0))  # over people
        out[k] = (a, b, c, d)
    return out


def _figure(rows: list[dict[str, object]], sessions: list[SessionData], targets: dict[str, list],
            participants: Participants,
            bias: dict[tuple[float, int], tuple[float, float, float, float]] | None = None) -> go.Figure:
    pooled_rows = [r for r in rows if r["level"] == "pooled"]
    n_fail = sum(int(r["failures"]) for r in pooled_rows)  # type: ignore[arg-type]
    n_targets = sum(int(r["targets"]) for r in pooled_rows)  # type: ignore[arg-type]
    fig = make_subplots(rows=2, cols=6, horizontal_spacing=0.08, vertical_spacing=0.14,
                        specs=[[{"colspan": 3}, None, None, {"colspan": 3}, None, None],
                               [{"colspan": 2}, None, {"colspan": 2}, None, {"colspan": 2}, None]],
                        subplot_titles=(
                            "Error vs distance: each person (line), each session (dots), pooled (black)",
                            "Error by grid position (pooled over people)",
                            "Bias map, 1 m board", "Bias map, 2 m board", "Bias map, 3 m board"))
    subjects = sorted({s.subject for s in sessions})
    off: dict[float, list[str]] = {}
    for i, subject in enumerate(subjects):
        colour = PERSON_COLOURS[i % len(PERSON_COLOURS)]
        sess = [r for r in rows if r["level"] == "session" and r["subject"] == subject]
        low = [r for r in sess if float(r["median_deg"]) <= Y_MAX_DEG]  # type: ignore[arg-type]
        high = [r for r in sess if float(r["median_deg"]) > Y_MAX_DEG]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in low], y=[r["median_deg"] for r in low], mode="markers",
                                 marker=dict(color=colour, size=7, opacity=0.4), name=f"{subject} sessions",
                                 legendgroup=subject, showlegend=False), 1, 1)
        for r in high:  # off the scale: a failed session (flipped gaze), listed at the top with its value
            off.setdefault(float(r["distance_m"]), []).append(f"{subject} {float(r['median_deg']):.0f}°")  # type: ignore[arg-type]
        person = [r for r in rows if r["level"] == "person" and r["subject"] == subject]
        dark = " (dark iris)" if subject in participants.dark_iris else ""
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in person], y=[r["median_deg"] for r in person],
                                 mode="lines+markers", line=dict(color=colour, width=2), name=subject + dark,
                                 legendgroup=subject), 1, 1)
    if off:
        fig.add_trace(go.Scatter(x=list(off), y=[Y_MAX_DEG * 0.97] * len(off), mode="markers+text",
                                 marker=dict(color="black", size=9, symbol="triangle-up"),
                                 text=["<br>".join(v) for v in off.values()],
                                 textposition=["bottom left" if d >= 3 else "bottom right" for d in off],
                                 textfont=dict(size=10), showlegend=False, name="off the scale"), 1, 1)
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
        fig.add_trace(go.Bar(x=xs, y=ys, name=group, marker_color=GROUP_COLOURS[group]), 1, 4)

    fig.update_xaxes(title_text="target distance (m)", tickvals=[1, 2, 3], row=1, col=1)
    fig.update_xaxes(title_text="board", row=1, col=4)
    fig.update_yaxes(title_text="median error at known depth (°)", range=[0, Y_MAX_DEG], row=1, col=1)
    fig.update_yaxes(title_text="median error (°)", rangemode="tozero", row=1, col=4)
    for col, d in ((1, 1.0), (3, 2.0), (5, 3.0)):  # the bias maps: arrows from each target to the average gaze
        cells = {g: v for (dd, g), v in (bias or {}).items() if dd == d}
        sub = fig.get_subplot(2, col)
        xref = sub.xaxis.plotly_name.replace("axis", "")  # type: ignore[union-attr]
        yref = sub.yaxis.plotly_name.replace("axis", "")  # type: ignore[union-attr]
        fig.add_trace(go.Scatter(x=[v[0] for v in cells.values()], y=[v[1] for v in cells.values()], mode="markers",
                                 marker=dict(color="black", size=9, symbol="square-open"), name="target",
                                 legendgroup="target", showlegend=col == 1), 2, col)
        fig.add_trace(go.Scatter(x=[v[2] for v in cells.values()], y=[v[3] for v in cells.values()], mode="markers",
                                 marker=dict(color="#d62728", size=7), name="average gaze (pooled)",
                                 legendgroup="gaze", showlegend=col == 1), 2, col)
        for v in cells.values():
            fig.add_annotation(x=v[2], y=v[3], ax=v[0], ay=v[1], xref=xref, yref=yref, axref=xref, ayref=yref,
                               showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.5, arrowcolor="#d62728", text="")
        fig.update_xaxes(title_text="right of the camera's axis (°)", row=2, col=col)
        fig.update_yaxes(title_text="up (°)", scaleanchor=xref, scaleratio=1, row=2, col=col)
    fig.update_layout(
        title=dict(text=f"E1 · Total error — {len(subjects)} {'person' if len(subjects) == 1 else 'people'}, "
                        f"{len(sessions)} sessions · "
                        f"failures (target > {FAILURE_DEG:g}°): {n_fail} of {n_targets} targets",
                   y=0.99, yref="container", yanchor="top", x=0.02),
        barmode="group", width=1400, height=1250, template="plotly_white", margin=dict(t=170, b=170),
        legend=dict(orientation="h", y=1.03, yanchor="bottom", x=0))
    fig.add_annotation(text="Median per target after settling → per board → per person → pooled (each person once). "
                            "Centre = grid position 4, edges = 1, 3, 5, 7, corners = 0, 2, 6, 8. "
                            f"▲ = sessions above {Y_MAX_DEG:g}° (person and value listed).<br><b>Bias maps:</b> each board as the "
                            "scene camera sees it, at true angular scale; arrows go from each target (square) to where "
                            "the gaze lands on average (pooled). Arrows all pointing one way = a constant lean.",
                       xref="paper", yref="paper", x=0, y=-0.1, showarrow=False, font=dict(size=11, color="#555"),
                       xanchor="left")
    return fig


# E1 with both pipelines side by side (#43, decisions 247, 421, Q355) ---------------------------------

BOTH = ("original", "final")
BOTH_COLOURS = {"original": "#999999", "final": "#1f77b4"}

ABOUT_BOTH = f"""**What it shows.** E1 on the original pipeline (refraction on, pye3d's own gaze) and the final
pipeline (decision 399), on the same sessions: error vs distance for each (same scale), both pooled
in one panel, and failures (targets over {FAILURE_DEG:g}°) per person. Each pipeline's full E1 figure,
with the bias maps, is in `figures/experiments/E1/<date>_original` and `…_final`.

**How it is computed.** As E1, once per pipeline: every session is loaded again with that
pipeline's settings (simulated sessions keep their own on both). The runner's "Pipeline:" line
below does not apply: this experiment always runs both.

**results.csv.** E1's rows with a `pipeline` column (original, final)."""


def run_both(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    for p in BOTH:
        again = [SessionData.load(s.folder, participants, experiments.default_settings(s.folder, p)) for s in sessions]
        rows += [{"pipeline": p, **r} for r in _rows(again, participants)[0]]
    return ExperimentResult(rows, _figure_both(rows, participants), ABOUT_BOTH)


def _distance_panel(fig: go.Figure, rows: list[dict[str, object]], col: int, participants: Participants,
                    subjects: list[str], legend: bool) -> None:
    off: dict[float, list[str]] = {}  # sessions above the scale, per distance: one ▲ with all their values
    for i, subject in enumerate(subjects):
        colour = PERSON_COLOURS[i % len(PERSON_COLOURS)]
        sess = [r for r in rows if r["level"] == "session" and r["subject"] == subject]
        low = [r for r in sess if float(r["median_deg"]) <= Y_MAX_DEG]  # type: ignore[arg-type]
        high = [r for r in sess if float(r["median_deg"]) > Y_MAX_DEG]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in low], y=[r["median_deg"] for r in low], mode="markers",
                                 marker=dict(color=colour, size=6, opacity=0.35), legendgroup=subject,
                                 showlegend=False, name=f"{subject} sessions"), 1, col)
        for r in high:
            off.setdefault(float(r["distance_m"]), []).append(f"{subject} {float(r['median_deg']):.0f}°")  # type: ignore[arg-type]
        person = [r for r in rows if r["level"] == "person" and r["subject"] == subject]
        dark = " (dark iris)" if subject in participants.dark_iris else ""
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in person], y=[r["median_deg"] for r in person],
                                 mode="lines+markers", line=dict(color=colour, width=2), name=subject + dark,
                                 legendgroup=subject, showlegend=legend), 1, col)
    if off:
        fig.add_trace(go.Scatter(x=list(off), y=[Y_MAX_DEG * 0.97] * len(off), mode="markers+text",
                                 marker=dict(color="black", size=9, symbol="triangle-up"),
                                 text=["<br>".join(v) for v in off.values()],
                                 textposition=["bottom left" if d >= 3 else "bottom right" for d in off],
                                 textfont=dict(size=10), showlegend=False, name="off the scale"), 1, col)
    pooled_rows = [r for r in rows if r["level"] == "pooled"]
    fig.add_trace(go.Scatter(x=[r["distance_m"] for r in pooled_rows], y=[r["median_deg"] for r in pooled_rows],
                             mode="lines+markers", line=dict(color="black", width=4), name="pooled (everyone)",
                             legendgroup="pooled", showlegend=legend), 1, col)


def _figure_both(rows: list[dict[str, object]], participants: Participants) -> go.Figure:
    of = {p: [r for r in rows if r["pipeline"] == p] for p in BOTH}
    subjects = sorted({str(r["subject"]) for r in rows if r["level"] == "person"})
    fails = {p: sum(int(r["failures"]) for r in of[p] if r["level"] == "pooled") for p in BOTH}  # type: ignore[arg-type]
    n_targets = sum(int(r["targets"]) for r in of["final"] if r["level"] == "pooled")  # type: ignore[arg-type]
    fig = make_subplots(rows=2, cols=3, horizontal_spacing=0.07, vertical_spacing=0.16, row_heights=[0.58, 0.42],
                        specs=[[{}, {}, {}], [{"colspan": 3}, None, None]],
                        subplot_titles=(f"Original pipeline: {fails['original']} failures",
                                        f"Final pipeline: {fails['final']} failures",
                                        "Both pipelines, pooled over people",
                                        f"Failures per person (targets over {FAILURE_DEG:g}°)"))
    _distance_panel(fig, of["original"], 1, participants, subjects, legend=True)
    _distance_panel(fig, of["final"], 2, participants, subjects, legend=False)
    for p, dash in (("original", "dash"), ("final", "solid")):
        pr = [r for r in of[p] if r["level"] == "pooled"]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in pr], y=[r["median_deg"] for r in pr],
                                 mode="lines+markers+text", text=[f"{float(r['median_deg']):.2f}°" for r in pr],  # type: ignore[arg-type]
                                 textposition="top center" if p == "original" else "bottom center",
                                 line=dict(color=BOTH_COLOURS[p], width=4, dash=dash), name=f"{p}, pooled"), 1, 3)
    for p in BOTH:
        person = {str(r["subject"]): 0 for r in of[p] if r["level"] == "person"}
        for r in of[p]:
            if r["level"] == "person":
                person[str(r["subject"])] += int(r["failures"])  # type: ignore[arg-type]
        dark = {s: f"{s} (dark iris)" if s in participants.dark_iris else s for s in person}
        fig.add_trace(go.Bar(x=list(person), y=list(person.values()), name=p, marker_color=BOTH_COLOURS[p],
                             text=list(person.values()), textposition="outside", customdata=[dark[s] for s in person],
                             hovertemplate="%{customdata}: %{y}"), 2, 1)
    for col in (1, 2, 3):
        fig.update_xaxes(title_text="target distance (m)", tickvals=[1, 2, 3], range=[0.8, 3.2], row=1, col=col)
        fig.update_yaxes(title_text="median error at known depth (°)" if col == 1 else None,
                         range=[0, Y_MAX_DEG if col < 3 else 6], row=1, col=col)
    fig.update_xaxes(title_text="person", row=2, col=1)
    fig.update_yaxes(title_text=f"failures (of {n_targets} targets)", rangemode="tozero", row=2, col=1)
    fig.update_layout(
        title=dict(text=f"E1 · original vs final pipeline — {len(subjects)} people · "
                        f"failures {fails['original']} → {fails['final']} of {n_targets} targets",
                   y=0.99, yref="container", yanchor="top", x=0.02),
        barmode="group", width=1500, height=1150, template="plotly_white", margin=dict(t=170, b=120),
        legend=dict(orientation="h", y=1.04, yanchor="bottom", x=0))
    fig.add_annotation(text="Per target: median over its frames after settling → per board → per person (median of "
                            "sessions) → pooled (each person once). Dots = sessions; ▲ = a session above "
                            f"{Y_MAX_DEG:g}° (person and value shown).<br>Right panel: pooled only (dashed = original, solid "
                            "= final); note its shorter scale. Without the dark-iris participant: results.csv.",
                       xref="paper", yref="paper", x=0, y=-0.09, yanchor="top", showarrow=False,
                       font=dict(size=11, color="#555"), xanchor="left", align="left")
    return fig


EXPERIMENTS["E1-both"] = Experiment("E1-both", "E1 with the original and the final pipeline side by side", run_both)
EXPERIMENTS["E1"] = Experiment("E1", "How large is the error, per person, distance and grid position?", run)
