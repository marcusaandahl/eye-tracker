"""E7 (a), (c): polynomial mapping vs geometry, at the same and at the wrong distance (issue #30, PRD 08,
DECISIONS 161, 175-178, 249-257).

    uv run experiment E7a [sessions...]
    uv run experiment E7c [sessions...]

The standard alternative to the geometric pipeline is a fitted mapping: a polynomial from the pupil in the
eye image to the gaze direction seen from the scene camera (et_core.mapping). Both are scored the same way:
the angle at the scene camera between the gaze and the target, per target the median over its frames after
settling (decisions 249-250).

(a) Same distance: on each board, fit on N of its 9 targets, score on the rest of that board. Geometry:
    kappa from the N targets, N = 1…8; each polynomial from its number of terms to 8. N = 8 is leave one
    out. Today's default (kappa from the calibration recording) is a marker at N = 1; a variant of every
    polynomial adds the calibration recording as an extra fitting point on the 1 m board (decisions 255-256).
(c) Wrong distance: fit on all 9 targets at 1 m (main) or 2 m (extra), score on the other boards; compared
    with "own error + parallax" as signed vectors: the fitting board's leave-one-out signed error plus the
    parallax computed exactly per target (decision 251).
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     target_signed, track)
from et_core.gaze import SETTLE_S, EyeTrack, evaluate
from et_core.mapping import (MAIN, POLYNOMIALS, Features, Mapping, Stacked, angle_between, angles_of, features,
                             fit, median_features, stack)
from et_core.session import load_session

PICKS = 50  # picks per N: every pick when there are at most this many, else this many at random (decision 255)
WORKERS = 4
BOARDS = (1.0, 2.0, 3.0)
FIT_DISTANCES = (1.0, 2.0)  # (c): 1 m main, 2 m extra (decision 178)
GEOMETRY = "geometry"
WITH_CAL = " + calibration recording"
METHODS = [GEOMETRY, *POLYNOMIALS, *(p + WITH_CAL for p in POLYNOMIALS)]
BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}


# ---- one session's targets, as the polynomial sees them ----

@dataclass(frozen=True)
class TargetFrames:
    """One recorded target step: its frames' pupils (kept, warmed up, after settling) and its direction."""

    step: int
    distance_m: float
    is_calibration: bool
    target: np.ndarray  # scene frame, mm
    frames: list[Features]
    truth: np.ndarray  # (2,) angles from the scene camera, degrees
    stacked: Stacked  # the frames as arrays, for fast scoring
    point: Features  # the fitting point: the median over the frames (decision 250)


Inputs = str  # "pupil" (E7), "pccr" or "pupil, glint frames" (issue #36, decisions 297-299)
INPUTS = ("pupil", "pccr", "pupil, glint frames")
MIN_GLINT_FRAMES = 5  # a target needs this many usable glint frames after settling (decision 299)


def target_frames(tr: EyeTrack, glints: dict[int, tuple[float, float]] | None = None, subtract: bool = False,
                  min_frames: int = 1) -> list[TargetFrames]:
    """Every target step with a found tag and at least `min_frames` usable pupils: the same frames the geometric
    pipeline uses (decision 250). glints: only frames with a cluster centre; subtract: x, y = pupil − centre (PCCR)."""
    out = []
    for seg in tr.session.segments:
        tgt = tr.targets.get(seg.step)
        if seg.tag_id is None or seg.distance_m is None or tgt is None:
            continue
        w = 1000.0 / float(tgt[2])  # 1 / the measured depth, 1/m (decision 261)
        fs: list[Features] = []
        for f in tr.frames:
            if f.eye is None or not f.eye.warmed_up or not seg.start + SETTLE_S <= f.t < seg.end:
                continue
            if glints is not None and f.frame not in glints:
                continue
            ft: Features = {**features(f.eye.ellipse), "w": w, "board": seg.distance_m}
            if glints is not None and subtract:
                ft["x"] -= glints[f.frame][0]
                ft["y"] -= glints[f.frame][1]
            fs.append(ft)
        if len(fs) >= min_frames:
            out.append(TargetFrames(seg.step, seg.distance_m, seg.is_calibration, np.asarray(tgt, float), fs,
                                    angles_of(np.asarray(tgt, float))[0], stack(fs), median_features(fs)))
    return out


