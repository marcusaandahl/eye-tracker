"""PYE3D: why pye3d's eyeball does not match the pupil (issue #45, decisions 306-312; findings F37).

    uv run experiment PYE3D [sessions...]

pye3d's model says where the pupil should appear: on its eyeball's surface (10.39 mm from the centre) in the
direction it says the eye looks. On a correct model that point, projected into the image, lands on the pupil the
detector found. The miss in pixels, during the first warm-up (pye3d still fitting) and after (eyeball fixed,
decision 150), is measured for each way of feeding pye3d (a variant), on the real runs and one perfect simulated
session. A variant has found the cause if the warm-up median drops below 10 px in ≥ 5 of 7 runs (decision 309).

Variants (decision 307; all run, the promising ones also together):
    today                       our default (refraction on, lens-centre and square-pixel adjustments on)
    (1) simulated session       every variant also on a perfect simulated session
    (2) pye3d's own pupil       reported with every variant: the miss from pye3d's own 3D pupil circle
    (3) adjustments off         lens centre off; square pixels off; both off; refraction off
    (4) whole run as warm-up    pye3d fits on every kept frame first, then is fixed and measured
    (5) ellipse quality         Hough's ellipses (#35's run); EllSeg's ellipses smoothed (running median, 5 frames)
    combined                    whole run + smoothed; whole run + adjustments off; whole run + Hough
"""

from __future__ import annotations

import csv
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from et_analysis.experiments import EXPERIMENTS, Experiment, ExperimentResult, Participants, SessionData
from et_core.ellipse import Ellipse
from et_core.eye_model import EyeModel
from et_core.pupil_checks import failed_check
from et_core.pupil_miss import miss_px, project
from et_core.session import image_stage_done, load_session

FOUND_PX = 10.0  # decision 309
MIN_RUNS = 5


@dataclass(frozen=True)
class Variant:
    name: str
    refraction: bool = True
    lens_centre: bool = True
    square_px: bool = True
    whole_run: bool = False  # fit on every kept frame first, then fix and measure
    smooth: int = 0  # running-median window over the ellipses (0 = none)
    image_run: str | None = None  # another image run's ellipses (e.g. Hough's)


VARIANTS = [
    Variant("today"),
    Variant("lens centre off", lens_centre=False),
    Variant("square pixels off", square_px=False),
    Variant("both adjustments off", lens_centre=False, square_px=False),
    Variant("refraction off", refraction=False),
    Variant("whole run as warm-up", whole_run=True),
    Variant("smoothed ellipses", smooth=5),
    Variant("Hough's ellipses", image_run="images_undistort-on_detector-hough"),
    Variant("whole run + smoothed", whole_run=True, smooth=5),
    Variant("whole run + adjustments off", whole_run=True, lens_centre=False, square_px=False),
    Variant("whole run + Hough", whole_run=True, image_run="images_undistort-on_detector-hough"),
]


def smooth(es: list[Ellipse], window: int) -> list[Ellipse]:
    """A running median of each ellipse number over `window` frames (shrinking at the ends)."""
    if window <= 1:
        return es
    h = window // 2
    a = np.array([[e.center[0], e.center[1], e.major, e.minor, e.angle] for e in es])
    out = []
    for i in range(len(es)):
        m = np.median(a[max(0, i - h):i + h + 1], axis=0)
        out.append(Ellipse((float(m[0]), float(m[1])), float(m[2]), float(m[3]), float(m[4])))
    return out


