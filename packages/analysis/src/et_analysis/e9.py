"""E9: how the methods interact (issue #37, PRD 07, DECISIONS 164, 171, 328-331).

    uv run experiment E9 [sessions...]

A grid on the same sessions, from runs already processed: 5 image runs (where and with what the pupil is found) × 5
mappings (how the pupil becomes a gaze direction), each calibrated once at 1 m:

    image runs   whole image, EllSeg crop, glint crop (EllSeg); Hough, dark blob (each on its own pupil-following crop)
    mappings     geometric with pye3d's eyeball fixed (today), re-fitted, or fresh per board (kappa from the
                 calibration recording); the linear pupil-centre polynomial; linear PCCR (the glint run's glints
                 matched to the run's pupils by frame). Polynomials: fitted on the 1 m board, scored there leaving
                 one out, and on the 2 and 3 m boards.

Two tables: all 9 targets per board (no PCCR), and the middle and bottom rows (PCCR's reach, no glints on the top row)
with every cell, the main comparison. "Changes its ranking": a pair of image runs (or mappings) whose order flips
between two mappings (or image runs) by more than 0.3° each way (decision 330).
"""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis import pccr
from et_analysis.e7 import BOARDS, TargetFrames, _pool, score, target_frames
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     default_settings, evaluate, target_signed, track)
from et_core.mapping import POLYNOMIALS, fit
from et_core.session import image_stage_done

IMAGE_RUNS: dict[str, dict[str, object]] = {"whole image": {"eye_crop": False}, "EllSeg crop": {},
                                            "glint crop": {"glint_crop": True}, "Hough": {"detector": "hough"},
                                            "dark blob": {"detector": "blob"}}
GEOMETRIC = {"geometric, eyeball fixed": {}, "geometric, eyeball re-fitted": {"fixed_eyeball": False},
             "geometric, fresh pye3d per board": {"fresh_per_board": True}}
MAPPINGS = [*GEOMETRIC, "polynomial (pupil centre)", "PCCR"]
POLY = "linear"  # decision 329; Hennessey and 6-term in results.csv where they fit
EXTRA_POLYS = ("Hennessey", "6-term")
MAIN_ROWS = set(range(3, 9))  # grid positions of the middle and bottom rows
FLIP_DEG = 0.3  # decision 330
TABLES = {"all targets": None, "middle and bottom rows": MAIN_ROWS}


def _settings(folder: Path, image_run: str, extra: dict[str, object] | None = None):
    return replace(default_settings(Path(folder)), **IMAGE_RUNS[image_run], **(extra or {}))  # type: ignore[arg-type]


def _geometric_targets(s: SessionData, image_run: str, mapping: str) -> list[dict[str, object]] | str:
    st = _settings(s.folder, image_run, GEOMETRIC[mapping])
    if not image_stage_done(s.folder / "processed" / st.image_run):
        return "no image run"
    try:
        ev = evaluate(track(s.folder, st))
    except SystemExit as err:
        return str(err)
    data = replace(s, evaluation=ev)
    signed = target_signed(data, ev)
    out = []
    for r in ev.results:
        if r["tag_id"] is None or r["is_calibration"] or r["distance_m"] is None or r[KNOWN] is None:
            continue
        if not np.isfinite(float(r[KNOWN])) or r["step"] not in signed:  # type: ignore[arg-type]
            continue
        out.append({"distance_m": r["distance_m"], "grid_pos": r["grid_pos"], "combined_deg": float(r[KNOWN]),  # type: ignore[arg-type]
                    "signed_h_deg": signed[r["step"]][0], "signed_v_deg": signed[r["step"]][1]})
    return out


def _poly_targets(targets: list[TargetFrames], segs: dict[int, int], poly: str) -> list[dict[str, object]] | str:
    """Fitted on the 1 m board (leave one out there), scored on every board."""
    p = POLYNOMIALS[poly]
    grid = [t for t in targets if not t.is_calibration]
    on = [t for t in grid if t.distance_m == 1.0]
    if len(on) < p.n_terms:
        return f"too few targets on the 1 m board ({len(on)} < {p.n_terms})"
    m = fit(p, [t.point for t in on], np.array([t.truth for t in on]))
    out = []
    for t in grid:
        mm = m
        if t.distance_m == 1.0:
            rest = [u for u in on if u is not t]
            if len(rest) < p.n_terms:
                continue
            mm = fit(p, [u.point for u in rest], np.array([u.truth for u in rest]))
        c, h, v = score(mm, t)
        out.append({"distance_m": t.distance_m, "grid_pos": segs[t.step], "combined_deg": c, "signed_h_deg": h,
                    "signed_v_deg": v})
    return out


