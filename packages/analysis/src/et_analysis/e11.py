"""E11: all errors together, simulated people vs real people (issue #28, PRD 09, DECISIONS 217-220, 222).

    uv run experiment E11 [sessions...]

~200 simulated people of today's rig. Each has their own true eye (eyeball and kappa drawn around
S01's measured values with the spread SIZES found) and every error at once: fixed errors drawn
from N(0, realistic size) (random sign), random errors at their realistic size, all from the
person's own seed. Each is one simulated session processed like a real one. Compared with the real
sessions: the error per board (combined, signed horizontal, signed vertical) as a distribution with
the real values on it, the real median's percentile, the share explained, and the factor k by which
every size must grow for the simulated median to meet the real one.
"""

from __future__ import annotations

import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis import sizes as sizes_mod
from et_analysis.experiments import (EXPERIMENTS, KNOWN, Experiment, ExperimentResult, Participants, SessionData,
                                     board_medians, board_signed, pooled)
from et_core.gaze import GazeSettings, Knobs, evaluate, track_eye
from et_core.rig_geometry import RigGeometry
from et_core.session import load_session
from et_sim.simulator import S01_EYE_MM, S01_KAPPA_DEG, simulate_current_rig

BOARDS = (1.0, 2.0, 3.0)
BOARD_COLOURS = {1.0: "#1f77b4", 2.0: "#ff7f0e", 3.0: "#2ca02c"}
Y_MAX_DEG, SIGNED_LIM_DEG = 12.0, 8.0  # panel ranges; real sessions beyond them are drawn at the edge as ▲ / ▼


def _clip(ys: list[float], lo: float, hi: float) -> tuple[list[float], list[str]]:
    return ([min(max(y, lo * 0.97 if lo else lo), hi * 0.97) for y in ys],
            ["triangle-up" if y > hi else "triangle-down" if y < lo else "x" for y in ys])
N_PEOPLE = 200
K_PEOPLE = 40  # people per k for the scaling
KS = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0)
WORKERS = 4
# the SIZES rows E11 draws from
SIZE_KEYS = ("eyeball x", "eyeball y", "eyeball z", "kappa horizontal", "kappa vertical", "scene camera position",
             "scene camera tilt", "target depth", "ellipse centre", "ellipse axes", "ellipse angle")


@dataclass
class Person:
    seed: int
    draws: dict[str, float]  # every drawn error, for the record
    combined: dict[float, float] = field(default_factory=dict)  # board -> median error at known depth
    signed: dict[float, tuple[float, float]] = field(default_factory=dict)  # board -> (horizontal, vertical)
    failed: str = ""  # why pye3d could not fit this person (counted as a failure, DECISION 227); "" = fine


