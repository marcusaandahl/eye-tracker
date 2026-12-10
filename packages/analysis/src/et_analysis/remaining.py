"""REMAIN: why ~3-3.5° remains on the final pipeline (issue #51, DECISIONS 399-407; findings F49).

    uv run experiment REMAIN [sessions...]

On the final pipeline (decision 399: pye3d computes its gaze on our steady, iris-based eyeball; the pupil's tilt
chosen towards the boards), per person:

  1 noise      per target, the frame-to-frame wobble of the signed gaze error during the hold (after settling), and
               how much of it survives into the target's median: 1.2533 × wobble / √frames (the standard error of a
               median); against the target's error. What does not survive is not noise.
  2 sessions   kappa and our eyeball per session, and their spread between sessions: errors fixed once per session.
  3 pattern    each board's mean signed error (its offset) removed, how much of what is left the grid position
               explains (1 − within-position / total sum of squares), the mean left per position, and the two
               people's position patterns correlated: a repeating pattern by gaze direction.
  4 rig sweep  Q322's rig changes (eye and scene camera tilt ±2.5/±5°, camera offset ±10 mm per axis) on the final
               pipeline, pooled per person.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, board_signed, default_settings, evaluate, signed_angles, track)
from et_core.gaze import SETTLE_S, Knobs

FINAL = {"pye3d_fit": "session", "pupil_from_iris": True, "pye3d_on_ours": "shape", "pye3d_cornea": "49mm",
         "pye3d_tilt": "boards"}  # decision 399
MEDIAN_SE = 1.2533  # the standard error of a median, in units of SD / √n (normal noise)
MIN_BOARD_TARGETS = 5  # a board with fewer measured targets gives no offset
SWEEP: list[tuple[str, Knobs]] = [("as measured", Knobs())]
for _v in (-5.0, -2.5, 2.5, 5.0):
    SWEEP.append((f"eye camera tilt {_v:+g}°", Knobs(eye_camera_tilt_error_deg=_v)))
for _v in (-5.0, -2.5, 2.5, 5.0):
    SWEEP.append((f"scene camera tilt {_v:+g}°", Knobs(scene_camera_tilt_error_deg=_v)))
for _i, _ax in enumerate("xyz"):
    for _v in (-10.0, 10.0):
        _o = [0.0, 0.0, 0.0]
        _o[_i] = _v
        SWEEP.append((f"camera offset {_ax} {_v:+g} mm", Knobs(scene_camera_offset_mm=(_o[0], _o[1], _o[2]))))


def noise_left(wobble_h: float, wobble_v: float, frames: int) -> float:
    """How much frame-to-frame wobble (SD, both axes) survives into the median of `frames` frames."""
    return MEDIAN_SE * float(np.hypot(wobble_h, wobble_v)) / float(np.sqrt(max(frames, 1)))


def position_pattern(rows: list[dict[str, object]]
                     ) -> tuple[float, dict[int, np.ndarray], list[tuple[float, float]]]:
    """Each board's (session × distance) mean signed error removed; the share of what is left that the grid position
    explains, the mean left per position, and the boards' offsets."""
    boards: dict[tuple[str, float], list[dict[str, object]]] = {}
    for r in rows:
        boards.setdefault((str(r["session"]), float(r["distance_m"])), []).append(r)  # type: ignore[arg-type]
    left: list[tuple[int, float, float]] = []
    offsets: list[tuple[float, float]] = []
    for b in boards.values():
        if len(b) < MIN_BOARD_TARGETS:
            continue
        mh = float(np.mean([float(r["signed_h_deg"]) for r in b]))  # type: ignore[arg-type]
        mv = float(np.mean([float(r["signed_v_deg"]) for r in b]))  # type: ignore[arg-type]
        offsets.append((mh, mv))
        left += [(int(r["grid_pos"]), float(r["signed_h_deg"]) - mh, float(r["signed_v_deg"]) - mv)  # type: ignore[arg-type]
                 for r in b]
    if not left:
        return float("nan"), {}, offsets
    a = np.array(left)
    means = {int(p): a[a[:, 0] == p][:, 1:].mean(axis=0) for p in np.unique(a[:, 0])}
    total = float(np.sum(a[:, 1:] ** 2))
    within = float(sum(np.sum((a[a[:, 0] == p][:, 1:] - m) ** 2) for p, m in means.items()))
    return (1.0 - within / total if total > 0 else float("nan")), means, offsets