def inputs_for(folder: Path, inputs: Inputs = "pupil") -> tuple[EyeTrack, list[TargetFrames]]:
    """The default run's track (geometry, the eye's position) and the polynomial's targets for `inputs`."""
    from et_analysis import pccr
    from et_analysis.experiments import default_settings
    tr = track(folder)
    if inputs == "pupil":
        return tr, target_frames(tr)
    st = replace(default_settings(Path(folder)), glint_crop=True)
    centres = pccr.resolve(pccr.load(Path(folder) / "processed" / st.image_run))
    return tr, target_frames(track(folder, st), centres, subtract=inputs == "pccr", min_frames=MIN_GLINT_FRAMES)


def score(m: Mapping, t: TargetFrames) -> tuple[float, float, float]:
    """(combined, signed horizontal, signed vertical) for one target: medians over its frames."""
    pred = m.predict_stacked(t.stacked)
    err = angle_between(pred, np.tile(t.truth, (len(pred), 1)))
    return float(np.median(err)), float(np.median(pred[:, 0] - t.truth[0])), float(np.median(pred[:, 1] - t.truth[1]))


def _board_row(scores: list[tuple[float, float, float]]) -> dict[str, float]:
    a = np.array(scores)
    return {"combined": float(np.median(a[:, 0])), "signed_h": float(np.median(a[:, 1])),
            "signed_v": float(np.median(a[:, 2]))}


def _picks(pool: list[int], n: int, picks: int, rng: np.random.Generator) -> list[tuple[int, ...]]:
    if comb(len(pool), n) <= picks:
        return list(combinations(pool, n))
    seen: set[tuple[int, ...]] = set()
    while len(seen) < picks:
        seen.add(tuple(sorted(int(x) for x in rng.choice(pool, size=n, replace=False))))
    return sorted(seen)


# ---- (a): same distance ----

def _job(args: tuple[Path, int, int, str]) -> list[dict[str, object]]:
    folder, picks, seed, inputs = args
    tr, targets = inputs_for(folder, inputs)
    session = load_session(folder)
    subject = str(session.info.get("subject", "?"))
    data = SessionData(Path(folder), subject, False, evaluate(tr), {}, list(session.segments))
    cal = next((t for t in targets if t.is_calibration), None)
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []
    for board in BOARDS:
        grid = {t.step: t for t in targets if t.distance_m == board and not t.is_calibration}
        pool = sorted(grid)
        for n in range(1, len(pool) + 1):  # n = all: scored on its own fitting targets (decision 260)
            for i, pick in enumerate(_picks(pool, n, picks, rng)):
                held = [s for s in pool if s not in pick] or list(pool)
                base = {"session": Path(folder).name, "subject": subject, "board_m": board, "n": n, "pick": i}
                try:  # geometry: kappa from the picked targets
                    ev = evaluate(tr, kappa_steps=list(pick))
                    res = {r["step"]: r for r in ev.results}
                    signed = target_signed(data, ev)
                    sc = [(float(res[s][KNOWN]), *signed[s]) for s in held  # type: ignore[arg-type]
                          if s in signed and res[s][KNOWN] is not None and np.isfinite(float(res[s][KNOWN]))]  # type: ignore[arg-type]
                    if sc:
                        rows.append({**base, "method": GEOMETRY, **_board_row(sc)})  # type: ignore[arg-type]
                except SystemExit:
                    pass
                for name, p in POLYNOMIALS.items():
                    fit_on = [grid[s] for s in pick]
                    variants = [(name, fit_on)]
                    if board == 1.0 and cal is not None:
                        variants.append((name + WITH_CAL, fit_on + [cal]))
                    for method, pts in variants:
                        if len(pts) < p.n_terms:
                            continue
                        m = fit(p, [t.point for t in pts], np.array([t.truth for t in pts]))
                        rows.append({**base, "method": method, **_board_row([score(m, grid[s]) for s in held])})
    return rows