def _one(args: tuple[Path, dict[str, float], int, float]) -> Person:
    """One simulated person: their eye, all errors drawn from their seed, processed like a real session."""
    root, sizes, seed, k = args
    rng = np.random.default_rng(seed)
    sd = {name: k * sizes.get(name, 0.0) for name in SIZE_KEYS}
    # the true eye moves little in a chin rest: the eyeball's left/right spread in every direction; pye3d's much
    # larger depth scatter is drawn below as its error, not here (DECISION 226)
    true_eye = tuple(float(x) for x in np.add(S01_EYE_MM, rng.normal(0, [sizes.get("eyeball x", 0.0)] * 3)))
    true_kappa = tuple(float(x) for x in np.add(S01_KAPPA_DEG, rng.normal(0, [sizes.get("kappa horizontal", 0.0),
                                                                               sizes.get("kappa vertical", 0.0)])))
    draws = {"eyeball x": float(rng.normal(0, sd["eyeball x"])), "eyeball y": float(rng.normal(0, sd["eyeball y"])),
             "eyeball z": float(rng.normal(0, sd["eyeball z"])),
             "kappa horizontal": float(rng.normal(0, sd["kappa horizontal"])),
             "kappa vertical": float(rng.normal(0, sd["kappa vertical"])),
             "scene camera height": float(rng.normal(0, sd["scene camera position"])),
             "scene camera tilt": float(rng.normal(0, sd["scene camera tilt"])),
             "target offset": float(rng.normal(0, sd["target depth"])),
             "target depth noise": sd["target depth"], "ellipse centre": sd["ellipse centre"],
             "ellipse axes": sd["ellipse axes"], "ellipse angle": sd["ellipse angle"],
             "true eye x": true_eye[0], "true eye y": true_eye[1], "true eye z": true_eye[2],
             "true kappa h": true_kappa[0], "true kappa v": true_kappa[1]}
    folder = simulate_current_rig(Path(root) / f"2026-01-01_{seed:06d}_SIM{seed}_full",
                                  eye_centre_mm=true_eye, kappa_deg=true_kappa, seed=seed, subject=f"SIM{seed}")
    session = load_session(folder)
    geo = RigGeometry.from_rig(session.require_rig())
    settings = GazeSettings(refraction=False, seed=seed,
                            ellipse_noise=(draws["ellipse centre"], draws["ellipse axes"], draws["ellipse angle"]))
    eyeball = geo.eye_dir_to_rig([draws["eyeball x"], draws["eyeball y"], draws["eyeball z"]])
    knobs = Knobs(eyeball_offset_mm=(float(eyeball[0]), float(eyeball[1]), float(eyeball[2])),
                  kappa_error_deg=(draws["kappa horizontal"], draws["kappa vertical"]),
                  scene_camera_offset_mm=(0.0, draws["scene camera height"], 0.0),
                  scene_camera_tilt_error_deg=draws["scene camera tilt"],
                  target_offset_mm=(0.0, draws["target offset"], 0.0),
                  target_noise_sd_mm=draws["target depth noise"], seed=seed)
    try:
        ev = evaluate(track_eye(folder, settings), knobs)
    except Exception as e:  # e.g. no usable frames on the calibration target: a method failure (DECISION 227)
        return Person(seed, draws, failed=f"{type(e).__name__}: {e}")
    s = SessionData(folder, f"SIM{seed}", False, ev, {}, list(session.segments))
    return Person(seed, draws, {m.distance_m: m.value for m in board_medians(s, KNOWN)}, board_signed(s))


def simulate_people_with_errors(root: Path, sizes: dict[str, float], n: int, k: float = 1.0,
                                workers: int = WORKERS, first_seed: int = 1) -> list[Person]:
    """n simulated people with every error at k × its realistic size."""
    jobs = [(Path(root), dict(sizes), first_seed + i, k) for i in range(n)]
    if workers <= 1:
        return [_one(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_one, jobs))


def crossing_k(ks: list[float] | tuple[float, ...], sim: list[float], real: float) -> float:
    """The k where the simulated median (rising with k) meets the real one; NaN if never within the k's tried."""
    for (k0, s0), (k1, s1) in zip(zip(ks, sim), zip(ks[1:], sim[1:])):
        if (s0 - real) * (s1 - real) <= 0 and s1 != s0:
            return float(k0 + (real - s0) * (k1 - k0) / (s1 - s0))
    return float("nan")