def _kept_ellipses(images: Path) -> list[tuple[float, Ellipse]]:
    """(time, ellipse) of the frames the gaze stage keeps (found, passing the pupil checks)."""
    out = []
    with open(images / "ellipses.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["found"] != "True":
                continue
            def m(k: str) -> float | None:
                v = r.get(k, "")
                return None if v == "" else float(v)
            if failed_check(float(r["confidence"]), m("contrast"), m("size_ratio")) is not None:
                continue
            out.append((float(r["t"]), Ellipse((float(r["cx"]), float(r["cy"])), float(r["major"]), float(r["minor"]),
                                               float(r["angle"]))))
    return out


def measure(folder: Path, v: Variant) -> dict[str, object] | None:
    s = load_session(folder)
    images = Path(folder) / "processed" / (v.image_run or "images_undistort-on")
    if not image_stage_done(images):
        return None
    kept = _kept_ellipses(images)
    if not kept:
        return None
    times = [t for t, _ in kept]
    ellipses = smooth([e for _, e in kept], v.smooth)
    warm = next(g for g in s.segments if g.tag_id is None)
    K = s.eye_lens.K

    def model() -> EyeModel:
        return EyeModel(s.eye_lens, refraction=v.refraction, lens_centre_correction=v.lens_centre,
                        square_pixel_correction=v.square_px)
    m = model()
    if v.whole_run:  # fit on everything first, then freeze and measure
        for t, e in zip(times, ellipses):
            m.update(e, t)
        m.fix_eyeball()
    warm_miss, after_miss, own_warm, dist, conf, warm_px = [], [], [], [], [], []
    for t, e in zip(times, ellipses):
        if not v.whole_run and not m.eyeball_fixed and t >= warm.end:
            m.fix_eyeball()
        est = m.update(e, t)
        if not est.warmed_up and not v.whole_run:
            continue
        miss = miss_px(est.eyeball_centre_mm, est.gaze_direction, e, K)
        in_warm = warm.start <= t < warm.end
        (warm_miss if in_warm else after_miss).append(miss)
        if in_warm:
            u, w = project(K, est.pupil_centre_mm)
            own_warm.append(float(np.hypot(u - e.center[0], w - e.center[1])))
            warm_px.append(e.center)
        else:
            dist.append(float(np.linalg.norm(est.eyeball_centre_mm)))
        conf.append(float(est.model_confidence))
    if not warm_miss:
        return None
    wp = np.array(warm_px)
    return {"session": Path(folder).name, "subject": str(s.info.get("subject", "?")), "variant": v.name,
            "miss_warmup_px": float(np.median(warm_miss)),
            "miss_after_px": float(np.median(after_miss)) if after_miss else float("nan"),
            "own_circle_miss_warmup_px": float(np.median(own_warm)),
            "eyeball_distance_mm": float(np.median(dist)) if dist else float("nan"),
            "model_confidence": float(np.median(conf)),
            "warmup_spread_x_px": float(np.std(wp[:, 0])), "warmup_spread_y_px": float(np.std(wp[:, 1]))}


def measure_session(folder: Path, variants: list[Variant] = VARIANTS) -> list[dict[str, object]]:
    return [r for v in variants if (r := measure(folder, v)) is not None]


def verdict(rows: list[dict[str, object]]) -> dict[str, bool]:
    """Decision 309: per variant, warm-up median below 10 px in ≥ 5 of 7 runs (scaled: ≥ 5/7 of the runs it has)."""
    out = {}
    for name in dict.fromkeys(str(r["variant"]) for r in rows):
        ms = [float(r["miss_warmup_px"]) for r in rows if r["variant"] == name]  # type: ignore[arg-type]
        out[name] = sum(m < FOUND_PX for m in ms) >= max(1, round(MIN_RUNS / 7 * len(ms)))
    return out


def figure(real: list[dict[str, object]], sim: list[dict[str, object]]) -> go.Figure:
    names = [v.name for v in VARIANTS if any(r["variant"] == v.name for r in real + sim)]
    sessions = sorted({str(r["session"])[:17] for r in real})
    fig = make_subplots(rows=1, cols=3, column_widths=[0.55, 0.25, 0.2], horizontal_spacing=0.1, subplot_titles=(
        "1. Pupil miss during the warm-up (px), per run", "2. Eyeball distance from the camera (mm)",
        "3. Simulated perfect session: miss (px)"))
    z = [[next((float(r["miss_warmup_px"]) for r in real if r["variant"] == n  # type: ignore[arg-type]
                and str(r["session"])[:17] == s), np.nan) for s in sessions] for n in names]
    fig.add_trace(go.Heatmap(z=z, x=sessions, y=names, colorscale="Reds", zmin=0, zmax=150, text=np.round(z, 0),
                             texttemplate="%{text}", colorbar=dict(title="px", x=0.5)), 1, 1)
    for i, n in enumerate(names):
        ds = [float(r["eyeball_distance_mm"]) for r in real if r["variant"] == n]  # type: ignore[arg-type]
        fig.add_trace(go.Box(x=ds, y=[n] * len(ds), orientation="h", marker_color="#1f77b4", showlegend=False), 1, 2)
        sm = [float(r["miss_warmup_px"]) for r in sim if r["variant"] == n]  # type: ignore[arg-type]
        fig.add_trace(go.Bar(x=sm, y=[n] * len(sm), orientation="h", marker_color="#2ca02c", showlegend=False), 1, 3)
    fig.update_yaxes(autorange="reversed", row=1, col=1)
    fig.update_yaxes(autorange="reversed", showticklabels=False, row=1, col=2)
    fig.update_yaxes(autorange="reversed", showticklabels=False, row=1, col=3)
    fig.update_layout(title="PYE3D · Does pye3d's eyeball explain the pupil it sees? (miss below 10 px = yes)",
                      width=1800, height=700, template="plotly_white", margin=dict(t=120, b=140, l=260))
    fig.add_annotation(text="<b>How to read:</b> pye3d's model puts the pupil on its eyeball's surface in its gaze "
                            "direction; the miss is how far that point lands from the pupil the detector found, median "
                            "over the first warm-up<br>(pye3d still fitting). Each row is one way of feeding pye3d. A "
                            "row has found the cause if it is below 10 px in at least 5 of the 7 runs (decision 309).",
                       xref="paper", yref="paper", x=0, y=-0.12, yanchor="top", xanchor="left", showarrow=False,
                       align="left", font=dict(size=12, color="#444"))
    return fig


ABOUT = """**What it shows.** Whether pye3d's eyeball explains the pupil it sees (issue #45, finding F37), and which
way of feeding pye3d fixes it.

**How it is computed.** For each variant (module docstring) pye3d is run on the kept frames of each session's image
run. Per frame: pye3d's eyeball centre + 10.39 mm along its gaze, projected through the eye lens, against the
detector's pupil centre (px); also from pye3d's own 3D pupil circle. Medians over the first warm-up and the rest of
the run; the eyeball's distance from the camera after the warm-up; pye3d's model confidence; the spread of the
pupil's position in the warm-up (how widely the eye moved while pye3d was fitting). Every variant also on a perfect
simulated session. Verdict (decision 309): below 10 px in the warm-up in ≥ 5 of 7 runs.

**results.csv.** `level` run (per session and variant; `source` real / sim), `verdict`."""


def run(sessions: list[SessionData], participants: Participants) -> ExperimentResult:
    from et_sim.simulator import simulate_session
    real = [r for s in sessions for r in measure_session(s.folder)]
    with tempfile.TemporaryDirectory() as tmp:
        sim_folder = simulate_session(Path(tmp) / "2026-01-01_000001_SIM1_full", order="solo_full", subject="SIM1")
        sim = measure_session(sim_folder, [v for v in VARIANTS if v.image_run is None])
    v = verdict(real)
    rows = ([{"level": "run", "source": "real", **r} for r in real] + [{"level": "run", "source": "sim", **r} for r in sim]
            + [{"level": "verdict", "variant": k, "found": b} for k, b in v.items()])
    found = [k for k, b in v.items() if b]
    return ExperimentResult(rows, figure(real, sim), ABOUT + "\n\n**Verdict.** " +
                            (f"Found the cause: {', '.join(found)}." if found else "No variant explains it on its own."))


EXPERIMENTS["PYE3D"] = Experiment("PYE3D", "Why does pye3d's eyeball not match the pupil it sees?", run)
