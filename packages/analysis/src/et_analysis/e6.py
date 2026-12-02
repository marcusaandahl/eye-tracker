"""E6: kappa from 1-27 targets (issue #29, PRD 08, DECISIONS 229-233).

    uv run experiment E6 [sessions...]

Today kappa is fitted on one target (the centre of the 1 m board). E6 fits it on N targets instead
(the median per target, then over targets) and measures the error on the targets left out. Two ways
of picking: any of the 27 grid targets (N = 1…26) and the 1 m board only (N = 1…9); random picks per
N. Reported per N: the held-out error (combined, signed horizontal and vertical), the fitted kappa,
and E8's constant vertical offset c, which a better kappa should remove if it is a kappa error.
"More targets help" (decision 232): the best N removes at least half of the offset (c above −1.2°)
or at least 1° of combined error.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e8 import fit_parallax
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     target_signed, track)
from et_core.gaze import evaluate
from et_core.session import load_session

PICKS = 50  # random picks per N (decision 229; 200 for an overnight run)
WORKERS = 4
SCHEMES = {"any targets": None, "1 m board only": 1.0}  # which board the picks come from (None = all)
BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
SCHEME_DASH = {"any targets": "solid", "1 m board only": "dash"}


def _job(args: tuple[Path, str, int, int]) -> list[dict[str, object]]:
    """All picks of one session and scheme: one row per (N, pick) with the held-out errors per board."""
    folder, scheme, picks, seed = args
    session = load_session(folder)
    tr = track(folder)
    grid = [g for g in session.segments if g.tag_id is not None and not g.is_calibration]
    board = SCHEMES[scheme]
    pool = [g.step for g in grid if board is None or g.distance_m == board]
    distance = {g.step: g.distance_m for g in grid}
    rng = np.random.default_rng(seed)
    data = SessionData(Path(folder), str(session.info.get("subject", "?")), False, evaluate(tr), {},
                       list(session.segments))
    rows: list[dict[str, object]] = []
    for n in range(1, len(pool) + (0 if board is None else 1)):  # any: leave at least one out
        for pick_i in range(picks):
            pick = [int(x) for x in rng.choice(pool, size=n, replace=False)]
            try:
                ev = evaluate(tr, kappa_steps=pick)
            except SystemExit:
                continue
            held = {r["step"]: r for r in ev.results if r["step"] in distance and r["step"] not in pick
                    and r[KNOWN] is not None and np.isfinite(float(r[KNOWN]))}  # type: ignore[arg-type]
            signed = target_signed(data, ev)
            signed_1m = target_signed(data, ev, which="assume1m")
            row: dict[str, object] = {"session": Path(folder).name, "subject": data.subject, "scheme": scheme, "n": n,
                                      "pick": pick_i, "kappa_h_deg": ev.kappa.horizontal_deg,
                                      "kappa_v_deg": ev.kappa.vertical_deg}
            depths, offsets = [], []
            for d in (1.0, 2.0, 3.0):
                steps = [st for st in held if distance[st] == d]
                if not steps:
                    continue
                row[f"combined_{d:g}m"] = float(np.median([float(held[st][KNOWN]) for st in steps]))  # type: ignore[arg-type]
                row[f"signed_h_{d:g}m"] = float(np.median([signed[st][0] for st in steps if st in signed]))
                row[f"signed_v_{d:g}m"] = float(np.median([signed[st][1] for st in steps if st in signed]))
                zs = [float(held[st]["target_z"]) for st in steps if held[st]["target_z"] is not None]  # type: ignore[arg-type]
                vs = [signed_1m[st][1] for st in steps if st in signed_1m]
                if zs and vs:
                    depths.append(float(np.median(zs)))
                    offsets.append(float(np.median(vs)))
            if len(depths) >= 2:  # E8's offset c needs at least two distances
                row["offset_c_deg"] = fit_parallax(depths, offsets).c_deg
            rows.append(row)
    return rows


def all_picks(folders: list[Path], picks: int = PICKS, workers: int = WORKERS) -> list[dict[str, object]]:
    jobs = [(Path(f), scheme, picks, 1000 * i + j) for i, f in enumerate(folders) for j, scheme in enumerate(SCHEMES)]
    if workers <= 1:
        return [r for j in jobs for r in _job(j)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return [r for rows in ex.map(_job, jobs) for r in rows]


KEYS = ([f"combined_{d}m" for d in (1, 2, 3)] + [f"signed_h_{d}m" for d in (1, 2, 3)]
        + [f"signed_v_{d}m" for d in (1, 2, 3)] + ["kappa_h_deg", "kappa_v_deg", "offset_c_deg"])


def summarise(picks: list[dict[str, object]]) -> list[dict[str, object]]:
    """Per scheme and N: the median over picks per session, then per person, then over people (each once);
    the 10th-90th percentile over all picks as the spread."""
    out: list[dict[str, object]] = []
    for scheme in SCHEMES:
        for n in sorted({int(r["n"]) for r in picks if r["scheme"] == scheme}):  # type: ignore[call-overload]
            rs = [r for r in picks if r["scheme"] == scheme and r["n"] == n]
            row: dict[str, object] = {"level": "pooled", "scheme": scheme, "n": n, "picks": len(rs)}
            for key in KEYS:
                per_person: dict[str, list[float]] = {}
                for sess in {str(r["session"]) for r in rs}:
                    vals = [float(r[key]) for r in rs if r["session"] == sess and key in r]  # type: ignore[arg-type]
                    if vals:
                        per_person.setdefault(str(next(r["subject"] for r in rs if r["session"] == sess)),
                                              []).append(float(np.median(vals)))
                sess_meds = [m for v in per_person.values() for m in v]
                row[key] = float(np.median([np.median(v) for v in per_person.values()])) if per_person else float("nan")
                row[f"{key}_p25"] = float(np.percentile(sess_meds, 25)) if sess_meds else float("nan")
                row[f"{key}_p75"] = float(np.percentile(sess_meds, 75)) if sess_meds else float("nan")
            out.append(row)
    return out


def baseline(sessions: list[SessionData]) -> dict[str, float]:
    """Today's default: kappa from the dedicated calibration target; combined error per board (pooled) and
    E8's offset c, for comparison."""
    from et_analysis.experiments import board_medians, board_signed, pooled
    out = {f"combined_{d:g}m": v for d, v in pooled([m for s in sessions for m in board_medians(s)]).items()}
    offs = {}
    for d in (1.0, 2.0, 3.0):
        vals = [board_signed(s, which="assume1m")[d][1] for s in sessions if d in board_signed(s, which="assume1m")]
        if vals:
            offs[d] = float(np.median(vals))
    depths = {d: 1000.0 * d for d in offs}
    out["offset_c_deg"] = fit_parallax(list(depths.values()), list(offs.values())).c_deg if len(offs) >= 2 else float("nan")
    return out


