"""E2: one component at a time (issue #22, PRD 06, DECISIONS 194-197).

    uv run experiment E2 [sessions...]

For each switch (one part of the pipeline turned off or swapped, docs/components.md §6) and each
board: the change in median error vs the default pipeline, signed (+ = worse), at known
depth. Per session, then the median per person, then pooled (each person once). Also the
change in kappa (one part can hide another's error in it) and in failures (targets > 10°).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import plotly.graph_objects as go

from et_analysis.e1 import failures
from et_analysis.experiments import (EXPERIMENTS, KNOWN, BoardMedian, Experiment, ExperimentResult, Participants,
                                     SessionData, board_signed, default_settings, per_person, pooled, target_faults,
                                     track)
from et_core.gaze import GazeSettings, evaluate
from et_core.session import image_stage_done

BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
X_MAX_DEG = 15.0  # the plot's half-width; changes beyond it are drawn at the edge (▶ / ◀) with their value


@dataclass(frozen=True)
class Switch:
    name: str
    field: str  # the GazeSettings field it flips
    what: str  # what turning it off means

    def apply(self, s: GazeSettings) -> GazeSettings:
        return replace(s, **{self.field: not getattr(s, self.field)})


SWITCHES: tuple[Switch, ...] = (
    Switch("refraction", "refraction", "pye3d without the cornea's bending of light (Świrski's model)"),
    Switch("undistortion", "undistort", "lens distortion left in both cameras' images"),
    Switch("lens centre", "lens_centre_correction", "lens centre assumed at the image's middle pixel"),
    Switch("square pixels", "square_pixel_correction", "fx and fy treated as equal"),
    Switch("crop", "eye_crop", "EllSeg on the whole eye image, halved, not a crop at full resolution"),
    Switch("pupil check: darker", "check_darker", "pupils not darker than their surroundings kept"),
    Switch("pupil check: size", "check_size", "pupils more than half the iris's width kept"),
    Switch("fixed eyeball", "fixed_eyeball", "pye3d's eyeball keeps being re-fitted (no fixing after the warm-up)"),
)

ABOUT = """**What it shows.** For each part of the pipeline turned off or swapped on its own (a *switch*):
how much the median error at known depth changes compared with the default pipeline, per board.
Positive = worse without that part, negative = better.