def cell_targets(s: SessionData, image_run: str, mapping: str, poly: str = POLY) -> list[dict[str, object]] | str:
    """Per grid target of one session: the errors of one cell, or why the cell is empty."""
    if mapping in GEOMETRIC:
        return _geometric_targets(s, image_run, mapping)
    st = _settings(s.folder, image_run)
    if not image_stage_done(s.folder / "processed" / st.image_run):
        return "no image run"
    tr = track(s.folder, st)
    segs = {g.step: g.grid_pos for g in tr.session.segments}
    if mapping == "PCCR":
        glint_run = s.folder / "processed" / _settings(s.folder, "glint crop").image_run
        if not (glint_run / "glints.csv").is_file():
            return "no glints"
        centres = pccr.resolve(pccr.load(glint_run))
        targets = target_frames(tr, centres, subtract=True, min_frames=5)
    else:
        targets = target_frames(tr)
    return _poly_targets(targets, segs, poly)  # type: ignore[arg-type]


def ranking_flips(score_of: dict[tuple[str, str], float]) -> list[dict[str, object]]:
    """Pairs of row levels whose order flips between two column levels by more than FLIP_DEG each way."""
    rows = sorted({r for r, _ in score_of})
    cols = sorted({c for _, c in score_of})
    out = []
    for a, b in combinations(rows, 2):
        for c1, c2 in combinations(cols, 2):
            if not all(k in score_of for k in ((a, c1), (b, c1), (a, c2), (b, c2))):
                continue
            d1 = score_of[(b, c1)] - score_of[(a, c1)]  # > 0: a better under c1
            d2 = score_of[(b, c2)] - score_of[(a, c2)]
            if d1 * d2 < 0 and min(abs(d1), abs(d2)) > FLIP_DEG:
                out.append({"level_1": a, "level_2": b, "under_1": c1, "under_2": c2,
                            "difference_1_deg": d1, "difference_2_deg": d2, "smaller_margin_deg": min(abs(d1), abs(d2))})
    return out


def _session_board_rows(s: SessionData, cell: list[dict[str, object]], rows: set[int] | None) -> list[dict[str, object]]:
    out = []
    for d in BOARDS:
        ts = [t for t in cell if t["distance_m"] == d and (rows is None or t["grid_pos"] in rows)]
        if ts:
            out.append({"session": s.folder.name, "subject": s.subject, "distance_m": d,
                        **{k: float(np.median([float(t[k]) for t in ts])) for k in  # type: ignore[arg-type]
                           ("combined_deg", "signed_h_deg", "signed_v_deg")}})
    return out


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    empty: list[str] = []
    for image_run in IMAGE_RUNS:
        for mapping in MAPPINGS:
            per_table: dict[str, list[dict[str, object]]] = {t: [] for t in TABLES}
            for s in sessions:
                cell = cell_targets(s, image_run, mapping)
                if isinstance(cell, str):
                    empty.append(f"{image_run} × {mapping}, {s.folder.name}: {cell}")
                    continue
                for table, keep in TABLES.items():
                    if table == "all targets" and mapping == "PCCR":
                        continue
                    srows = _session_board_rows(s, cell, keep)
                    per_table[table] += srows
                    rows += [{"level": "session", "table": table, "image_run": image_run, "mapping": mapping, **r}
                             for r in srows]
                if mapping in ("polynomial (pupil centre)", "PCCR"):
                    for poly in EXTRA_POLYS:
                        extra = cell_targets(s, image_run, mapping, poly)
                        if not isinstance(extra, str):
                            rows += [{"level": "session, " + poly, "table": "middle and bottom rows",
                                      "image_run": image_run, "mapping": mapping, **r}
                                     for r in _session_board_rows(s, extra, MAIN_ROWS)]
            for table, srows in per_table.items():
                for d in BOARDS:
                    rs = [r for r in srows if r["distance_m"] == d]
                    if rs:
                        rows.append({"level": "pooled", "table": table, "image_run": image_run, "mapping": mapping,
                                     "distance_m": d, **_pool(rs, ("combined_deg", "signed_h_deg", "signed_v_deg"))})
    flips: list[dict[str, object]] = []
    for table in TABLES:
        pooled = [r for r in rows if r["level"] == "pooled" and r["table"] == table]
        score_of = {}
        for i in IMAGE_RUNS:
            for m in MAPPINGS:
                vs = [float(r["combined_deg"]) for r in pooled if r["image_run"] == i and r["mapping"] == m]  # type: ignore[arg-type]
                if len(vs) == len(BOARDS):
                    score_of[(i, m)] = float(np.median(vs))
        flips += [{"level": "flip", "table": table, "factor": "image run", **f} for f in ranking_flips(score_of)]
        flips += [{"level": "flip", "table": table, "factor": "mapping", **f}
                  for f in ranking_flips({(m, i): v for (i, m), v in score_of.items()})]
    rows += flips
    top = sorted(flips, key=lambda f: -float(f["smaller_margin_deg"]))  # type: ignore[arg-type]
    about = (ABOUT + f"\n\n**Ranking flips (> 0.3° each way): {len(flips)}**, the largest first (all in results.csv):\n\n" +
             ("\n".join(f"- {f['table']}: {f['level_1']} vs {f['level_2']} flips between {f['under_1']} and "
                         f"{f['under_2']} (by {float(f['smaller_margin_deg']):.1f}°)" for f in top[:12]) or "none") +  # type: ignore[arg-type]
             ("\n\n**Empty cells.** " + "; ".join(empty) if empty else ""))
    return ExperimentResult(rows, figure(rows), about)