def verdict(summary: list[dict[str, object]], base: dict[str, float] | None = None) -> dict[str, object]:
    """Decision 232: does the best N (any targets) remove half the offset or 1° of combined error vs N = 1?
    Also against today's default (the dedicated calibration target), when given."""
    rows = [r for r in summary if r["scheme"] == "any targets"]
    one = next(r for r in rows if r["n"] == 1)
    combined = {int(r["n"]): float(np.nanmedian([float(r[f"combined_{d}m"]) for d in (1, 2, 3)])) for r in rows}  # type: ignore[arg-type,call-overload]
    best_n = min(combined, key=combined.__getitem__)
    best = next(r for r in rows if r["n"] == best_n)
    c1, cb = float(one["offset_c_deg"]), float(best["offset_c_deg"])  # type: ignore[arg-type]
    gain = combined[1] - combined[best_n]
    return {"best_n": best_n, "combined_n1_deg": combined[1], "combined_best_deg": combined[best_n],
            "combined_gain_deg": gain, "offset_c_n1_deg": c1, "offset_c_best_deg": cb,
            "half_offset_removed": bool(cb > c1 / 2), "one_degree_gained": bool(gain >= 1.0),
            "helps": bool(cb > c1 / 2 or gain >= 1.0),
            **({} if base is None else {
                "default_combined_deg": float(np.nanmedian([base.get(f"combined_{d}m", np.nan) for d in (1, 2, 3)])),
                "default_offset_c_deg": base["offset_c_deg"],
                "vs_default_combined_gain_deg": float(np.nanmedian([base.get(f"combined_{d}m", np.nan)
                                                                    for d in (1, 2, 3)])) - combined[best_n],
                "vs_default_half_offset_removed": bool(cb > base["offset_c_deg"] / 2)})}