def all_picks(folders: list[Path], picks: int = PICKS, workers: int = WORKERS,
              inputs: Inputs = "pupil") -> list[dict[str, object]]:
    jobs = [(Path(f), picks, 1000 * i, inputs) for i, f in enumerate(folders)]
    if workers <= 1:
        return [r for j in jobs for r in _job(j)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return [r for rows in ex.map(_job, jobs) for r in rows]


KEYS = ("combined", "signed_h", "signed_v")


def _pool(rows: list[dict[str, object]], keys: tuple[str, ...]) -> dict[str, float]:
    """Median per session, then per person, then over people (each once); p25/p75 over the sessions."""
    out: dict[str, float] = {}
    for key in keys:
        per_person: dict[str, list[float]] = {}
        for sess in sorted({str(r["session"]) for r in rows}):
            vals = [float(r[key]) for r in rows if r["session"] == sess and np.isfinite(float(r[key]))]  # type: ignore[arg-type]
            if vals:
                subj = str(next(r["subject"] for r in rows if r["session"] == sess))
                per_person.setdefault(subj, []).append(float(np.median(vals)))
        sess_meds = [m for v in per_person.values() for m in v]
        out[key] = float(np.median([np.median(v) for v in per_person.values()])) if per_person else float("nan")
        out[f"{key}_p25"] = float(np.percentile(sess_meds, 25)) if sess_meds else float("nan")
        out[f"{key}_p75"] = float(np.percentile(sess_meds, 75)) if sess_meds else float("nan")
    return out


def summarise(picks: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for method in METHODS:
        for board in BOARDS:
            rs_m = [r for r in picks if r["method"] == method and r["board_m"] == board]
            for n in sorted({int(r["n"]) for r in rs_m}):  # type: ignore[call-overload]
                rs = [r for r in rs_m if r["n"] == n]
                out.append({"level": "pooled", "method": method, "board_m": board, "n": n, "picks": len(rs),
                            **_pool(rs, KEYS)})
    return out


def default_geometry(folders: list[Path]) -> list[dict[str, object]]:
    """Today's default, kappa from the calibration recording alone, scored on every grid target per board
    (the marker at N = 1, decision 256)."""
    rows: list[dict[str, object]] = []
    for folder in folders:
        tr = track(folder)
        session = load_session(folder)
        data = SessionData(Path(folder), str(session.info.get("subject", "?")), False, evaluate(tr), {},
                           list(session.segments))
        signed = target_signed(data)
        steps = {t.step: t.distance_m for t in target_frames(tr) if not t.is_calibration}
        res = {r["step"]: r for r in data.evaluation.results}
        for board in BOARDS:
            sc = [(float(res[s][KNOWN]), *signed[s]) for s, d in steps.items() if d == board  # type: ignore[arg-type]
                  and s in signed and res[s][KNOWN] is not None and np.isfinite(float(res[s][KNOWN]))]  # type: ignore[arg-type]
            if sc:
                rows.append({"session": Path(folder).name, "subject": data.subject, "board_m": board,
                             **_board_row(sc)})  # type: ignore[arg-type]
    return rows


# ---- (c): wrong distance ----

def parallax(eye: np.ndarray, targets: np.ndarray, fit_depth_mm: float) -> np.ndarray:
    """The exact parallax of a mapping fitted at fit_depth_mm (decision 251): the line from the eye to each
    target crosses the fitting depth at P; the mapping gives P's direction instead of the target's.
    (N, 2) signed angles P − target, degrees (+ right, + below). Scene frame, mm."""
    e, t = np.asarray(eye, float), np.atleast_2d(np.asarray(targets, float))
    p = e + (t - e) * ((fit_depth_mm - e[2]) / (t[:, 2] - e[2]))[:, None]
    return angles_of(p) - angles_of(t)


def wrong_distance(folders: list[Path], inputs: Inputs = "pupil") -> list[dict[str, object]]:
    """Per session, fitting distance, polynomial and test board: measured signed error vs own + parallax."""
    rows: list[dict[str, object]] = []
    for folder in folders:
        tr, targets = inputs_for(folder, inputs)
        ev = evaluate(tr)
        subject = str(tr.session.info.get("subject", "?"))
        eye = np.median([[g["eye_x"], g["eye_y"], g["eye_z"]] for g in ev.gaze_rows], axis=0)
        b = float(np.hypot(eye[0], eye[1]))
        grid = [t for t in targets if not t.is_calibration]
        for fit_m in FIT_DISTANCES:
            on = [t for t in grid if t.distance_m == fit_m]
            if not on:
                continue
            fit_depth = float(np.median([t.target[2] for t in on]))
            for name, p in POLYNOMIALS.items():
                if len(on) < p.n_terms:
                    continue
                m = fit(p, [t.point for t in on], np.array([t.truth for t in on]))
                own_sc = []  # the fitting board's leave-one-out (as in (a), N = all but one)
                for t in on:
                    rest = [u for u in on if u is not t]
                    if len(rest) >= p.n_terms:
                        own_sc.append(score(fit(p, [u.point for u in rest], np.array([u.truth for u in rest])), t))
                own = _board_row(own_sc) if own_sc else {k: float("nan") for k in KEYS}
                for board in BOARDS:
                    test = [t for t in grid if t.distance_m == board]
                    if board == fit_m or not test:
                        continue
                    meas = _board_row([score(m, t) for t in test])
                    par = parallax(eye, np.array([t.target for t in test]), fit_depth)
                    depth = float(np.median([t.target[2] for t in test]))
                    ph, pv = float(np.median(par[:, 0])), float(np.median(par[:, 1]))
                    rows.append({"session": Path(folder).name, "subject": subject, "method": name, "fit_m": fit_m,
                                 "board_m": board, "measured": meas["combined"], "measured_h": meas["signed_h"],
                                 "measured_v": meas["signed_v"], "own": own["combined"], "own_h": own["signed_h"],
                                 "own_v": own["signed_v"], "parallax_h": ph, "parallax_v": pv,
                                 "predicted_h": own["signed_h"] + ph, "predicted_v": own["signed_v"] + pv,
                                 "gap_h": meas["signed_h"] - own["signed_h"] - ph,
                                 "gap_v": meas["signed_v"] - own["signed_v"] - pv,
                                 "approx_deg": float(np.degrees(b * abs(1 / depth - 1 / fit_depth))), "b_mm": b,
                                 "depth_mm": depth, "fit_depth_mm": fit_depth})
    return rows


C_KEYS = ("measured", "measured_h", "measured_v", "own", "own_h", "own_v", "parallax_h", "parallax_v",
          "predicted_h", "predicted_v", "gap_h", "gap_v", "approx_deg")


def summarise_c(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for method in POLYNOMIALS:
        for fit_m in FIT_DISTANCES:
            for board in BOARDS:
                rs = [r for r in rows if r["method"] == method and r["fit_m"] == fit_m and r["board_m"] == board]
                if rs:
                    out.append({"level": "pooled", "method": method, "fit_m": fit_m, "board_m": board,
                                **_pool(rs, C_KEYS)})
    return out


# ---- figures and runs ----

def _style(method: str) -> dict[str, object]:
    if method == GEOMETRY:
        return dict(color="black", width=3.5)
    if method == MAIN:
        return dict(color="#d62728", width=3.5)
    if method == MAIN + WITH_CAL:
        return dict(color="#d62728", width=2, dash="dash")
    palette = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
               "#aec7e8"]
    others = [p for p in POLYNOMIALS if p != MAIN]
    return dict(color=palette[others.index(method) % len(palette)], width=1.3,
                dash="dot" if method.startswith("ellipse") else "solid")


C_LIM = 25.0  # E7c's signed axis (°); values beyond are drawn at the edge as ▲ / ▼


def _clip(ys: list[object]) -> tuple[list[float], list[str]]:
    v = [float(y) for y in ys]  # type: ignore[arg-type]
    return ([float(np.clip(y, -C_LIM * 0.97, C_LIM * 0.97)) for y in v],
            ["triangle-up" if y > C_LIM else "triangle-down" if y < -C_LIM else "circle" for y in v])


SHOWN = [GEOMETRY, *POLYNOMIALS, MAIN + WITH_CAL]  # every "+ calibration recording" variant is in results.csv


def figure_a(summary: list[dict[str, object]], default: list[dict[str, object]]) -> go.Figure:
    titles = [f"{label} · {b:g} m board" for label in ("Combined error", "Signed horizontal (+ right)",
                                                       "Signed vertical (+ below)") for b in BOARDS]
    fig = make_subplots(rows=3, cols=3, subplot_titles=titles, horizontal_spacing=0.06, vertical_spacing=0.09)
    for row, key in enumerate(KEYS, start=1):
        for col, board in enumerate(BOARDS, start=1):
            for method in SHOWN:
                rs = sorted((r for r in summary if r["method"] == method and r["board_m"] == board),
                            key=lambda r: int(r["n"]))  # type: ignore[call-overload]
                if not rs:
                    continue
                fig.add_trace(go.Scatter(x=[r["n"] for r in rs], y=[r[key] for r in rs], mode="lines+markers",
                                         line=_style(method), marker=dict(size=4), name=method, legendgroup=method,
                                         showlegend=row == 1 and col == 1), row, col)
            pooled_default = _pool([r for r in default if r["board_m"] == board], (key,))[key] if default else np.nan
            fig.add_trace(go.Scatter(x=[1], y=[pooled_default], mode="markers",
                                     marker=dict(symbol="star", size=15, color="black"),
                                     name="geometry, kappa from the calibration recording (today's default)",
                                     legendgroup="default", showlegend=row == 1 and col == 1), row, col)
            fig.add_vrect(x0=8.5, x1=9.5, fillcolor="#eee", line_width=0, layer="below", row=row, col=col)  # type: ignore[arg-type]
            fig.update_xaxes(title_text="N: targets fitted on (this board); 9 = scored on its own targets"
                             if row == 3 else None, dtick=1, range=[0.5, 9.5], row=row, col=col)
            if row == 1:
                fig.update_yaxes(range=[0, 8], row=row, col=col)
            else:
                fig.add_hline(y=0, line=dict(color="#999", width=1), row=row, col=col)  # type: ignore[arg-type]
                fig.update_yaxes(range=[-5, 5], row=row, col=col)
        fig.update_yaxes(title_text=f"{'median error' if key == 'combined' else 'signed error'} (°)", row=row, col=1)
    fig.update_layout(title="E7a · Polynomial vs geometry, fitted and tested on the same board", width=1700,
                      height=1350, template="plotly_white", margin=dict(t=230, b=150),
                      legend=dict(orientation="h", y=1.03, yanchor="bottom", font=dict(size=11)))
    fig.add_annotation(text="<b>How to read:</b> each method is fitted on N of a board's 9 targets and scored on the "
                            "others of that board (N = 8: leave one out; grey N = 9: scored on the same 9 it was fitted "
                            "on,<br>so the step 8 → 9 shows overfitting). Geometry: kappa from the N targets. Polynomials: "
                            "pupil → gaze direction; dotted: on the whole ellipse. Each line starts at the fewest targets "
                            "it can be fitted on.<br>Red dashed: the 6-term with the calibration recording as an extra "
                            "point (1 m board only). Star: today's default. Median over picks, sessions, then people.",
                       xref="paper", yref="paper", x=0, y=-0.05, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


def figure_c(summary: list[dict[str, object]], rows: list[dict[str, object]]) -> go.Figure:
    titles = [f"{label} · fitted at {f:g} m" for label in ("Signed horizontal (+ right)", "Signed vertical (+ below)")
              for f in FIT_DISTANCES]
    fig = make_subplots(rows=2, cols=2, subplot_titles=titles, horizontal_spacing=0.08, vertical_spacing=0.14)
    for row, axis in enumerate(("h", "v"), start=1):
        for col, fit_m in enumerate(FIT_DISTANCES, start=1):
            first = row == 1 and col == 1
            for method in POLYNOMIALS:
                rs = sorted((r for r in summary if r["method"] == method and r["fit_m"] == fit_m),
                            key=lambda r: float(r["board_m"]))  # type: ignore[arg-type]
                ys, sym = _clip([r[f"measured_{axis}"] for r in rs])
                fig.add_trace(go.Scatter(x=[r["board_m"] for r in rs], y=ys,
                                         mode="lines+markers", line=_style(method), marker=dict(size=6, symbol=sym),
                                         name=f"measured, {method}", legendgroup=method, showlegend=first), row, col)
                if method == MAIN:
                    for key, dash, label in ((f"predicted_{axis}", "dash", "predicted: own error + parallax, 6-term"),
                                             (f"parallax_{axis}", "dot", "parallax alone")):
                        fig.add_trace(go.Scatter(x=[r["board_m"] for r in rs], y=[r[key] for r in rs],
                                                 mode="lines+markers", line=dict(color="black", dash=dash, width=2.5),
                                                 marker=dict(size=7, symbol="x"), name=label, legendgroup=label,
                                                 showlegend=first), row, col)
            dots = [r for r in rows if r["method"] == MAIN and r["fit_m"] == fit_m]
            fig.add_trace(go.Scatter(x=[float(r["board_m"]) + 0.06 for r in dots],  # type: ignore[arg-type]
                                     y=_clip([r[f"measured_{axis}"] for r in dots])[0], mode="markers",
                                     marker=dict(color="#d62728", size=7, opacity=0.5,
                                                 symbol=_clip([r[f"measured_{axis}"] for r in dots])[1]),
                                     name="sessions, 6-term",
                                     legendgroup="dots", showlegend=first), row, col)
            fig.add_vline(x=fit_m, line=dict(color="#bbb", dash="dot"), row=row, col=col)  # type: ignore[arg-type]
            fig.add_hline(y=0, line=dict(color="#999", width=1), row=row, col=col)  # type: ignore[arg-type]
            fig.update_xaxes(title_text="board (m)" if row == 2 else None, tickvals=list(BOARDS), range=[0.8, 3.2],
                             row=row, col=col)
            fig.update_yaxes(title_text="signed error (°)" if col == 1 else None, range=[-C_LIM, C_LIM], row=row, col=col)
    fig.update_layout(title="E7c · Polynomial fitted at one distance, tested at the others", width=1500, height=1100,
                      template="plotly_white", margin=dict(t=230, b=150),
                      legend=dict(orientation="h", y=1.03, yanchor="bottom", font=dict(size=11)))
    fig.add_annotation(text="<b>How to read:</b> each polynomial is fitted on all 9 targets of one board (grey line) "
                            "and tested on the other boards. Coloured: the measured signed error, median over "
                            "sessions then people; red dots: sessions (6-term).<br>Black dashed: the prediction, the "
                            "fitting board's own leave-one-out error plus the parallax computed from the eye and target "
                            "positions; black dotted: the parallax alone. ▲ / ▼: beyond ±25°, drawn at the edge.",
                       xref="paper", yref="paper", x=0, y=-0.07, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT_A = """**What it shows.** E7(a): the standard alternative to the geometric pipeline, a polynomial from the pupil
in the eye image to the gaze direction, against geometry, fitted and tested on the same board.

**How it is computed.** On each board, each method is fitted on N of its 9 grid targets (every pick when there are
at most 50, else 50 random ones) and scored on the board's other targets (decision 255). Geometry: kappa from the N targets (the
median per target, then over targets). Polynomials (et_core.mapping): one fitting point per target, the median pupil
over its frames after settling, paired with the target's direction seen from the scene camera; each from its number
of terms to 8; N = 9 fits all 9 and scores them on the same 9, so the step from 8 (leave one out) to 9 shows
how much a method overfits (decision 260). Scoring is the geometric pipeline's: the angle at the scene camera, the median per target over its
frames after settling. Per N: the board median over the held-out targets, the median over picks per session, then
per person, then over people. Today's default (kappa from the calibration recording alone) is the star at N = 1.
Every polynomial also runs with the calibration recording as an extra fitting point on the 1 m board
(`+ calibration recording`, in results.csv; only the 6-term one is drawn).

**results.csv.** `level` pick (every pick), `pooled` (per method, board and N), `default` (today's default per
session and board)."""

ABOUT_C = """**What it shows.** E7(c): a polynomial fitted at one distance (1 m, the main case, and 2 m) and used at
the others, against the prediction "own error + parallax" (Mardanbegi & Hansen 2012), as signed vectors.

**How it is computed.** Each polynomial is fitted on all 9 grid targets of the fitting board and scored on the other
boards (signed horizontal and vertical error, board median). Own error: the fitting board's leave-one-out signed
error. Parallax, exact per target: the line from the eye (pye3d's median eyeball, default evaluation) to the target
crosses the fitting depth at P; the mapping gives P's direction instead of the target's. Predicted = own +
parallax. `approx_deg` = b × |1/d − 1/d_fit| for reference. Medians per session, then person, then people.

**results.csv.** `level` session (every session, method and fitting distance), `pooled`."""


def run_a(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    picks = all_picks(folders)
    summary = summarise(picks)
    default = default_geometry(folders)
    rows = [{"level": "pick", **r} for r in picks] + summary + [{"level": "default", **r} for r in default]
    return ExperimentResult(rows, figure_a(summary, default), ABOUT_A)


def run_c(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows = wrong_distance([s.folder for s in sessions])
    summary = summarise_c(rows)
    return ExperimentResult([{"level": "session", **r} for r in rows] + summary, figure_c(summary, rows), ABOUT_C)


EXPERIMENTS["E7a"] = Experiment("E7a", "Same distance: is a fitted polynomial better or worse than geometry?", run_a)
EXPERIMENTS["E7c"] = Experiment("E7c", "Wrong distance: is the polynomial's error its own error plus parallax?", run_c)
