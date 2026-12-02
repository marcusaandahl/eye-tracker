"""E5: fixed eyeball vs pye3d as is vs fresh per board (issue #23, PRD 06, DECISIONS 199-201).

    uv run experiment E5 [sessions...]

Does fixing the eyeball still matter, and is it re-seating between boards that hurts?
Four eye-model variants on the same sessions; per variant and board: the median error at
known depth, the failures (targets > 10°), and where pye3d put the eyeball (its distance
from the eye camera, the diagnostic for runs like 13:35).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e1 import FAILURE_DEG, failures
from et_analysis.experiments import (EXPERIMENTS, KNOWN, BoardMedian, Experiment, ExperimentResult, Participants,
                                     SessionData, board_signed, default_settings, per_person, pooled, target_faults,
                                     track)
from et_core.gaze import EyeTrack, evaluate

Y_MAX_DEG = 15.0
VARIANT_COLOURS = {"as is": "#d62728", "fixed (default)": "#1f77b4", "fresh per board": "#ff7f0e",
                   "fresh per board, fixed": "#2ca02c"}


@dataclass(frozen=True)
class Variant:
    name: str
    fixed: bool
    fresh: bool
    what: str


VARIANTS: tuple[Variant, ...] = (
    Variant("as is", False, False, "one pye3d for the whole session, its eyeball re-fitted all the time"),
    Variant("fixed (default)", True, False, "one pye3d, eyeball fixed after the first warm-up (DECISIONS 150)"),
    Variant("fresh per board", False, True, "a new pye3d at each board's warm-up, re-fitted all the time"),
    Variant("fresh per board, fixed", True, True, "a new pye3d at each board's warm-up, fixed after it"),
)

ABOUT = f"""**What it shows.** Four ways of running pye3d's eye model on the same sessions, to see whether
fixing the eyeball still matters and whether re-seating between boards is what hurts (the researcher
leaves the chin rest to change boards; other participants stay seated).

**How it is computed.** Per variant, as in E1: median per target → per board per session → per person →
pooled (each person once). Failures: targets over {FAILURE_DEG:g}°. Eyeball distance: the median distance from
the eye camera to pye3d's eyeball centre over the board's target frames (mm); a run whose eyeball sits
much closer or further than the others has a wrong eye model.