ABOUT = """**What it shows.** Whether fitting kappa on more targets (instead of the one centre target) lowers the
error on the targets it was not fitted on, and whether it removes the constant upward offset (E8's c).

**How it is computed.** For each session, N targets are picked at random (any of the 27 grid targets, N = 1…26,
or the 1 m board only, N = 1…9), kappa is fitted on them (the median per target, then the median over targets;
to be revisited if this does badly, decision 230), and the error is measured on the targets left out, per board.
Per N: the median over picks per session, then per person, then over people; the spread is the 10th–90th
percentile over all picks. The offset c is E8's least-squares fit on the held-out targets.

**The verdict** (decision 232): more targets help if the best N removes at least half of the offset or at least
1° of combined error, compared with N = 1. If not, the question is asked again with these results before
issue #41 starts.

**results.csv.** `level` pick (every pick), `pooled` (per scheme and N), `verdict`."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    picks = all_picks([s.folder for s in sessions])
    summary = summarise(picks)
    base = baseline(sessions)
    v = verdict(summary, base)
    rows = [{"level": "pick", **r} for r in picks] + summary + [{"level": "verdict", **v}]
    return ExperimentResult(rows, figure(summary, v, base), ABOUT + f"\n\n**Verdict on these sessions.** {v}")


def _band(ns: list[int], lo: list[object], hi: list[object]) -> tuple[list[float], list[float]]:
    """A closed outline for a spread band, leaving out the N's where it is missing (NaN)."""
    keep = [(n, float(a), float(b)) for n, a, b in zip(ns, lo, hi)  # type: ignore[arg-type]
            if np.isfinite(float(a)) and np.isfinite(float(b))]  # type: ignore[arg-type]
    xs = [float(k[0]) for k in keep]
    return xs + xs[::-1], [k[2] for k in keep] + [k[1] for k in keep][::-1]


