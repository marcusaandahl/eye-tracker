"""CAL: why is the calibration recording different? (issue #41, DECISIONS 236-240; findings F27)

    uv run experiment CAL [sessions...]

Kappa fitted on the dedicated calibration recording (the first fixation after the warm-up) leaves a
~2.5° upward offset; kappa from the same 1 m centre target fixated later does not. Six tests on the
existing data (decision 239), each judged by one criterion: a test "explains" the difference if, on
the calibration step, it brings kappa within 0.5° of the grid targets' kappa and removes at least half
of the offset, in at least 5 of 7 runs.

  0 pupil size: the pupil's size (the ellipse's long axis) at calibration vs later (pupil-size artefact)
  1 timing: kappa from 0.5 s windows within the calibration step
  2 settle time: kappa from the calibration step after 1 s and 2 s instead of 0.5 s
  3 the eye model: the same comparison with pye3d as is (no eyeball fixing after the warm-up)
  4 other single targets: kappa from each single grid target, error on all the others
  5 progressive recalibration: kappa updated with each target as it is fixated (running median),
    each target scored only with the targets before it
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.e8 import fit_parallax
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     default_settings, target_signed, track)
from et_core.gaze import SETTLE_S, Evaluation, EyeTrack, evaluate
from et_core.session import Segment, load_session

KAPPA_TOL_DEG = 0.5  # decision 239
WINDOWS = ((0.0, 0.5), (0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.0))
SETTLES = (0.5, 1.0, 2.0)


@dataclass
class Run:
    folder: str
    subject: str
    tr: EyeTrack
    segments: list[Segment]
    cal: Segment
    grid: list[Segment]  # the 27 grid targets in recording order

    @property
    def data(self) -> SessionData:
        return SessionData(self.tr.session.folder, self.subject, False, evaluate(self.tr), {}, self.segments)


def _run(s: SessionData) -> Run:
    session = load_session(s.folder)
    segs = list(session.segments)
    return Run(s.folder.name, s.subject, track(s.folder), segs, next(g for g in segs if g.is_calibration),
               [g for g in segs if g.tag_id is not None and not g.is_calibration])


def offset_c(data: SessionData, ev: Evaluation, steps: set[int] | None = None) -> float:
    """E8's constant vertical offset c (assume-1 m signed vertical error fitted over the boards), optionally
    over some target steps only."""
    signed = target_signed(data, ev, which="assume1m")
    by_board: dict[float, list[float]] = {}
    depth: dict[float, list[float]] = {}
    for r in ev.results:
        d = r["distance_m"]
        if r["tag_id"] is None or r["is_calibration"] or d is None or r["step"] not in signed:
            continue
        if steps is not None and r["step"] not in steps:
            continue
        by_board.setdefault(d, []).append(signed[r["step"]][1])
        if r["target_z"] is not None:
            depth.setdefault(d, []).append(float(r["target_z"]))
    ds = [d for d in by_board if d in depth]
    if len(ds) < 2:
        return float("nan")
    return fit_parallax([float(np.median(depth[d])) for d in ds], [float(np.median(by_board[d])) for d in ds]).c_deg


def combined(ev: Evaluation, steps: set[int] | None = None) -> float:
    vals = [float(r[KNOWN]) for r in ev.results if r["tag_id"] is not None and not r["is_calibration"]  # type: ignore[arg-type]
            and r[KNOWN] is not None and np.isfinite(float(r[KNOWN]))  # type: ignore[arg-type]
            and (steps is None or r["step"] in steps)]
    return float(np.median(vals)) if vals else float("nan")


def grid_kappa(run: Run) -> tuple[float, float]:
    """The reference: kappa from all grid targets (median per target, then over targets)."""
    ev = evaluate(run.tr, kappa_steps=[g.step for g in run.grid])
    return ev.kappa.horizontal_deg, ev.kappa.vertical_deg


def explains(rows: list[dict[str, object]], test: str, variant: str) -> dict[str, object]:
    """Decision 239 for one test variant: kappa within 0.5° of the grid's and half the offset removed, ≥ 5 of 7."""
    rs = [r for r in rows if r["test"] == test and r["variant"] == variant]
    ok = [abs(float(r["kappa_v_deg"]) - float(r["grid_kappa_v_deg"])) <= KAPPA_TOL_DEG  # type: ignore[arg-type]
          and abs(float(r["kappa_h_deg"]) - float(r["grid_kappa_h_deg"])) <= KAPPA_TOL_DEG  # type: ignore[arg-type]
          and float(r["offset_c_deg"]) > float(r["default_offset_c_deg"]) / 2 for r in rs]  # type: ignore[arg-type]
    need = 5 if len(rs) >= 7 else int(np.ceil(5 / 7 * len(rs)))
    return {"test": test, "variant": variant, "runs": len(rs), "runs_ok": sum(ok), "explains": sum(ok) >= need}