**results.csv.** One row per variant × board × level: median and worst error, failures, eyeball distance."""


def _eyeball_distance(tr: EyeTrack, d: float) -> float:
    """Median distance (mm) from the eye camera to pye3d's eyeball on the board's target frames."""
    segs = [g for g in tr.session.segments if g.distance_m == d and g.tag_id is not None]
    vals = [float(np.linalg.norm(f.eye.eye_cam)) for f in tr.frames
            if f.eye is not None and f.eye.warmed_up and any(g.start <= f.t < g.end for g in segs)]
    return float(np.median(vals)) if vals else float("nan")


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    for v in VARIANTS:
        boards: list[BoardMedian] = []
        values: dict[tuple[str, float], list[float]] = {}
        eyeball: dict[tuple[str, float], float] = {}
        signs: dict[tuple[str, float], tuple[float, float]] = {}  # signed horizontal, vertical (DECISION 222)
        for s in sessions:
            tr = track(s.folder, replace(default_settings(s.folder), fixed_eyeball=v.fixed, fresh_per_board=v.fresh))
            ev = evaluate(tr)
            faults = s.target_faults | target_faults(ev)
            sg = board_signed(replace(s, target_faults=faults), ev)
            per: dict[float, list[float]] = {}
            for r in ev.results:
                x, d = r[KNOWN], r["distance_m"]
                if (r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in faults or x is None or d is None
                        or not np.isfinite(x)):
                    continue
                per.setdefault(d, []).append(x)
            for d, xs in sorted(per.items()):
                m = BoardMedian(s.subject, s.folder.name, d, float(np.median(xs)))
                boards.append(m)
                values[(m.session, d)] = xs
                eyeball[(m.session, d)] = _eyeball_distance(tr, d)
                signs[(m.session, d)] = sg.get(d, (float("nan"), float("nan")))
                rows.append({"variant": v.name, "level": "session", "subject": s.subject, "session": m.session,
                             "distance_m": d, "median_deg": m.value, "worst_deg": max(xs), "failures": failures(xs),
                             "eyeball_distance_mm": eyeball[(m.session, d)], "signed_h_deg": signs[(m.session, d)][0],
                             "signed_v_deg": signs[(m.session, d)][1]})
        subject_of = {m.session: m.subject for m in boards}

        def signed_median(keys: list[tuple[str, float]], axis: int) -> float:
            per_subject: dict[str, list[float]] = {}
            for k in keys:
                per_subject.setdefault(subject_of[k[0]], []).append(signs[k][axis])
            return float(np.median([np.median(x) for x in per_subject.values()])) if per_subject else float("nan")
        for (subject, d), med in per_person(boards).items():
            keys = [k for k in values if k[1] == d and subject_of[k[0]] == subject]
            rows.append({"variant": v.name, "level": "person", "subject": subject, "session": "", "distance_m": d,
                         "median_deg": med, "worst_deg": max(x for k in keys for x in values[k]),
                         "failures": sum(failures(values[k]) for k in keys),
                         "eyeball_distance_mm": float(np.median([eyeball[k] for k in keys])),
                         "signed_h_deg": signed_median(keys, 0), "signed_v_deg": signed_median(keys, 1)})
        for d, med in pooled(boards).items():
            keys = [k for k in values if k[1] == d]
            rows.append({"variant": v.name, "level": "pooled", "subject": "", "session": "", "distance_m": d,
                         "median_deg": med, "worst_deg": max(x for k in keys for x in values[k]),
                         "failures": sum(failures(values[k]) for k in keys),
                         "eyeball_distance_mm": float(np.median([eyeball[k] for k in keys])),
                         "signed_h_deg": signed_median(keys, 0), "signed_v_deg": signed_median(keys, 1)})
    about = ABOUT + "\n\n**The variants.**\n" + "\n".join(f"- *{v.name}*: {v.what}." for v in VARIANTS)
    return ExperimentResult(rows, _figure(rows), about)


def _figure(rows: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=1, cols=4, horizontal_spacing=0.07, column_widths=[0.32, 0.22, 0.22, 0.24],
                        subplot_titles=(
        "Error vs distance (pooled line, sessions as dots)", f"Failures (targets > {FAILURE_DEG:g}°)",
        "pye3d's eyeball: distance from the eye camera", "Lean: where the gaze sits on average"))
    offsets = {v.name: (i - 1.5) * 0.06 for i, v in enumerate(VARIANTS)}  # spread the dots sideways a little
    for v in VARIANTS:
        c = VARIANT_COLOURS[v.name]
        sess = [r for r in rows if r["variant"] == v.name and r["level"] == "session"]
        low = [r for r in sess if float(r["median_deg"]) <= Y_MAX_DEG]  # type: ignore[arg-type]
        high = [r for r in sess if float(r["median_deg"]) > Y_MAX_DEG]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + offsets[v.name] for r in low],  # type: ignore[arg-type]
                                 y=[r["median_deg"] for r in low], mode="markers",
                                 marker=dict(color=c, size=6, opacity=0.35), legendgroup=v.name, showlegend=False,
                                 name=f"{v.name} sessions"), 1, 1)
        if high:
            fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + offsets[v.name] for r in high],  # type: ignore[arg-type]
                                     y=[Y_MAX_DEG * 0.97] * len(high), mode="markers",
                                     marker=dict(color=c, size=8, symbol="triangle-up"), legendgroup=v.name,
                                     showlegend=False, name=f"{v.name} off the scale",
                                     hovertext=[f"{float(r['median_deg']):.0f}°" for r in high]), 1, 1)  # type: ignore[arg-type]
        pooled_rows = [r for r in rows if r["variant"] == v.name and r["level"] == "pooled"]
        ys = [min(float(r["median_deg"]), Y_MAX_DEG * 0.97) for r in pooled_rows]  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[r["distance_m"] for r in pooled_rows], y=ys, mode="lines+markers",
                                 line=dict(color=c, width=3), name=v.name, legendgroup=v.name), 1, 1)
        fig.add_trace(go.Bar(x=[f"{float(r['distance_m']):g} m" for r in pooled_rows],  # type: ignore[arg-type]
                             y=[r["failures"] for r in pooled_rows], marker_color=c, name=v.name,
                             legendgroup=v.name, showlegend=False), 1, 2)
        fig.add_trace(go.Scatter(x=[float(r["distance_m"]) + offsets[v.name] for r in sess],  # type: ignore[arg-type]
                                 y=[r["eyeball_distance_mm"] for r in sess], mode="markers",
                                 marker=dict(color=c, size=8, opacity=0.6), name=v.name, legendgroup=v.name,
                                 showlegend=False, hovertext=[str(r["session"]) for r in sess]), 1, 3)
    symbols = {1.0: "circle", 2.0: "square", 3.0: "diamond"}
    for v in VARIANTS:
        pts = [r for r in rows if r["variant"] == v.name and r["level"] == "pooled"]
        fig.add_trace(go.Scatter(x=[r["signed_h_deg"] for r in pts], y=[-float(r["signed_v_deg"]) for r in pts],  # type: ignore[arg-type]
                                 mode="markers+lines", line=dict(color=VARIANT_COLOURS[v.name], width=1),
                                 marker=dict(color=VARIANT_COLOURS[v.name], size=11,
                                             symbol=[symbols.get(float(r["distance_m"]), "circle") for r in pts]),  # type: ignore[arg-type]
                                 text=[f"{float(r['distance_m']):g} m" for r in pts], legendgroup=v.name,  # type: ignore[arg-type]
                                 showlegend=False, name=f"{v.name} lean"), 1, 4)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=4)  # type: ignore[arg-type]
    fig.add_vline(x=0, line=dict(color="#999", width=1), row=1, col=4)  # type: ignore[arg-type]
    fig.update_xaxes(title_text="right of the target (°)", row=1, col=4)
    fig.update_yaxes(title_text="above the target (°)", row=1, col=4)
    fig.update_xaxes(title_text="target distance (m)", tickvals=[1, 2, 3], row=1, col=1)
    fig.update_xaxes(title_text="board", row=1, col=2)
    fig.update_xaxes(title_text="board (m)", tickvals=[1, 2, 3], row=1, col=3)
    fig.update_yaxes(title_text="median error at known depth (°)", range=[0, Y_MAX_DEG], row=1, col=1)
    fig.update_yaxes(title_text="targets over the line", row=1, col=2)
    fig.update_yaxes(title_text="eye camera → eyeball centre (mm), each session", row=1, col=3)
    fig.update_layout(title="E5 · The eye model: fixed eyeball vs pye3d as is vs a fresh model per board",
                      barmode="group", width=1900, height=820, template="plotly_white", margin=dict(b=260),
                      legend=dict(orientation="h", y=-0.13))
    fig.add_annotation(text="<b>How to read:</b> four ways of running pye3d's eye model on the same sessions. Left: "
                            "lower is better. Middle: fewer failures is better. Right: where pye3d put the eyeball; "
                            "the 1 m warm-up gives 22–52 mm,<br>a fresh model at 2–3 m puts it 80–106 mm away "
                            "(see findings F21). "
                            "Lean (right): pooled signed error per board (circle 1 m, square 2 m, diamond 3 m); the crossing "
                            "lines = on target. Lines: pooled over people (each once); faint dots: each session; "
                            "▲ = above "
                            f"{Y_MAX_DEG:g}° (pooled lines are clipped there too).<br>Fresh per board: a new pye3d at "
                            "each board's warm-up (the researcher leaves the chin rest to change boards).",
                       xref="paper", yref="paper", x=0, y=-0.36, showarrow=False, align="left",
                       font=dict(size=11, color="#555"), xanchor="left")
    return fig


EXPERIMENTS["E5"] = Experiment("E5", "Does fixing the eyeball still matter, and is re-seating between boards what "
                                     "hurts?", run)