def figure(rows: list[dict[str, object]]) -> go.Figure:
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.18, subplot_titles=(
        "Middle and bottom rows (every cell, the main comparison)", "All 9 targets (no PCCR)"))
    for col, table in enumerate(("middle and bottom rows", "all targets"), start=1):
        pooled = [r for r in rows if r["level"] == "pooled" and r["table"] == table]
        maps = MAPPINGS if table == "middle and bottom rows" else [m for m in MAPPINGS if m != "PCCR"]
        z, text = [], []
        for i in IMAGE_RUNS:
            zr, tr = [], []
            for m in maps:
                rs = {float(r["distance_m"]): r for r in pooled if r["image_run"] == i and r["mapping"] == m}  # type: ignore[arg-type]
                if len(rs) == len(BOARDS):
                    vals = [float(rs[d]["combined_deg"]) for d in BOARDS]  # type: ignore[arg-type]
                    zr.append(float(np.median(vals)))
                    tr.append(" / ".join(f"{v:.1f}" for v in vals))
                else:
                    zr.append(np.nan)
                    tr.append("–")
            z.append(zr)
            text.append(tr)
        fig.add_trace(go.Heatmap(z=z, x=[m.replace(", ", "<br>").replace(" (", "<br>(") for m in maps],
                                 y=list(IMAGE_RUNS), text=text,
                                 texttemplate="%{text}", colorscale="RdYlGn_r", zmin=0, zmax=10,
                                 colorbar=dict(title="°", x=0.43 if col == 1 else 1.0), showscale=True), 1, col)
        fig.update_yaxes(autorange="reversed", row=1, col=col)
        fig.update_xaxes(tickangle=0, side="top", row=1, col=col)
    for ann in fig.layout.annotations:  # type: ignore[attr-defined]  # the panel titles above the column labels on top
        ann.update(y=1.16, font=dict(size=15))
    fig.update_layout(title="E9 · How the methods interact: combined error, 1 / 2 / 3 m (colour: median of the boards)",
                      width=1800, height=700, template="plotly_white", margin=dict(t=200, b=120))
    fig.add_annotation(text="<b>How to read:</b> each cell is one image run (row) with one mapping (column), each "
                            "calibrated once at 1 m (polynomials: leave one out on the 1 m board); the numbers are the "
                            "pooled median combined error per board (1 / 2 / 3 m).<br>Left: the middle and bottom rows "
                            "only, where glints exist, so PCCR can be compared; right: all 9 targets. Signed errors and "
                            "the ranking flips are in results.csv and about.md.",
                       xref="paper", yref="paper", x=0, y=-0.05, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** E9: whether the choices made one at a time (where to look for the pupil, which detector,
how pye3d's eyeball is handled, which mapping) interact: whether the best choice for one depends on another.

**How it is computed.** See the module docstring. Per session, board and cell: the median over the targets of the
combined error and the signed errors (horizontal + right, vertical + below); pooled: the median per person, then over
people. A ranking flip (decision 330): two levels of one factor whose order reverses between two levels of the other
factor, by more than 0.3° each way, compared on the median of the three boards.

**results.csv.** `level` session / pooled (per table, image run, mapping, board), `session, Hennessey` /
`session, 6-term` (the other polynomials where they fit), `flip`."""


EXPERIMENTS["E9"] = Experiment("E9", "Do the methods interact: does the best choice for one depend on another?", run)