# ---- the tests: each returns rows for results.csv ----

def test0_pupil(run: Run) -> dict[str, object]:
    def size(segs: list[Segment]) -> float:
        vals = [f.eye.ellipse.major for f in run.tr.frames if f.eye is not None
                and any(g.start + SETTLE_S <= f.t < g.end for g in segs)]
        return float(np.median(vals)) if vals else float("nan")
    same = [g for g in run.grid if g.tag_id == run.cal.tag_id]
    default = evaluate(run.tr)
    later = evaluate(run.tr, kappa_steps=[same[0].step]) if same else default
    return {"test": "0 pupil", "variant": "size", "session": run.folder, "subject": run.subject,
            "pupil_cal_px": size([run.cal]), "pupil_same_target_later_px": size(same),
            **{f"pupil_{d:g}m_px": size([g for g in run.grid if g.distance_m == d]) for d in (1.0, 2.0, 3.0)},
            "kappa_v_shift_deg": later.kappa.vertical_deg - default.kappa.vertical_deg,
            "kappa_h_shift_deg": later.kappa.horizontal_deg - default.kappa.horizontal_deg}


def _cal_row(run: Run, test: str, variant: str, ev: Evaluation, ref: tuple[float, float], c0: float,
             data: SessionData) -> dict[str, object]:
    return {"test": test, "variant": variant, "session": run.folder, "subject": run.subject,
            "kappa_h_deg": ev.kappa.horizontal_deg, "kappa_v_deg": ev.kappa.vertical_deg,
            "grid_kappa_h_deg": ref[0], "grid_kappa_v_deg": ref[1], "offset_c_deg": offset_c(data, ev),
            "default_offset_c_deg": c0, "combined_deg": combined(ev), "frames": ev.cal_frames}


def tests_1_to_3(run: Run) -> list[dict[str, object]]:
    data, ref = run.data, grid_kappa(run)
    c0 = offset_c(data, data.evaluation)
    rows = [_cal_row(run, "default", "calibration step, after 0.5 s", data.evaluation, ref, c0, data)]
    for lo, hi in WINDOWS:  # 1: timing within the calibration step
        try:
            ev = evaluate(run.tr, kappa_window=(lo, hi))
        except SystemExit:
            continue
        rows.append(_cal_row(run, "1 timing", f"{lo:g}–{hi:g} s", ev, ref, c0, data))
    for settle in SETTLES[1:]:  # 2: longer settle time
        rows.append(_cal_row(run, "2 settle", f"after {settle:g} s", evaluate(run.tr, kappa_window=(settle, np.inf)),
                             ref, c0, data))
    # 3: the eye model: pye3d as is (no fixing after the warm-up); its own grid kappa as the reference
    as_is = track(run.tr.session.folder, replace(default_settings(run.tr.session.folder), fixed_eyeball=False))
    ev3 = evaluate(as_is)
    ref3 = evaluate(as_is, kappa_steps=[g.step for g in run.grid]).kappa
    rows.append(_cal_row(run, "3 eye model", "pye3d as is", ev3, (ref3.horizontal_deg, ref3.vertical_deg),
                         c0, replace(data, evaluation=ev3)))
    return rows


def test4_single_targets(run: Run) -> list[dict[str, object]]:
    data = run.data
    rows = []
    for g in [run.cal] + run.grid:
        try:
            ev = evaluate(run.tr, kappa_steps=[g.step])
        except SystemExit:  # its tag or pupil was never usable (e.g. tag 17 at the image edge)
            continue
        others = {x.step for x in run.grid if x.step != g.step}
        rows.append({"test": "4 single target", "variant": "calibration step" if g.is_calibration else
                     f"tag {g.tag_id}", "session": run.folder, "subject": run.subject, "tag_id": g.tag_id,
                     "grid_pos": g.grid_pos, "distance_m": g.distance_m, "is_calibration": g.is_calibration,
                     "kappa_h_deg": ev.kappa.horizontal_deg, "kappa_v_deg": ev.kappa.vertical_deg,
                     "combined_others_deg": combined(ev, others), "offset_c_others_deg": offset_c(data, ev, others)})
    return rows


