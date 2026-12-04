"""E7 (b): a polynomial with distance as an input (issue #31, PRD 08, DECISIONS 177, 261-266).

    uv run experiment E7b [sessions...]

Every polynomial from E7 (et_core.mapping.BASE) gets (1/d)·[1, x, y] added, d = the target's measured depth
(Narcizo & Hansen 2015's 1/depth correction written as one regression). The distance terms cannot be fitted
on one board, so the fit always spans several boards. E7(c), a polynomial fitted on one board, is the baseline:
with distance, the error on other boards should be smaller in combined, signed horizontal AND signed vertical
error (decision 262). Two tests (decision 177):

1. Leave one board out: fit on the other two boards' 18 targets, score on the left-out board. Next to it:
   the same polynomial on both boards without distance, E7(c)'s polynomial fitted on each training board
   alone, and geometry with kappa from the 18 targets.
2. n targets per board: fit on n random targets of every board, score on the other 9 − n of every board
   (n = 9: scored on its own targets). Each polynomial with distance, without distance (pooled), and with one
   constant per board instead of distance: a diagnostic for how far the eye moved in the image after
   re-seating between boards (decision 263, F31). Geometry: kappa from the picked targets.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e7 import (BOARDS, GEOMETRY, KEYS, TargetFrames, _board_row, _pool, inputs_for, score)
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     target_signed)
from et_core.gaze import EyeTrack, evaluate
from et_core.mapping import BASE, MAIN, POLYNOMIALS, Polynomial, fit, with_board_offsets, with_depth
from et_core.session import load_session

PICKS = 50  # random picks per n (decision 266)
WORKERS = 4
DEPTH, POOLED, OFFSETS = " + depth", "", " + board offsets"


def _fit_score(p: Polynomial, train: list[TargetFrames], test: list[TargetFrames]) -> dict[str, float] | None:
    if len(train) < p.n_terms or not test:
        return None
    m = fit(p, [t.point for t in train], np.array([t.truth for t in train]))
    return _board_row([score(m, t) for t in test])


def _geometry(tr: EyeTrack, data: SessionData, kappa_steps: list[int], test_steps: list[int]) -> dict[str, float] | None:
    try:
        ev = evaluate(tr, kappa_steps=kappa_steps)
    except SystemExit:
        return None
    res = {r["step"]: r for r in ev.results}
    signed = target_signed(data, ev)
    sc = [(float(res[s][KNOWN]), *signed[s]) for s in test_steps  # type: ignore[arg-type]
          if s in signed and res[s][KNOWN] is not None and np.isfinite(float(res[s][KNOWN]))]  # type: ignore[arg-type]
    return _board_row(sc) if sc else None  # type: ignore[arg-type]


def _load(folder: Path, inputs: str = "pupil") -> tuple[EyeTrack, SessionData, dict[float, list[TargetFrames]]]:
    tr, targets = inputs_for(folder, inputs)
    session = load_session(folder)
    data = SessionData(Path(folder), str(session.info.get("subject", "?")), False, evaluate(tr), {},
                       list(session.segments))
    grid = [t for t in targets if not t.is_calibration]
    return tr, data, {b: [t for t in grid if t.distance_m == b] for b in BOARDS}


# ---- 1: leave one board out ----

def leave_one_board_out(folders: list[Path], inputs: str = "pupil") -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for folder in folders:
        tr, data, boards = _load(folder, inputs)
        base = {"session": Path(folder).name, "subject": data.subject}
        for left in BOARDS:
            test = boards[left]
            others = [b for b in BOARDS if b != left and boards[b]]
            train = [t for b in others for t in boards[b]]
            both = " + ".join(f"{b:g}" for b in others) + " m"

            def add(method: str, fit_on: str, r: dict[str, float] | None) -> None:
                if r is not None:
                    rows.append({**base, "left_out_m": left, "method": method, "fit_on": fit_on, **r})
            for name, p in BASE.items():
                add(name + DEPTH, both, _fit_score(with_depth(p), train, test))
                add(name, both, _fit_score(p, train, test))
                if name in POLYNOMIALS:  # E7(c)'s baseline: fitted on one training board alone
                    for b in others:
                        add(name, f"{b:g} m", _fit_score(p, boards[b], test))
            add(GEOMETRY, both, _geometry(tr, data, [t.step for t in train], [t.step for t in test]))
    return rows


# ---- 2: n targets per board ----

def _job(args: tuple[Path, int, int, str]) -> list[dict[str, object]]:
    folder, picks, seed, inputs = args
    tr, data, boards = _load(folder, inputs)
    rng = np.random.default_rng(seed)
    present = [b for b in BOARDS if boards[b]]
    rows: list[dict[str, object]] = []
    for n in range(1, 10):
        for i in range(1 if n == 9 else picks):
            if any(n > len(boards[b]) and n < 9 for b in present):
                continue  # a board that lost targets (PCCR) cannot give n of them
            chosen = {b: [boards[b][j] for j in sorted(rng.choice(len(boards[b]), size=min(n, len(boards[b])),
                                                                  replace=False))] for b in present}
            train = [t for b in present for t in chosen[b]]
            tests = {b: [t for t in boards[b] if t not in chosen[b]] or boards[b] for b in present}  # n = 9: own
            base = {"session": Path(folder).name, "subject": data.subject, "n": n, "pick": i}

            def add(method: str, per_board: dict[float, dict[str, float] | None]) -> None:
                for b, r in per_board.items():
                    if r is not None:
                        rows.append({**base, "board_m": b, "method": method, **r})
            for name, p in BASE.items():
                for suffix, q in ((DEPTH, with_depth(p)), (POOLED, p), (OFFSETS, with_board_offsets(p, present))):
                    if len(train) < q.n_terms:
                        continue
                    m = fit(q, [t.point for t in train], np.array([t.truth for t in train]))
                    add(name + suffix, {b: _board_row([score(m, t) for t in tests[b]]) for b in present})
            steps = [t.step for t in train]
            add(GEOMETRY, {b: _geometry(tr, data, steps, [t.step for t in tests[b]]) for b in present})
    return rows


def per_board_n(folders: list[Path], picks: int = PICKS, workers: int = WORKERS,
                inputs: str = "pupil") -> list[dict[str, object]]:
    jobs = [(Path(f), picks, 1000 * i + 7, inputs) for i, f in enumerate(folders)]
    if workers <= 1:
        return [r for j in jobs for r in _job(j)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return [r for rows in ex.map(_job, jobs) for r in rows]


METHODS = [GEOMETRY] + [n + s for n in BASE for s in (DEPTH, POOLED, OFFSETS)]


def summarise(picks: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for method in METHODS:
        for board in BOARDS:
            rs_m = [r for r in picks if r["method"] == method and r["board_m"] == board]
            for n in sorted({int(r["n"]) for r in rs_m}):  # type: ignore[call-overload]
                rs = [r for r in rs_m if r["n"] == n]
                out.append({"level": "pooled n", "method": method, "board_m": board, "n": n, "picks": len(rs),
                            **_pool(rs, KEYS)})
    return out


def summarise_lobo(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for key in sorted({(str(r["method"]), str(r["fit_on"]), float(r["left_out_m"])) for r in rows},  # type: ignore[arg-type]
                      key=lambda k: (k[2], k[0], k[1])):
        rs = [r for r in rows if (r["method"], r["fit_on"], r["left_out_m"]) == key]
        out.append({"level": "pooled lobo", "method": key[0], "fit_on": key[1], "left_out_m": key[2],
                    **_pool(rs, KEYS)})
    return out


# ---- figures ----

PALETTE = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
           "#aec7e8", "#393b79", "#ad494a"]
COLOUR = {name: PALETTE[i % len(PALETTE)] for i, name in enumerate(BASE)}
COLOUR[MAIN] = "#d62728"
LIMITS = {"lobo": {"combined": (0.0, 40.0), "signed_h": (-30.0, 30.0), "signed_v": (-30.0, 30.0)},
          "n": {"combined": (0.0, 10.0), "signed_h": (-6.0, 6.0), "signed_v": (-6.0, 6.0)}}


def _clip(ys: list[object], lim: tuple[float, float]) -> tuple[list[float], list[str]]:
    """Values beyond the axis drawn at its edge as ▲ / ▼ (the figure convention)."""
    lo, hi = lim
    pad = 0.03 * (hi - lo)
    v = [float(y) for y in ys]  # type: ignore[arg-type]
    return ([float(np.clip(y, lo + pad, hi - pad)) for y in v],
            ["triangle-up" if y > hi else "triangle-down" if y < lo else "circle" for y in v])


LABELS = {"combined": "Combined error (°)", "signed_h": "Signed horizontal (°, + right)",
          "signed_v": "Signed vertical (°, + below)"}


def figure_lobo(summary: list[dict[str, object]]) -> go.Figure:
    """One column per left-out board, rows combined / signed horizontal / signed vertical: every polynomial with
    distance (filled), the same on both boards without distance (open), E7(c)'s one-board fits (×), geometry."""
    fig = make_subplots(rows=3, cols=3, horizontal_spacing=0.05, vertical_spacing=0.08, shared_yaxes=True,
                        subplot_titles=[f"{LABELS[k].split(' (')[0]} · {b:g} m board left out" for k in KEYS for b in BOARDS])
    names = list(BASE)
    for row, key in enumerate(KEYS, start=1):
        for col, left in enumerate(BOARDS, start=1):
            first = row == 1 and col == 1
            rs = [r for r in summary if r["left_out_m"] == left]
            for kind, symbol, label in ((DEPTH, "circle", "with distance, fitted on the other two boards"),
                                        (POOLED, "circle-open", "no distance, fitted on the other two boards")):
                xs, ys, cs = [], [], []
                for i, name in enumerate(names):
                    r = next((r for r in rs if r["method"] == name + kind and "+" in str(r["fit_on"])), None)
                    if r is not None:
                        xs.append(i)
                        ys.append(r[key])
                        cs.append(COLOUR[name])
                ys, sym = _clip(ys, LIMITS["lobo"][key])
                sym = [s_ if s_ != "circle" else symbol for s_ in sym]
                fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(symbol=sym, size=11, color=cs,
                                         line=dict(width=1.5, color=cs)), name=label, legendgroup=label,
                                         showlegend=False), row, col)
                if first:  # the legend's own marker (the data's first one may be a clipped ▲)
                    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=label, legendgroup=label,
                                             marker=dict(symbol=symbol, size=11, color="#555",
                                                         line=dict(width=1.5, color="#555"))), row, col)
            xs, ys, cs, txt = [], [], [], []
            for i, name in enumerate(names):
                for r in rs:
                    if r["method"] == name and "+" not in str(r["fit_on"]):
                        xs.append(i + 0.25)
                        ys.append(r[key])
                        cs.append(COLOUR[name])
                        txt.append(f"fitted at {r['fit_on']}")
            ys, sym = _clip(ys, LIMITS["lobo"][key])
            sym = [s_ if s_ != "circle" else "x" for s_ in sym]
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", text=txt, marker=dict(symbol=sym, size=8, color=cs),
                                     name="E7(c) baseline: fitted on one of the other boards", legendgroup="base",
                                     showlegend=False), row, col)
            if first:
                fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", legendgroup="base",
                                         name="E7(c) baseline: fitted on one of the other boards",
                                         marker=dict(symbol="x", size=8, color="#555")), row, col)
            g = next((r for r in rs if r["method"] == GEOMETRY), None)
            if g is not None:
                fig.add_trace(go.Scatter(x=[-0.5, len(names) - 0.5], y=[float(g[key])] * 2, mode="lines",  # type: ignore[arg-type]
                                         line=dict(color="black", width=2.5), legendgroup="geo", showlegend=first,
                                         name="geometry, kappa from the same 18 targets"), row, col)
            if key != "combined":
                fig.add_hline(y=0, line=dict(color="#999", width=1), row=row, col=col)  # type: ignore[arg-type]
            fig.update_xaxes(tickvals=list(range(len(names))), ticktext=names if row == 3 else [""] * len(names),
                             tickangle=45, row=row, col=col)
        fig.update_yaxes(title_text=LABELS[key], row=row, col=1)
    for row, key in enumerate(KEYS, start=1):
        fig.update_yaxes(range=list(LIMITS["lobo"][key]), row=row)
    fig.update_layout(title="E7b · 1. Leave one board out: a polynomial with distance as an input", width=1800,
                      height=1450, template="plotly_white", margin=dict(t=200, b=330),
                      legend=dict(orientation="h", y=1.03, yanchor="bottom", font=dict(size=12)))
    fig.add_annotation(text="<b>How to read:</b> each polynomial (x axis; colour) is fitted on the other two boards' 18 "
                            "targets and scored on the left-out board. Filled: with (1/d)·[1, x, y] added; open: the same "
                            "without distance; ×: E7(c)'s baseline,<br>fitted on one of the other boards alone. Black "
                            "line: geometry, kappa from the same 18 targets. Distance helps where the filled point is "
                            "nearer 0 than the × in all three rows. ▲ / ▼: beyond the axis, drawn at the edge. "
                            "Median over sessions, then people.",
                       xref="paper", yref="paper", x=0, y=-0.2, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


def figure_n(summary: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=3, cols=3, horizontal_spacing=0.06, vertical_spacing=0.09,
                        subplot_titles=[f"{LABELS[k].split(' (')[0]} · {b:g} m board" for k in KEYS for b in BOARDS])
    lines = [(GEOMETRY, dict(color="black", width=3.5), "geometry")]
    lines += [(name + DEPTH, dict(color=COLOUR[name], width=3.5 if name == MAIN else 1.3), name + DEPTH) for name in BASE]
    lines += [(MAIN + POOLED, dict(color=COLOUR[MAIN], width=2, dash="dot"), f"{MAIN}, no distance"),
              (MAIN + OFFSETS, dict(color=COLOUR[MAIN], width=2, dash="dash"), f"{MAIN} + board offsets (diagnostic)")]
    for row, key in enumerate(KEYS, start=1):
        for col, board in enumerate(BOARDS, start=1):
            for method, style, label in lines:
                rs = sorted((r for r in summary if r["method"] == method and r["board_m"] == board),
                            key=lambda r: int(r["n"]))  # type: ignore[call-overload]
                if rs:
                    ys, sym = _clip([r[key] for r in rs], LIMITS["n"][key])
                    fig.add_trace(go.Scatter(x=[r["n"] for r in rs], y=ys, mode="lines+markers",
                                             line=style, marker=dict(size=[4 if s_ == "circle" else 9 for s_ in sym],
                                                                     symbol=sym), name=label, legendgroup=label,
                                             showlegend=row == 1 and col == 1), row, col)
            fig.add_vrect(x0=8.5, x1=9.5, fillcolor="#eee", line_width=0, layer="below", row=row, col=col)  # type: ignore[arg-type]
            if key != "combined":
                fig.add_hline(y=0, line=dict(color="#999", width=1), row=row, col=col)  # type: ignore[arg-type]
            fig.update_xaxes(title_text="n: targets fitted on, on every board; 9 = scored on its own targets"
                             if row == 3 else None, dtick=1, range=[0.5, 9.5], row=row, col=col)
            fig.update_yaxes(range=list(LIMITS["n"][key]), row=row, col=col)
        fig.update_yaxes(title_text=LABELS[key], row=row, col=1)
    fig.update_layout(title="E7b · 2. n targets of every board: a polynomial with distance as an input", width=1700,
                      height=1350, template="plotly_white", margin=dict(t=230, b=150),
                      legend=dict(orientation="h", y=1.03, yanchor="bottom", font=dict(size=11)))
    fig.add_annotation(text="<b>How to read:</b> every method is fitted on n random targets of every board and scored "
                            "on the others (grey n = 9: scored on its own targets). Coloured: each polynomial with "
                            "(1/d)·[1, x, y]; red dotted: the 6-term<br>without distance; red dashed: the 6-term with "
                            "one constant per board instead of distance, a diagnostic for the eye moving in the image "
                            "between boards (F31). Black: geometry. ▲ / ▼: beyond the axis. Every variant is in results.csv.",
                       xref="paper", yref="paper", x=0, y=-0.05, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** E7(b): whether giving a polynomial the target's distance, (1/d)·[1, x, y] added to
every polynomial from E7 (d = the target's measured depth), lowers the error at other distances. E7(c), a
polynomial fitted on one board, is the baseline: the distance terms should lower combined, signed horizontal and
signed vertical error alike (decision 262). The terms cannot be fitted on one board, so every fit spans several.

**How it is computed.** (1) Leave one board out: fit on the other two boards' 18 targets, score on the left-out
board; also without distance, E7(c)'s one-board fits, and geometry with kappa from the 18 targets (figure.png).
(2) n targets per board: n random targets of every board (50 picks per n), scored on the rest of every board;
n = 9 scored on its own targets; each polynomial with distance, without (pooled) and with one constant per board,
a diagnostic for the eye moving in the image between boards (F31) (figure_n.png). Scoring is the geometric
pipeline's (angle at the scene camera, per-target median after settling). Medians per session, person, people.

**results.csv.** `level` lobo (every session), `pooled lobo`, `pick` (every pick), `pooled n`."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    lobo = leave_one_board_out(folders)
    picks = per_board_n(folders)
    s_lobo, s_n = summarise_lobo(lobo), summarise(picks)
    rows = ([{"level": "lobo", **r} for r in lobo] + s_lobo + [{"level": "pick", **r} for r in picks] + s_n)
    return ExperimentResult(rows, figure_lobo(s_lobo), ABOUT, extra_figures={"figure_n": figure_n(s_n)})


EXPERIMENTS["E7b"] = Experiment("E7b", "Does giving the polynomial the target's distance lower the error at other "
                                       "distances, in both directions?", run)