def pattern_correlation(a: dict[int, np.ndarray], b: dict[int, np.ndarray]) -> float:
    """The correlation of two people's per-position patterns (both axes, the positions they share)."""
    common = sorted(set(a) & set(b))
    x = np.concatenate([a[p] for p in common])
    y = np.concatenate([b[p] for p in common])
    return float(np.corrcoef(x, y)[0, 1])


def _session(folder: Path, sweep: bool) -> dict[str, object]:
    """One session on the final pipeline: per-target rows, kappa, the eyeball, and the rig sweep."""
    s = SessionData.load(folder, Participants({}))
    tr = track(folder, replace(default_settings(folder), **FINAL))
    ev = evaluate(tr)
    seg = {g.step: g for g in s.segments}
    frames: dict[int, list] = {}
    for g in ev.gaze_rows:
        sg = seg.get(g["step"])
        if sg is not None and sg.tag_id is not None and not sg.is_calibration and g["t"] >= sg.start + SETTLE_S:
            frames.setdefault(g["step"], []).append(g)
    results = {r["step"]: r for r in ev.results}
    targets = []
    for step, rr in frames.items():
        r = results.get(step)
        if r is None or r[KNOWN] is None or not np.isfinite(float(r[KNOWN])):  # type: ignore[arg-type]
            continue
        p = np.array([[g["known_x"], g["known_y"], g["known_z"]] for g in rr])
        t = np.array([[g["target_x"], g["target_y"], g["target_z"]] for g in rr])
        h, v = signed_angles(p, t)
        wh, wv = float(np.std(h)), float(np.std(v))
        targets.append({"level": "target", "session": folder.name, "subject": s.subject,
                        "distance_m": seg[step].distance_m, "grid_pos": seg[step].grid_pos, "tag_id": seg[step].tag_id,
                        "frames": len(h), "error_deg": float(r[KNOWN]),  # type: ignore[arg-type]
                        "signed_h_deg": float(np.median(h)), "signed_v_deg": float(np.median(v)),
                        "wobble_h_deg": wh, "wobble_v_deg": wv, "noise_left_deg": noise_left(wh, wv, len(h))})
    eye = np.median([np.asarray(x.eye.eye_cam) for x in tr.frames if x.eye is not None and x.eye.warmed_up], axis=0)
    out: dict[str, object] = {"targets": targets, "session": {
        "level": "session", "session": folder.name, "subject": s.subject, "kappa_h_deg": ev.kappa.horizontal_deg,
        "kappa_v_deg": ev.kappa.vertical_deg, "eyeball_x_mm": float(eye[0]), "eyeball_y_mm": float(eye[1]),
        "eyeball_z_mm": float(eye[2]), "eyeball_distance_mm": float(np.linalg.norm(eye))}}
    if sweep:
        rows = []
        for label, k in SWEEP:
            e2 = evaluate(tr, k)
            data = replace(s, evaluation=e2)
            signed = board_signed(data, e2)
            for m in board_medians(data, ev=e2):
                h, v = signed.get(m.distance_m, (float("nan"), float("nan")))
                rows.append({"level": "rig sweep, session", "session": folder.name, "subject": s.subject,
                             "change": label, "distance_m": m.distance_m, "combined_deg": m.value,
                             "signed_h_deg": h, "signed_v_deg": v})
        out["sweep"] = rows
    return out