ABOUT = """**What it shows.** How far a perfect simulation of today's rig is from reality once every measured
error is put in at once, in ~200 simulated people, each with their own eye (eyeball and kappa drawn around S01's
measured values with SIZES' spread) and all errors drawn at their realistic sizes (fixed errors with a random
sign, random errors at their measured spread), each person from their own seed.

**How it is compared.** Per board: the simulated people's median error (combined, signed horizontal + = right,
signed vertical + = below) as a distribution, with the real sessions as points; the real pooled median's
percentile in it; the share explained = simulated median ÷ real median. Random errors scatter around zero, so a
constant real offset (E8's −2.4° vertical) shows as a real median outside the signed distribution.

**The factor k.** 40 people are re-simulated with every size × k; k at which the simulated median meets the real
one, per board: "the simulation matches reality if every error is k× larger than measured".

**results.csv.** `level` person (one row per simulated person and board, with every draw), `summary` (per board:
real and simulated medians, percentile, share, k), `k` (simulated median per k and board)."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    table = {str(r["error"]): r for r in sizes_mod.run(sessions, participants).rows if r["level"] == "pooled"}
    sizes = {}
    for name in SIZE_KEYS:
        r = table[name]
        measured = float(r["measured_sd"])  # type: ignore[arg-type]
        sizes[name] = measured if np.isfinite(measured) else float(r["literature"])  # type: ignore[arg-type]

    real_boards = [m for s in sessions for m in board_medians(s)]
    real_combined = pooled(real_boards)
    real_signed = {d: (float(np.median([board_signed(s)[d][0] for s in sessions if d in board_signed(s)])),
                       float(np.median([board_signed(s)[d][1] for s in sessions if d in board_signed(s)])))
                   for d in BOARDS}
    real_points = [(m.distance_m, m.value) for m in real_boards]
    real_signed_points = [(d, hv) for s in sessions for d, hv in board_signed(s).items()]

    with tempfile.TemporaryDirectory() as tmp:
        people = simulate_people_with_errors(Path(tmp) / "k1", sizes, N_PEOPLE)
        by_k = {k: (people[:K_PEOPLE] if k == 1.0 else
                    simulate_people_with_errors(Path(tmp) / f"k{k:g}", sizes, K_PEOPLE, k)) for k in KS}

    rows: list[dict[str, object]] = []
    for p in people:
        if p.failed:
            rows.append({"level": "person", "seed": p.seed, "failed": p.failed,
                         **{f"draw {k}": v for k, v in p.draws.items()}})
        for d in BOARDS:
            if d in p.combined:
                hv = p.signed.get(d, (float("nan"), float("nan")))
                rows.append({"level": "person", "seed": p.seed, "distance_m": d, "combined_deg": p.combined[d],
                             "signed_h_deg": hv[0], "signed_v_deg": hv[1], **{f"draw {k}": v for k, v in p.draws.items()}})
    k_medians = {d: [float(np.median([p.combined[d] for p in by_k[k] if d in p.combined])) for k in KS] for d in BOARDS}
    for d in BOARDS:
        sim = np.array([p.combined[d] for p in people if d in p.combined])
        sh = np.array([p.signed[d][0] for p in people if d in p.signed])
        sv = np.array([p.signed[d][1] for p in people if d in p.signed])
        real = real_combined.get(d, float("nan"))
        rows.append({"level": "summary", "distance_m": d, "people": len(people),
                     "failed_people": sum(bool(p.failed) for p in people), "real_combined_deg": real,
                     "sim_combined_median_deg": float(np.median(sim)),
                     "real_percentile": float(100 * np.mean(sim <= real)),
                     "share_explained": float(np.median(sim) / real) if real else float("nan"),
                     "k_to_match": crossing_k(KS, k_medians[d], real),
                     "real_signed_h_deg": real_signed[d][0], "sim_signed_h_median_deg": float(np.median(sh)),
                     "real_signed_h_percentile": float(100 * np.mean(sh <= real_signed[d][0])),
                     "real_signed_v_deg": real_signed[d][1], "sim_signed_v_median_deg": float(np.median(sv)),
                     "real_signed_v_percentile": float(100 * np.mean(sv <= real_signed[d][1]))})
        for k, med in zip(KS, k_medians[d]):
            rows.append({"level": "k", "distance_m": d, "k": k, "sim_combined_median_deg": med})
    fig = figure(people, real_points, real_signed_points, real_combined, k_medians)
    return ExperimentResult(rows, fig, ABOUT + "\n\n**Sizes used (realistic, k = 1).**\n" +
                            "\n".join(f"- {n}: {v:.3g}" for n, v in sizes.items()))


def figure(people: list[Person], real_points: list[tuple[float, float]],
           real_signed_points: list[tuple[float, tuple[float, float]]], real_combined: dict[float, float],
           k_medians: dict[float, list[float]]) -> go.Figure:
    fig = make_subplots(rows=1, cols=3, horizontal_spacing=0.08, subplot_titles=(
        "1. Combined error: simulated people (boxes)<br>vs the real sessions (red)",
        "2. Signed error: horizontal (+ = right) and<br>vertical (+ = below), simulated vs real",
        "3. How much bigger must every error be?<br>Simulated median vs k; real median dashed"))
    for d, colour in BOARD_COLOURS.items():
        sim = [p.combined[d] for p in people if d in p.combined]
        fig.add_trace(go.Box(y=sim, name=f"{d:g} m", marker_color=colour, boxpoints="outliers", showlegend=False), 1, 1)
        reals, sym = _clip([v for dd, v in real_points if dd == d], 0.0, Y_MAX_DEG)
        fig.add_trace(go.Scatter(x=[f"{d:g} m"] * len(reals), y=reals, mode="markers",
                                 marker=dict(color="#d62728", size=9, symbol=sym), name="real session",
                                 legendgroup="real", showlegend=d == 1.0), 1, 1)
        for axis, label in ((0, "horizontal"), (1, "vertical")):
            x = f"{d:g} m {label[0]}"
            fig.add_trace(go.Box(y=[p.signed[d][axis] for p in people if d in p.signed], name=x, marker_color=colour,
                                 boxpoints=False, showlegend=False,
                                 fillcolor="rgba(0,0,0,0)" if axis else None), 1, 2)
            reals, sym = _clip([hv[axis] for dd, hv in real_signed_points if dd == d], -SIGNED_LIM_DEG, SIGNED_LIM_DEG)
            fig.add_trace(go.Scatter(x=[x] * len(reals), y=reals, mode="markers",
                                     marker=dict(color="#d62728", size=8, symbol=sym), showlegend=False,
                                     name="real session"), 1, 2)
        fig.add_trace(go.Scatter(x=list(KS), y=k_medians[d], mode="lines+markers", line=dict(color=colour, width=2),
                                 name=f"{d:g} m: simulated median"), 1, 3)
        if d in real_combined:
            fig.add_hline(y=real_combined[d], line=dict(color=colour, dash="dash", width=1.5), row=1, col=3)  # type: ignore[arg-type]
            k = crossing_k(KS, k_medians[d], real_combined[d])
            if np.isfinite(k):
                fig.add_trace(go.Scatter(x=[k], y=[real_combined[d]], mode="markers", marker=dict(
                    color=colour, size=13, symbol="star"), name=f"{d:g} m: k = {k:.1f}", legendgroup=f"k{d}"), 1, 3)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=1, col=2)  # type: ignore[arg-type]
    fig.update_yaxes(title_text="median error at known depth (°)", range=[0, Y_MAX_DEG], row=1, col=1)
    fig.update_yaxes(title_text="signed error (°)", range=[-SIGNED_LIM_DEG, SIGNED_LIM_DEG], row=1, col=2)
    fig.update_xaxes(title_text="board; h = horizontal, v = vertical", row=1, col=2)
    fig.update_xaxes(title_text="k: every error × k (1 = as measured)", row=1, col=3)
    fig.update_yaxes(title_text="median combined error (°)", rangemode="tozero", row=1, col=3)
    n_failed = sum(bool(p.failed) for p in people)
    fig.update_layout(title=f"E11 · All errors together: {len(people)} simulated people vs reality"
                            f" · {n_failed} could not be fitted by pye3d (failures)",
                      width=1800, height=800, template="plotly_white", margin=dict(t=200, b=220),
                      legend=dict(orientation="h", y=1.14, yanchor="bottom"))
    fig.add_annotation(text="<b>How to read:</b> each simulated person is a perfect simulation of today's rig with "
                            "every measured error drawn at its realistic size. 1: if the red crosses sit inside the "
                            "boxes, the errors we measured explain the real error; above the boxes, something is "
                            "missing.<br>2: random errors scatter around 0; a real cross far from 0 that the boxes do "
                            "not reach is a constant offset the error budget lacks. 3: the stars mark k, how many "
                            "times larger every error would have to be for the simulation to match reality.<br>"
                            f"Filled boxes: horizontal; empty boxes: vertical. ▲ / ▼ = a real session beyond the "
                            f"panel (a failed run; values in results.csv).",
                       xref="paper", yref="paper", x=0, y=-0.13, yanchor="top", showarrow=False, align="left",
                       font=dict(size=12, color="#444"), xanchor="left")
    return fig


EXPERIMENTS["E11"] = Experiment("E11", "How far is a simulation with every measured error from the real eye "
                                       "tracker?", run)