def test5_progressive(run: Run) -> list[dict[str, object]]:
    """Kappa from the targets fixated so far (running median per target), each target scored with the
    targets before it only. Two starts: the calibration step, or nothing (the first grid target is then
    scored with the calibration step only, as today)."""
    rows = []
    order = [run.cal] + run.grid
    for start, label in ((0, "start: calibration step"), (1, "start: first grid target, no calibration step")):
        for k in range(1, len(order)):
            known = order[start:k] if k > start else order[:1]
            try:
                ev = evaluate(run.tr, kappa_steps=[g.step for g in known])
            except SystemExit:  # none of the known targets usable yet
                continue
            target = order[k]
            r = next(x for x in ev.results if x["step"] == target.step)
            if r[KNOWN] is None or not np.isfinite(float(r[KNOWN])):  # type: ignore[arg-type]
                continue
            rows.append({"test": "5 progressive", "variant": label, "session": run.folder, "subject": run.subject,
                         "k": k, "targets_known": len(known), "tag_id": target.tag_id,
                         "distance_m": target.distance_m, "error_deg": float(r[KNOWN])})  # type: ignore[arg-type]
    return rows


ABOUT = """**What it shows.** Six tests of why kappa from the dedicated calibration recording (the first fixation
after the warm-up) leaves a ~2.5° upward offset when kappa from the same target fixated later does not
(findings F27). The literature's best lead is the pupil-size artefact
(research/2026-12-02-progressive-recalibration.md).

**The criterion** (decision 239): a test explains the difference if, on the calibration step, it brings kappa
within 0.5° (both axes) of the kappa from all grid targets and removes at least half of the offset c, in at least
5 of 7 runs. Test 0 (pupil size) is a correlation, judged separately; tests 4 and 5 show alternatives.

**results.csv.** One row per test, variant and session (`test`, `variant`), plus `verdict` rows."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    runs = [_run(s) for s in sessions]
    rows: list[dict[str, object]] = []
    for r in runs:
        rows.append(test0_pupil(r))
        rows += tests_1_to_3(r)
        rows += test4_single_targets(r)
        rows += test5_progressive(r)
    verdicts = [explains(rows, t, v) for t, v in sorted({(str(r["test"]), str(r["variant"])) for r in rows
                                                          if str(r["test"])[0] in "123"})]
    rows += [{"level": "verdict", **v} for v in verdicts]
    return ExperimentResult(rows, figure(rows, verdicts), ABOUT + "\n\n**Verdicts.**\n" +
                            "\n".join(f"- {v['test']} · {v['variant']}: {v['runs_ok']} of {v['runs']} runs → "
                                      f"{'explains' if v['explains'] else 'does not explain'}" for v in verdicts))


def figure(rows: list[dict[str, object]], verdicts: list[dict[str, object]]) -> go.Figure:
    def ok(test: str, variant: str) -> str:
        v = next((x for x in verdicts if x["test"] == test and x["variant"] == variant), None)
        return "" if v is None else f" ({v['runs_ok']}/{v['runs']} ✓)"

    fig = make_subplots(rows=2, cols=3, horizontal_spacing=0.06, vertical_spacing=0.2,
                        column_widths=[0.28, 0.36, 0.36], subplot_titles=(
        "0. Pupil size: calibration step vs the same target later",
        "1–3. Kappa (vertical) from the calibration step, by test,<br>minus kappa from all grid targets",
        "1–3. Offset c by test (− = above); green: half of today's removed",
        "4. Kappa from one target: error on all the others",
        "4. …and the offset c on all the others",
        "5. Progressive: error of each new target,<br>kappa from the targets before it"))
    p0 = [r for r in rows if r["test"] == "0 pupil"]
    xs = [float(r["pupil_cal_px"]) - float(r["pupil_same_target_later_px"]) for r in p0]  # type: ignore[arg-type]
    ys = [float(r["kappa_v_shift_deg"]) for r in p0]  # type: ignore[arg-type]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=[str(r["session"])[11:17] for r in p0],
                             textposition="top center", marker=dict(size=11, color="#9467bd"),
                             name="a run"), 1, 1)
    fig.update_xaxes(title_text="pupil larger at calibration by (px)", row=1, col=1)
    fig.update_yaxes(title_text="kappa shift, later − calibration (°, vertical)", row=1, col=1)

    tested = [r for r in rows if r.get("level") != "verdict" and (str(r["test"])[0] in "123" or r["test"] == "default")]
    labels = list(dict.fromkeys(f"{r['test'][0] if r['test'] != 'default' else '·'} {r['variant']}"  # type: ignore[index]
                                for r in tested))
    for r in tested:
        lab = f"{r['test'][0] if r['test'] != 'default' else '·'} {r['variant']}"  # type: ignore[index]
        dv = float(r["kappa_v_deg"]) - float(r["grid_kappa_v_deg"])  # type: ignore[arg-type]
        fig.add_trace(go.Scatter(x=[dv], y=[lab], mode="markers", marker=dict(color="#1f77b4", size=8, opacity=0.6),
                                 showlegend=False, hovertext=str(r["session"])), 1, 2)
        fig.add_trace(go.Scatter(x=[float(r["offset_c_deg"])], y=[lab], mode="markers",  # type: ignore[arg-type]
                                 marker=dict(color="#d62728", size=8, opacity=0.6), showlegend=False,
                                 hovertext=str(r["session"])), 1, 3)
    tick = [lab + ok(lab.split(" ", 1)[0] + (" " + {"1": "timing", "2": "settle", "3": "eye model"}.get(lab[0], "")),
                     lab.split(" ", 1)[1]) if lab[0] in "123" else lab for lab in labels]
    fig.update_yaxes(categoryorder="array", categoryarray=labels[::-1], tickvals=labels, ticktext=tick, row=1, col=2)
    fig.update_yaxes(categoryorder="array", categoryarray=labels[::-1], showticklabels=False, row=1, col=3)
    fig.add_vrect(x0=-KAPPA_TOL_DEG, x1=KAPPA_TOL_DEG, fillcolor="#2ca02c", opacity=0.12, line_width=0,
                  row=1, col=2, exclude_empty_subplots=False)  # type: ignore[arg-type]
    c0 = float(np.median([float(r["default_offset_c_deg"]) for r in tested]))  # type: ignore[arg-type]
    fig.add_vline(x=c0 / 2, line=dict(color="#2ca02c", dash="dot"), row=1, col=3)  # type: ignore[arg-type]
    fig.add_vline(x=0, line=dict(color="#999", width=1), row=1, col=3)  # type: ignore[arg-type]
    fig.update_xaxes(title_text="kappa difference (°); green = within 0.5° (failed runs off the scale)",
                     range=[-6, 6], row=1, col=2)
    fig.update_xaxes(title_text="offset c (°), same rows as left (failed runs off the scale)", range=[-6, 3],
                     row=1, col=3)

    t4 = [r for r in rows if r["test"] == "4 single target"]
    colours = {None: "#d62728", 1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
    for key, col in (("combined_others_deg", 1), ("offset_c_others_deg", 2)):
        for d in (None, 1.0, 2.0, 3.0):
            pts = [r for r in t4 if (r["is_calibration"] and d is None) or (not r["is_calibration"] and r["distance_m"] == d)]
            fig.add_trace(go.Box(y=[r[key] for r in pts], name="calibration step" if d is None else f"{d:g} m targets",
                                 marker_color=colours[d], boxpoints="all", jitter=0.4, pointpos=0,
                                 showlegend=False), 2, col)
    fig.update_yaxes(title_text="median error on the others (°)", range=[0, 12], row=2, col=1)
    fig.update_yaxes(title_text="offset c on the others (°)", range=[-6, 4], row=2, col=2)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=2, col=2)  # type: ignore[arg-type]

    t5 = [r for r in rows if r["test"] == "5 progressive"]
    for variant, colour in (("start: calibration step", "#d62728"),
                            ("start: first grid target, no calibration step", "#1f77b4")):
        ks = sorted({int(r["k"]) for r in t5 if r["variant"] == variant})  # type: ignore[call-overload]
        med = [float(np.median([float(r["error_deg"]) for r in t5 if r["variant"] == variant and r["k"] == k]))  # type: ignore[arg-type]
               for k in ks]
        fig.add_trace(go.Scatter(x=ks, y=med, mode="lines+markers", line=dict(color=colour), name=variant), 2, 3)
    fig.update_xaxes(title_text="target number in the run (1–27)", row=2, col=3)
    fig.update_yaxes(title_text="error of that target (°), median of runs", rangemode="tozero", row=2, col=3)
    fig.update_layout(title="CAL · Why is the calibration recording different? (issue #41)", width=1900, height=1250,
                      template="plotly_white", margin=dict(t=170, b=170, l=90),
                      legend=dict(orientation="h", y=1.07, yanchor="bottom"))
    fig.add_annotation(text="<b>How to read:</b> 0: each dot a run; a pupil-size artefact predicts kappa shifts more "
                            "where the pupil changed more. 1–3: each row a test (✓ = runs meeting decision 239: kappa "
                            "within 0.5° of the grid targets' AND half of today's offset removed; explains if ≥ 5/7)."
                            "<br>4: kappa from a single target, judged on all the others; the red box is today's "
                            "calibration step. 5: kappa updated as each target is fixated; each target scored with the "
                            "targets before it only (the researcher's progressive recalibration).<br>"
                            "Axes are cut at a fixed range so the failed runs (13:35, 12:07) do not hide the rest; their "
                            "values are in results.csv.",
                       xref="paper", yref="paper", x=0, y=-0.08, yanchor="top", showarrow=False, align="left",
                       font=dict(size=12, color="#444"), xanchor="left")
    return fig


EXPERIMENTS["CAL"] = Experiment("CAL", "Why is the calibration recording different?", run)