def run(sessions: list[SessionData], participants: Participants, sweep: bool = True, workers: int = 3
        ) -> ExperimentResult:
    folders = [s.folder for s in sessions]
    if workers > 1 and len(folders) > 1:
        with ProcessPoolExecutor(workers) as pool:  # a dead worker raises instead of hanging
            parts = list(pool.map(_session, folders, [sweep] * len(folders)))
    else:
        parts = [_session(f, sweep) for f in folders]
    rows: list[dict[str, object]] = []
    for p in parts:
        rows += p["targets"]  # type: ignore[operator]
        rows.append(p["session"])  # type: ignore[arg-type]
        rows += p.get("sweep", [])  # type: ignore[operator]
    patterns: dict[str, dict[int, np.ndarray]] = {}
    for subj in sorted({str(r["subject"]) for r in rows}):
        tg = [r for r in rows if r["level"] == "target" and r["subject"] == subj]
        se = [r for r in rows if r["level"] == "session" and r["subject"] == subj]
        share, means, offsets = position_pattern(tg)
        patterns[subj] = means
        e = np.array([[float(r[f"eyeball_{a}_mm"]) for a in "xyz"] for r in se])  # type: ignore[arg-type]
        kh = [float(r["kappa_h_deg"]) for r in se]  # type: ignore[arg-type]
        kv = [float(r["kappa_v_deg"]) for r in se]  # type: ignore[arg-type]
        f = lambda k: [float(r[k]) for r in tg]  # type: ignore[arg-type]  # noqa: E731
        rows.append({"level": "person", "subject": subj, "sessions": len(se), "targets": len(tg),
                     "error_deg": float(np.median(f("error_deg"))), "frames": float(np.median(f("frames"))),
                     "wobble_h_deg": float(np.median(f("wobble_h_deg"))),
                     "wobble_v_deg": float(np.median(f("wobble_v_deg"))),
                     "noise_left_deg": float(np.median(f("noise_left_deg"))),
                     "noise_left_p90_deg": float(np.percentile(f("noise_left_deg"), 90)),
                     "kappa_h_mean_deg": float(np.mean(kh)), "kappa_h_sd_deg": float(np.std(kh)),
                     "kappa_v_mean_deg": float(np.mean(kv)), "kappa_v_sd_deg": float(np.std(kv)),
                     "eyeball_sd_x_mm": float(e[:, 0].std()), "eyeball_sd_y_mm": float(e[:, 1].std()),
                     "eyeball_sd_z_mm": float(e[:, 2].std()), "eyeball_sd_mm": float(np.linalg.norm(e.std(axis=0))),
                     "eyeball_distance_mm": float(np.linalg.norm(e, axis=1).mean()),
                     "offset_h_mean_deg": float(np.mean([o[0] for o in offsets])) if offsets else float("nan"),
                     "offset_h_sd_deg": float(np.std([o[0] for o in offsets])) if offsets else float("nan"),
                     "offset_v_mean_deg": float(np.mean([o[1] for o in offsets])) if offsets else float("nan"),
                     "offset_v_sd_deg": float(np.std([o[1] for o in offsets])) if offsets else float("nan"),
                     "position_share": share})
        rows += [{"level": "position", "subject": subj, "grid_pos": p, "mean_h_deg": float(m[0]),
                  "mean_v_deg": float(m[1])} for p, m in sorted(means.items())]
        for label, _ in SWEEP if sweep else []:
            for d in (1.0, 2.0, 3.0):
                rs = [r for r in rows if r["level"] == "rig sweep, session" and r["subject"] == subj
                      and r["change"] == label and r["distance_m"] == d]
                if rs:
                    rows.append({"level": "rig sweep", "subject": subj, "change": label, "distance_m": d,
                                 **{k: float(np.median([float(r[k]) for r in rs]))  # type: ignore[arg-type]
                                    for k in ("combined_deg", "signed_h_deg", "signed_v_deg")}})
    subjects = sorted(patterns)
    for i, a in enumerate(subjects):
        for b in subjects[i + 1:]:
            if patterns[a] and patterns[b]:
                rows.append({"level": "people", "subject": f"{a} vs {b}",
                             "pattern_correlation": pattern_correlation(patterns[a], patterns[b])})
    return ExperimentResult(rows, figure(rows), ABOUT, {"noise": noise_figure(rows)})


INK, MUTED = "#1f2328", "#8c959f"


