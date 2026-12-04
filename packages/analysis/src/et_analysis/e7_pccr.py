"""E7 (a)-(d) with PCCR, the glint → pupil vector, as the polynomial's input (issue #36, PRD 08, DECISIONS 163,
288-289, 297-302).

    uv run process-all --also-crop-glint     (the glint image run, once)
    uv run experiment E7a-pccr | E7b-pccr | E7c-pccr | E7d-pccr

PCCR is the image-only polynomial that should cope with the eye moving in the image (decision 289). Every part runs
twice on the same frames (those with a good pupil and a usable glint cluster, decision 297): PCCR, and the pupil-centre
polynomial on exactly those frames ("pupil, glint frames"), so the comparison is fair; E7's own results and geometry
stay as references. figure.png shows PCCR, the extra figure the pupil centre on the same frames.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from et_analysis import e7, e7b, e7d, pccr
from et_analysis.experiments import (EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData,
                                     default_settings)
from et_core.mapping import MAIN, POLYNOMIALS

PCCR, SAME = "pccr", "pupil, glint frames"
INPUTS = (PCCR, SAME)

NOTE = """**Inputs.** Every part runs twice on the same frames (a good pupil and a usable glint cluster): `pccr` (pupil
centre minus the cluster's centre) and `pupil, glint frames` (the pupil centre alone). A pair of glints is resolved
against the last full square within 1 s or dropped (decision 298); a target needs ≥ 5 usable frames (decision 299).
`glints` rows: per session the shares of full squares, resolved pairs, top-row defaults (decision 303) and dropped
pairs, and the targets kept per board. The top row never has glints (F34): PCCR fits and scores the middle and bottom
rows only, the comparisons the same targets (decision 304). figure.png: PCCR; the extra figure: the pupil centre on the same frames. Geometry and E7's own pupil-centre
results are the references."""


def glint_rows(folders: list[Path]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for f in folders:
        st = replace(default_settings(Path(f)), glint_crop=True)
        g = pccr.load(Path(f) / "processed" / st.image_run)
        sh = pccr.shares(g, pccr.resolve(g))
        _, kept = e7.inputs_for(Path(f), PCCR)
        per_board = {d: sum(1 for t in kept if t.distance_m == d and not t.is_calibration) for d in e7.BOARDS}
        rows.append({"level": "glints", "session": Path(f).name, **sh,
                     **{f"targets_kept_{d:g}m": n for d, n in per_board.items()}})
    return rows


def _tag(rows: list[dict[str, object]], inputs: str) -> list[dict[str, object]]:
    return [{**r, "input": inputs} for r in rows]


def run_a(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    out, summaries = [], {}
    for inp in INPUTS:
        picks = e7.all_picks(folders, inputs=inp)
        summaries[inp] = e7.summarise(picks)
        out += _tag([{"level": "pick", **r} for r in picks] + summaries[inp], inp)
    default = e7.default_geometry(folders)
    out += [{"level": "default", **r} for r in default] + glint_rows(folders)
    fig = e7.figure_a(summaries[PCCR], default).update_layout(title="E7a-pccr · PCCR vs geometry, same board")
    same = e7.figure_a(summaries[SAME], default).update_layout(
        title="E7a-pccr · the pupil centre on the same (glint) frames, same board")
    for f in (fig, same):  # the targets kept: no glints on the top row (decision 304)
        f.add_annotation(text="<b>With glints a board keeps at most 6 targets</b> (no glints on the top row): N = 5 is "
                              "leave one out, N = 6 is scored on its own targets; the grey N = 9 band does not apply.",
                         xref="paper", yref="paper", x=0, y=-0.12, yanchor="top", xanchor="left", showarrow=False,
                         font=dict(size=13, color="#b00"))
        f.update_layout(margin=dict(t=230, b=200))
    return ExperimentResult(out, fig, e7.ABOUT_A + "\n\n" + NOTE, extra_figures={"figure_pupil_same_frames": same})


def run_b(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    out, lobo, n = [], {}, {}
    for inp in INPUTS:
        lb = e7b.leave_one_board_out(folders, inputs=inp)
        pk = e7b.per_board_n(folders, inputs=inp)
        lobo[inp], n[inp] = e7b.summarise_lobo(lb), e7b.summarise(pk)
        out += _tag([{"level": "lobo", **r} for r in lb] + lobo[inp] + [{"level": "pick", **r} for r in pk] + n[inp], inp)
    out += glint_rows(folders)
    t = "E7b-pccr · {} ({})"
    return ExperimentResult(out, e7b.figure_lobo(lobo[PCCR]).update_layout(title=t.format("leave one board out", "PCCR")),
                            e7b.ABOUT + "\n\n" + NOTE, extra_figures={
                                "figure_n": e7b.figure_n(n[PCCR]).update_layout(title=t.format("n per board", "PCCR")),
                                "figure_pupil_same_frames": e7b.figure_lobo(lobo[SAME]).update_layout(
                                    title=t.format("leave one board out", "pupil centre, same frames")),
                                "figure_n_pupil_same_frames": e7b.figure_n(n[SAME]).update_layout(
                                    title=t.format("n per board", "pupil centre, same frames"))})


def verdict(summary: dict[str, list[dict[str, object]]], method: str = MAIN) -> dict[str, object]:
    """Decision 302: PCCR's pooled gap (measured − own − parallax, median |gap| over fits and boards) under half the
    pupil centre's on the same frames, in signed horizontal AND signed vertical error."""
    def gaps(inp: str) -> tuple[float, float, float]:
        rs = [r for r in summary[inp] if r["method"] == method]
        return (float(np.nanmedian([abs(float(r["gap_h"])) for r in rs])),  # type: ignore[arg-type]
                float(np.nanmedian([abs(float(r["gap_v"])) for r in rs])),  # type: ignore[arg-type]
                float(np.nanmedian([float(r["measured"]) for r in rs])))  # type: ignore[arg-type]
    rs = [r for r in summary[PCCR] if r["method"] == method]
    if not [r for r in rs if np.isfinite(float(r["gap_h"]))]:  # type: ignore[arg-type]
        fitted = [float(r["measured"]) for r in rs if np.isfinite(float(r["measured"]))]  # type: ignore[arg-type]
        same = [float(r["measured"]) for r in summary[SAME] if r["method"] == method  # type: ignore[arg-type]
                and np.isfinite(float(r["measured"]))]  # type: ignore[arg-type]
        note = (f"fitted, but its own error (leave one out) needs one target more than the ≤ 6 kept, so no gap; "
                f"combined {np.median(fitted):.1f}° vs {np.median(same):.1f}°" if fitted and same else
                "not fittable: too few targets (no glints on the top row, decision 304)")
        return {"method": method, "note": note, "closes": False}
    (ph, pv, pc), (sh, sv, sc) = gaps(PCCR), gaps(SAME)
    return {"method": method, "pccr_gap_h": ph, "pccr_gap_v": pv, "pccr_combined": pc, "pupil_gap_h": sh,
            "pupil_gap_v": sv, "pupil_combined": sc, "closes_h": ph < sh / 2, "closes_v": pv < sv / 2,
            "closes": bool(ph < sh / 2 and pv < sv / 2)}


def run_c(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    out, summary, per = [], {}, {}
    for inp in INPUTS:
        per[inp] = e7.wrong_distance(folders, inputs=inp)
        summary[inp] = e7.summarise_c(per[inp])
        out += _tag([{"level": "session", **r} for r in per[inp]] + summary[inp], inp)
    verdicts = [verdict(summary, m) for m in POLYNOMIALS]
    out += [{"level": "verdict", **v} for v in verdicts] + glint_rows(folders)
    lines = [f"{v['method']}: " + (str(v["note"]) if "note" in v else
             f"gap horizontal {v['pccr_gap_h']:.2f}° vs {v['pupil_gap_h']:.2f}°, vertical {v['pccr_gap_v']:.2f}° vs "
             f"{v['pupil_gap_v']:.2f}°, combined {v['pccr_combined']:.1f}° vs {v['pupil_combined']:.1f}° → "
             f"{'closed' if v['closes'] else 'not closed'}") for v in verdicts]
    about = (e7.ABOUT_C + "\n\n" + NOTE + "\n\n**Does PCCR close the re-seating gap?** (decision 302; PCCR vs the "
             "pupil centre on the same frames)\n\n" + "\n".join(f"- {line}" for line in lines))
    fig = e7.figure_c(summary[PCCR], per[PCCR]).update_layout(title="E7c-pccr · PCCR fitted at one distance, tested at the others")
    same = e7.figure_c(summary[SAME], per[SAME]).update_layout(
        title="E7c-pccr · the pupil centre on the same (glint) frames, fitted at one distance")
    return ExperimentResult(out, fig, about, extra_figures={"figure_pupil_same_frames": same})


def run_d(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    out: list[dict[str, object]] = []
    targets: dict[str, list[dict[str, object]]] = {}
    for inp in INPUTS:
        targets[inp] = []
        boards = []
        for s in sessions:
            for method in e7d.REAL_METHODS:
                for fit_m in e7.FIT_DISTANCES:
                    vs = e7d.vectors(s.folder, method, fit_m, inputs=inp)
                    targets[inp] += vs
                    boards += e7d.board_summary(vs)
        out += _tag([{"level": "target", **r} for r in targets[inp]] + [{"level": "board", **r} for r in boards], inp)
        for method in e7d.REAL_METHODS:
            for fit_m in e7.FIT_DISTANCES:
                for b in e7.BOARDS:
                    rs = [r for r in boards if r["method"] == method and r["fit_m"] == fit_m and r["board_m"] == b]
                    if rs:
                        out.append({"level": "pooled", "input": inp, "method": method, "fit_m": fit_m, "board_m": b,
                                    **e7._pool(rs, e7d.BOARD_KEYS)})
    out += glint_rows([s.folder for s in sessions])
    fig = e7d.figure_vectors(targets[PCCR], [], real_only=True).update_layout(title="E7d-pccr · PCCR error vectors and epipolar lines (real)")
    same = e7d.figure_vectors(targets[SAME], [], real_only=True).update_layout(
        title="E7d-pccr · the pupil centre on the same (glint) frames: error vectors and epipolar lines (real)")
    return ExperimentResult(out, fig, e7d.ABOUT + "\n\n" + NOTE + "\n\nReal sessions only (the simulator has no glints).",
                            extra_figures={"figure_pupil_same_frames": same})


for name, fn, q in (("E7a-pccr", run_a, "Same distance: PCCR vs geometry, and vs the pupil centre on the same frames"),
                    ("E7b-pccr", run_b, "Distance as an input, with PCCR"),
                    ("E7c-pccr", run_c, "Wrong distance: does PCCR close the re-seating gap?"),
                    ("E7d-pccr", run_d, "Mardanbegi & Hansen's predictions with PCCR")):
    EXPERIMENTS[name] = Experiment(name, q, fn)