def figure(summary: list[dict[str, object]], v: dict[str, object], base: dict[str, float] | None = None) -> go.Figure:
    fig = make_subplots(rows=2, cols=2, horizontal_spacing=0.1, vertical_spacing=0.2, subplot_titles=(
        "1. Error on the targets left out (combined)", "2. Signed error left out, mean of boards",
        "3. The fitted kappa", "4. The constant vertical offset c (E8's fit)"))
    for scheme, dash in SCHEME_DASH.items():
        rs = sorted((r for r in summary if r["scheme"] == scheme), key=lambda r: int(r["n"]))  # type: ignore[call-overload]
        ns = [int(r["n"]) for r in rs]  # type: ignore[call-overload]
        for d, colour in BOARD_COLOURS.items():
            key = f"combined_{d:g}m"
            fig.add_trace(go.Scatter(x=ns, y=[r[key] for r in rs], mode="lines+markers", line=dict(color=colour,
                                     dash=dash, width=2), marker=dict(size=4), name=f"{d:g} m board, {scheme}",
                                     legendgroup=f"{scheme}{d}"), 1, 1)
        for axis, colour, label in (("h", "#1f77b4", "horizontal (+ = right)"), ("v", "#d62728", "vertical (+ = below)")):
            ys = [float(np.nanmean([float(r[f"signed_{axis}_{d}m"]) for d in (1, 2, 3)])) for r in rs]  # type: ignore[arg-type]
            fig.add_trace(go.Scatter(x=ns, y=ys, mode="lines", line=dict(color=colour, dash=dash, width=2),
                                     name=f"signed {label}, {scheme}", legendgroup=f"s{axis}{scheme}"), 1, 2)
            key = f"kappa_{axis}_deg"
            bx, by = _band(ns, [r[f"{key}_p25"] for r in rs], [r[f"{key}_p75"] for r in rs])
            fig.add_trace(go.Scatter(x=bx, y=by,
                                     fill="toself", fillcolor=colour, opacity=0.12, line=dict(width=0),
                                     hoverinfo="skip", showlegend=False), 2, 1)
            fig.add_trace(go.Scatter(x=ns, y=[r[key] for r in rs], mode="lines", line=dict(color=colour, dash=dash),
                                     name=f"kappa {'horizontal' if axis == 'h' else 'vertical'}, {scheme}",
                                     legendgroup=f"k{axis}{scheme}"), 2, 1)
        bx, by = _band(ns, [r["offset_c_deg_p25"] for r in rs], [r["offset_c_deg_p75"] for r in rs])
        fig.add_trace(go.Scatter(x=bx, y=by, fill="toself", fillcolor="#555",
                                 opacity=0.1, line=dict(width=0), hoverinfo="skip", showlegend=False), 2, 2)
        fig.add_trace(go.Scatter(x=ns, y=[r["offset_c_deg"] for r in rs], mode="lines+markers",
                                 line=dict(color="black", dash=dash), marker=dict(size=4),
                                 name=f"offset c, {scheme}", legendgroup=f"c{scheme}"), 2, 2)
    c1 = float(v["offset_c_n1_deg"])  # type: ignore[arg-type]
    if base is not None:  # today's default: the dedicated calibration target
        for d, colour in BOARD_COLOURS.items():
            if f"combined_{d:g}m" in base:
                fig.add_hline(y=base[f"combined_{d:g}m"], line=dict(color=colour, dash="dot", width=1.5),
                              row=1, col=1)  # type: ignore[arg-type]
        fig.add_hline(y=base["offset_c_deg"], line=dict(color="#d62728", dash="dot", width=2), row=2, col=2,  # type: ignore[arg-type]
                      annotation_text=f"today: the calibration target, c = {base['offset_c_deg']:+.1f}°",
                      annotation_position="top right")
        fig.add_hline(y=base["offset_c_deg"] / 2, line=dict(color="#2ca02c", dash="dot"), row=2, col=2,  # type: ignore[arg-type]
                      annotation_text="half of today's offset removed (decision 232)", annotation_position="top right")
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=2)  # type: ignore[arg-type]
    for r_, c_ in ((1, 1), (1, 2), (2, 1), (2, 2)):
        fig.update_xaxes(title_text="N: targets kappa is fitted on", row=r_, col=c_)
    fig.update_yaxes(title_text="median error (°)", rangemode="tozero", row=1, col=1)
    fig.update_yaxes(title_text="signed error (°)", row=1, col=2)
    fig.update_yaxes(title_text="kappa (°)", range=[-8, 4], row=2, col=1)
    fig.update_yaxes(title_text="offset c (°), − = above", range=[-4, 2], row=2, col=2)
    fig.update_yaxes(range=[-2, 1], row=1, col=2)
    fig.update_layout(title=f"E6 · Kappa from 1–27 targets · best N = {v['best_n']}: combined "
                            f"{float(v['combined_best_deg']):.2f}° (one random target "  # type: ignore[arg-type]
                            f"{float(v['combined_n1_deg']):.2f}°), offset c {float(v['offset_c_best_deg']):+.2f}° "  # type: ignore[arg-type]
                            f"(one random target {c1:+.2f}°)",
                      width=1700, height=1250, template="plotly_white", margin=dict(t=280, b=170),
                      legend=dict(orientation="h", y=1.04, yanchor="bottom", font=dict(size=11)))
    fig.add_annotation(text="<b>How to read:</b> kappa is fitted on N targets picked at random; every error is measured "
                            "on the targets left out. Solid: picks from any board; dashed: the 1 m board only.<br>"
                            "Bands: the middle half of the sessions. Dotted lines: today's default, kappa from the dedicated "
                            "calibration target (panel 1 per board, panel 4 in red); green: half of today's offset.",
                       xref="paper", yref="paper", x=0, y=-0.08, yanchor="top", showarrow=False, align="left",
                       font=dict(size=12, color="#444"), xanchor="left")
    return fig


EXPERIMENTS["E6"] = Experiment("E6", "Does fitting kappa on more targets lower the error, and remove the offset?", run)