def figure(rows: list[dict[str, object]]) -> go.Figure:
    """Per person: the error left at each grid position once each board's offset is removed (arrows, 1° = 0.1 of
    the spacing between targets), as the target grid seen by the person."""
    people = [r for r in rows if r["level"] == "person"]
    cols = min(max(len(people), 1), 3)
    n_rows = max(1, -(-len(people) // cols))
    fig = make_subplots(n_rows, cols, horizontal_spacing=0.04, vertical_spacing=0.1, subplot_titles=[
        f"{p['subject']}: the grid position explains {100 * float(p['position_share']):.0f} % of what is left"  # type: ignore[arg-type]
        for p in people])
    for k, p in enumerate(people):
        row, col = k // cols + 1, k % cols + 1
        ax = "" if k == 0 else str(k + 1)
        means = {int(r["grid_pos"]): (float(r["mean_h_deg"]), float(r["mean_v_deg"]))  # type: ignore[arg-type]
                 for r in rows if r["level"] == "position" and r["subject"] == p["subject"]}
        xs = [pos % 3 for pos in range(9)]
        ys = [-(pos // 3) for pos in range(9)]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker={"size": 8, "color": MUTED},
                                 hovertext=[f"position {i}: h {means.get(i, (0, 0))[0]:+.1f}°, "
                                            f"v {means.get(i, (0, 0))[1]:+.1f}°" for i in range(9)],
                                 showlegend=False), row, col)
        for pos, (h, v) in means.items():
            x0, y0 = pos % 3, -(pos // 3)
            fig.add_annotation(x=x0 + 0.1 * h, y=y0 - 0.1 * v, ax=x0, ay=y0, xref=f"x{ax}", yref=f"y{ax}",
                               axref=f"x{ax}", ayref=f"y{ax}", showarrow=True, arrowhead=2, arrowwidth=2,
                               arrowcolor=INK, text="")
            fig.add_annotation(x=x0, y=y0 + 0.2, xref=f"x{ax}", yref=f"y{ax}", showarrow=False, xanchor="center",
                               text=f"{h:+.1f}, {v:+.1f}", font={"size": 10, "color": MUTED})
        fig.update_xaxes(range=[-0.6, 2.6], visible=False, row=row, col=col)
        fig.update_yaxes(range=[-2.6, 0.5], visible=False, scaleanchor=f"x{ax}", row=row, col=col)
    fig.update_layout(title=dict(text="What is left after each board's offset, by grid position (arrow: where the gaze "
                                      "lands, 1° = 0.1 target spacing; numbers: horizontal + right, vertical + below, in °)",
                                 x=0.02, font={"size": 15}),
                      width=1500, height=150 + 430 * n_rows, margin=dict(t=110, l=20, r=20, b=20),
                      plot_bgcolor="white", paper_bgcolor="white", font={"color": INK})
    return fig


def noise_figure(rows: list[dict[str, object]]) -> go.Figure:
    """Per person, per target: the error against the noise left in its median."""
    targets = [r for r in rows if r["level"] == "target"]
    people = sorted({str(r["subject"]) for r in targets})
    fig = go.Figure()
    for i, subj in enumerate(people):
        tg = [r for r in targets if r["subject"] == subj]
        for j, (key, name) in enumerate((("error_deg", "target error"), ("noise_left_deg", "noise left in the median"))):
            vals = [float(r[key]) for r in tg]  # type: ignore[arg-type]
            fig.add_trace(go.Box(y=vals, x=[f"{subj}"] * len(vals), name=name, legendgroup=name, showlegend=i == 0,
                                 marker={"color": INK if j == 0 else MUTED}, boxpoints=False))
    fig.update_layout(boxmode="group", title="Per target: the error, and the frame noise left in its median",
                      yaxis_title="degrees", yaxis_range=[0, 10], width=900, height=500, plot_bgcolor="white",
                      paper_bgcolor="white", font={"color": INK})
    return fig


ABOUT = """**What it shows.** Why ~3-3.5° remains on the final pipeline (decision 399), per person (findings F49).

**1 Noise.** Per target, after the 0.5 s settle: the frame-to-frame SD of the signed gaze error (horizontal,
vertical) and the noise that survives into the target's median, 1.2533 × √(SDh² + SDv²) / √frames (the standard
error of a median). If the per-target error is much larger, the error is not noise. Rows `level = target`,
summary `level = person` (`noise_left_deg`, `error_deg`).

**2 Per session.** Kappa and our eyeball (median eye-camera position) per session (`level = session`) and their
spread (`kappa_*_sd_deg`, `eyeball_sd_*_mm`): errors set once per session and frozen into every target.

**3 Pattern by grid position.** Each board's (session × distance) mean signed error, its offset, is removed;
`position_share` = 1 − within-position / total sum of squares of what is left: how much the grid position explains.
`level = position`: the mean left per position. `level = people`: the two people's position patterns correlated
(18 numbers each: h and v at 9 positions). A shared shape points at the model, a different strength at the person.

**4 Rig sweep.** Q322's changes on the final pipeline (`level = rig sweep`, per person, median over sessions).

**figure.png**: the pattern per person; **noise.png**: per-target error vs noise left."""

EXPERIMENTS["REMAIN"] = Experiment("REMAIN", "Why does ~3-3.5° remain on the final pipeline?", run)