**How it is computed.** Per session and board: the switched run's median error minus the default's
(medians of the board's grid targets). Then the median of a person's sessions, then the median over
people (each person once). The change in kappa (horizontal, vertical) and in failures (targets > 10°)
is computed the same way: a part can look harmless because the kappa fit at 1 m absorbs its error.

**results.csv.** One row per switch × board × level (session / person / pooled): change in median
error, change in kappa, change in failures."""


Changes = tuple[list[BoardMedian], dict[float, int], tuple[float, float], dict[float, tuple[float, float]]]


def _changes(s: SessionData, switch: Switch) -> Changes | None:
    """Per board: (switched − default) median error and failures; the kappa change. None when the
    switched run's image stage does not exist for this session."""
    base_settings = default_settings(s.folder)
    settings = switch.apply(base_settings)
    if not image_stage_done(s.folder / "processed" / settings.image_run):
        return None
    ev = evaluate(track(s.folder, settings))
    faults = s.target_faults | target_faults(ev)

    def per_board(e) -> dict[float, list[float]]:
        out: dict[float, list[float]] = {}
        for r in e.results:
            v, d = r[KNOWN], r["distance_m"]
            if r["tag_id"] is None or r["is_calibration"] or r["tag_id"] in faults or v is None or d is None:
                continue
            if np.isfinite(v):
                out.setdefault(d, []).append(v)
        return out

    base, new = per_board(s.evaluation), per_board(ev)
    boards = [BoardMedian(s.subject, s.folder.name, d, float(np.median(new[d]) - np.median(base[d])))
              for d in sorted(base) if d in new]
    fails = {d: failures(new[d]) - failures(base[d]) for d in sorted(base) if d in new}
    k = (ev.kappa.horizontal_deg - s.evaluation.kappa.horizontal_deg,
         ev.kappa.vertical_deg - s.evaluation.kappa.vertical_deg)
    before, after = board_signed(s), board_signed(s, ev)  # signed horizontal, vertical (DECISION 222)
    signed = {d: (after[d][0] - before[d][0], after[d][1] - before[d][1]) for d in before if d in after}
    return boards, fails, k, signed


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    rows: list[dict[str, object]] = []
    skipped: dict[str, list[str]] = {}
    for sw in SWITCHES:
        changes, fails, kappas, signs = [], {}, {}, {}
        for s in sessions:
            c = _changes(s, sw)
            if c is None:
                skipped.setdefault(sw.name, []).append(s.folder.name)
                continue
            boards, f, k, sg = c
            changes += boards
            kappas[s.folder.name] = k
            for m in boards:
                fails[(m.session, m.distance_m)] = f[m.distance_m]
                signs[(m.session, m.distance_m)] = sg.get(m.distance_m, (float("nan"), float("nan")))
                rows.append({"switch": sw.name, "level": "session", "subject": m.subject, "session": m.session,
                             "distance_m": m.distance_m, "change_deg": m.value, "failures_change": f[m.distance_m],
                             "kappa_change_h_deg": k[0], "kappa_change_v_deg": k[1],
                             "signed_h_change_deg": signs[(m.session, m.distance_m)][0],
                             "signed_v_change_deg": signs[(m.session, m.distance_m)][1]})

        def signed_median(d: float, axis: int, subjects: set[str] | None) -> float:
            per: dict[str, list[float]] = {}
            for m in changes:
                if m.distance_m == d and (subjects is None or m.subject in subjects):
                    per.setdefault(m.subject, []).append(signs[(m.session, d)][axis])
            return float(np.median([np.median(v) for v in per.values()])) if per else float("nan")
        if not changes:
            continue

        def kappa_median(subjects: set[str] | None, axis: int) -> float:
            per = {}
            for m in changes:
                if subjects is None or m.subject in subjects:
                    per.setdefault(m.subject, set()).add(m.session)
            return float(np.median([np.median([kappas[x][axis] for x in ss]) for ss in per.values()]))

        for (subject, d), v in per_person(changes).items():
            mine = [m for m in changes if m.subject == subject and m.distance_m == d]
            rows.append({"switch": sw.name, "level": "person", "subject": subject, "session": "", "distance_m": d,
                         "change_deg": v, "failures_change": sum(fails[(m.session, d)] for m in mine),
                         "kappa_change_h_deg": kappa_median({subject}, 0),
                         "kappa_change_v_deg": kappa_median({subject}, 1),
                         "signed_h_change_deg": signed_median(d, 0, {subject}),
                         "signed_v_change_deg": signed_median(d, 1, {subject})})
        for d, v in pooled(changes).items():
            rows.append({"switch": sw.name, "level": "pooled", "subject": "", "session": "", "distance_m": d,
                         "change_deg": v, "failures_change": sum(fails[(m.session, d)] for m in changes
                                                                 if m.distance_m == d),
                         "kappa_change_h_deg": kappa_median(None, 0), "kappa_change_v_deg": kappa_median(None, 1),
                         "signed_h_change_deg": signed_median(d, 0, None),
                         "signed_v_change_deg": signed_median(d, 1, None)})

    about = ABOUT + "\n\n**The switches.**\n" + "\n".join(f"- *{s.name}*: {s.what}." for s in SWITCHES)
    if skipped:
        about += "\n\n**Skipped** (the switched image stage does not exist; run `uv run process-all` with it):\n"
        about += "\n".join(f"- {name}: {len(v)} session(s)" for name, v in skipped.items())
    return ExperimentResult(rows, _figure(rows), about)


def _figure(rows: list[dict[str, object]]) -> go.Figure:
    pooled_rows = [r for r in rows if r["level"] == "pooled"]
    names = list(dict.fromkeys(str(r["switch"]) for r in pooled_rows))
    worst = {n: max(abs(float(r["change_deg"])) for r in pooled_rows if r["switch"] == n) for n in names}  # type: ignore[arg-type]
    order = sorted(names, key=lambda n: worst[n])  # most important at the top

    def label(n: str) -> str:
        r = next(r for r in pooled_rows if r["switch"] == n)
        rs = [x for x in pooled_rows if x["switch"] == n]
        dh = float(np.nanmedian([float(x["signed_h_change_deg"]) for x in rs]))  # type: ignore[arg-type]
        dv = float(np.nanmedian([float(x["signed_v_change_deg"]) for x in rs]))  # type: ignore[arg-type]
        return (f"<b>{n}</b>  Δκ {float(r['kappa_change_h_deg']):+.1f}°, {float(r['kappa_change_v_deg']):+.1f}°"  # type: ignore[arg-type]
                f"<br>lean: right {dh:+.1f}°, down {dv:+.1f}°")

    labels = {n: label(n) for n in order}
    fig = go.Figure()
    def clipped(xs: list[float]) -> tuple[list[float], list[str], list[str]]:
        """x on the plot, the marker symbol, and a value label for points off the scale."""
        out, sym, txt = [], [], []
        for x in xs:
            if abs(x) > X_MAX_DEG:
                out.append(np.sign(x) * X_MAX_DEG * 0.97)
                sym.append("triangle-right" if x > 0 else "triangle-left")
                txt.append(f"{x:+.0f}°")
            else:
                out.append(x)
                sym.append("")
                txt.append("")
        return out, sym, txt

    for d, colour in BOARD_COLOURS.items():
        sess = [r for r in rows if r["level"] == "session" and r["distance_m"] == d and r["switch"] in labels]
        xs, sym, _ = clipped([float(r["change_deg"]) for r in sess])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=xs, y=[labels[str(r["switch"])] for r in sess], mode="markers",
                                 marker=dict(color=colour, size=7, opacity=0.35, symbol=[s or "circle" for s in sym]),
                                 name=f"{d:g} m, each session", legendgroup=f"{d}", showlegend=False))
        pts = [r for r in pooled_rows if r["distance_m"] == d]
        xs, sym, txt = clipped([float(r["change_deg"]) for r in pts])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=xs, y=[labels[str(r["switch"])] for r in pts], mode="markers+text", text=txt,
                                 textposition={1.0: "top left", 2.0: "middle left", 3.0: "bottom left"}.get(d, "top left"),
                                 textfont=dict(color=colour, size=13),
                                 marker=dict(color=colour, size=13, symbol=[s or "diamond" for s in sym],
                                             line=dict(color="black", width=1)),
                                 name=f"{d:g} m (pooled)", legendgroup=f"{d}"))
    fig.add_vline(x=0, line=dict(color="black", width=1))
    fig.update_xaxes(title_text="change in median error at known depth when the part is turned off (°)  "
                                "·  + = worse without it", zeroline=False, range=[-X_MAX_DEG, X_MAX_DEG])
    fig.update_yaxes(categoryorder="array", categoryarray=[labels[n] for n in order])
    fig.update_layout(title="E2 · One component at a time: what each part of the pipeline is worth",
                      width=1300, height=300 + 60 * len(order), template="plotly_white", margin=dict(l=380, t=140, b=260),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom"))
    fig.add_annotation(text="<b>How to read:</b> each row turns one part of the pipeline off. Right of the black line = "
                            "the error gets worse without it, so the part helps; left = better without it.<br>"
                            "Diamonds: pooled over people (each once); faint dots: each session.<br>"
                            "Δκ: how far kappa moves (horizontal, vertical); a part can look harmless because "
                            "the kappa fit at 1 m absorbs its error.<br>"
                            "Lean: how the gaze's average position moves (signed, median over boards): + right, + down."
                            "<br>"
                            f"▶ / ◀ = beyond ±{X_MAX_DEG:g}° (value shown).",
                       xref="paper", yref="paper", x=-0.42, y=-0.15, yanchor="top", align="left", showarrow=False, font=dict(size=11, color="#555"),
                       xanchor="left")
    return fig


EXPERIMENTS["E2"] = Experiment("E2", "How much does each part of the pipeline contribute to the error?", run)
