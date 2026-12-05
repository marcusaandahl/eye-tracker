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
    first board (decision 313)  fit on the warm-up and the first board's targets (wider gaze, no re-seating), then fix;
                                also with Hough's ellipses; and EllSeg's vs Hough's ellipse shapes on the same frames
    decision 316                how much the ellipse's shape changes in the warm-up (real vs simulated); the eye
                                camera's focal length × 0.8-1.2; EllSeg's ellipses on only the frames Hough kept
"""

from __future__ import annotations

import csv
import tempfile
from dataclasses import dataclass, replace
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
    fit_first_board: bool = False  # fit on the warm-up and the first board's targets (before re-seating), then fix
    focal_scale: float = 1.0  # the eye camera's focal length scaled (decision 316 e)
    frames_like: str | None = None  # only the frames this other image run also kept (decision 316 f)
    noise: tuple[float, float, float] = (0.0, 0.0, 0.0)  # ellipse noise SD: centre px, axes px, angle ° (decision 319)
    start_z_mm: float | None = None  # pye3d's eyeball starts this far in front of the camera, not 35 mm (decision 322)
    max_fit_ratio: float | None = None  # fit only on ellipses with axis ratio ≤ this (Pupil Labs' advice, decision 322)
    seed: int = 0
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
    Variant("first board as warm-up", fit_first_board=True),  # decision 313 (a), (b)
    Variant("first board + Hough", fit_first_board=True, image_run="images_undistort-on_detector-hough"),
    *[Variant(f"focal × {f:g}", focal_scale=f) for f in (0.8, 0.9, 1.1, 1.2)],  # decision 316 (e)
    Variant("EllSeg on Hough's frames", frames_like="images_undistort-on_detector-hough"),  # decision 316 (f)
    Variant("start at 50 mm", start_z_mm=50.0),  # decision 322: the researcher's estimate
    Variant("start at 100 mm", start_z_mm=100.0),  # decision 322: what the iris's size suggests
    Variant("fit on axis ratio ≤ 0.8", max_fit_ratio=0.8),
    Variant("start at 50 mm + ratio ≤ 0.8", start_z_mm=50.0, max_fit_ratio=0.8),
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
    if v.frames_like is not None:
        other = Path(folder) / "processed" / v.frames_like
        if not image_stage_done(other):
            return None
        keep = {round(t, 6) for t, _ in _kept_ellipses(other)}
        kept = [(t, e) for t, e in kept if round(t, 6) in keep]
    if not kept:
        return None
    times = [t for t, _ in kept]
    ellipses = smooth(_noisy([e for _, e in kept], v), v.smooth)
    truth = s.info.get("eye_in_eye_camera_mm")  # simulated sessions know the true eyeball
    warm = next(g for g in s.segments if g.tag_id is None)
    lens = s.eye_lens
    if v.focal_scale != 1.0:
        Ks = np.array(lens.K, float)
        Ks[0, 0] *= v.focal_scale
        Ks[1, 1] *= v.focal_scale
        lens = replace(lens, K=Ks)
    K = lens.K

    def model() -> EyeModel:
        return EyeModel(lens, refraction=v.refraction, lens_centre_correction=v.lens_centre,
                        square_pixel_correction=v.square_px,
                        start_sphere_mm=None if v.start_z_mm is None else (0.0, 0.0, v.start_z_mm))
    if v.max_fit_ratio is not None:  # fit only on clearly non-round ellipses (Pupil Labs' advice)
        pairs = [(t, e) for t, e in zip(times, ellipses) if e.minor / e.major <= v.max_fit_ratio]
        times, ellipses = [t for t, _ in pairs], [e for _, e in pairs]
        if not times:
            return None
    m = model()
    first_board_end = max((g.end for g in s.segments if g.distance_m == min(
        (x.distance_m for x in s.segments if x.distance_m is not None), default=1.0)), default=np.inf)
    if v.whole_run or v.fit_first_board:  # fit first (everything, or up to the end of the first board), then freeze
        for t, e in zip(times, ellipses):
            if v.fit_first_board and t >= first_board_end:
                break
            m.update(e, t)
        m.fix_eyeball()
    warm_miss, after_miss, own_warm, dist, conf, warm_px, err = [], [], [], [], [], [], []
    fails: dict[str, int] = {}
    for t, e in zip(times, ellipses):
        if not m.eyeball_fixed and t >= warm.end:
            m.fix_eyeball()
        est = m.update(e, t)
        if not est.warmed_up and not (v.whole_run or v.fit_first_board):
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
            if truth is not None:
                err.append(float(np.linalg.norm(np.asarray(est.eyeball_centre_mm) - np.asarray(truth, float))))
        conf.append(float(est.model_confidence))
        for name in est.out_of_range:
            fails[name] = fails.get(name, 0) + 1
    if not warm_miss:
        return None
    wp = np.array(warm_px)
    return {"session": Path(folder).name, "subject": str(s.info.get("subject", "?")), "variant": v.name,
            "miss_warmup_px": float(np.median(warm_miss)),
            "miss_after_px": float(np.median(after_miss)) if after_miss else float("nan"),
            "own_circle_miss_warmup_px": float(np.median(own_warm)),
            "eyeball_distance_mm": float(np.median(dist)) if dist else float("nan"),
            "model_confidence": float(np.median(conf)),
            "eyeball_error_mm": float(np.median(err)) if err else float("nan"),
            "range_failures": "; ".join(f"{k} {100 * n / len(conf):.0f}%" for k, n in sorted(fails.items(), key=lambda x: -x[1])),
            "warmup_spread_x_px": float(np.std(wp[:, 0])), "warmup_spread_y_px": float(np.std(wp[:, 1]))}


def _noisy(es: list[Ellipse], v: Variant) -> list[Ellipse]:
    c, a, ang = v.noise
    if not (c or a or ang):
        return es
    rng = np.random.default_rng(v.seed)
    out = []
    for e in es:
        dx, dy, dmaj, dmin, dang = rng.normal(0.0, [c, c, a, a, ang])
        major, minor = sorted((max(e.major + dmaj, 0.1), max(e.minor + dmin, 0.1)), reverse=True)
        out.append(Ellipse((e.center[0] + dx, e.center[1] + dy), major, minor, e.angle + dang))
    return out


def common_warmup_times(folder: Path, other: str = "images_undistort-on_detector-hough") -> set[float]:
    """The first warm-up's frames both EllSeg and `other` kept: the fixed set every variant is scored on (decision 318)."""
    s = load_session(folder)
    warm = next(g for g in s.segments if g.tag_id is None)
    a = {round(t, 6) for t, _ in _kept_ellipses(Path(folder) / "processed" / "images_undistort-on")
         if warm.start <= t < warm.end}
    o = Path(folder) / "processed" / other
    return a & {round(t, 6) for t, _ in _kept_ellipses(o)} if image_stage_done(o) else set()


def fair_miss(folder: Path, v: Variant, score_on: set[float]) -> float:
    """Fit pye3d the variant's way (the warm-up, the first board or the whole run, on its own frames), fix it, then
    score the miss on `score_on`, with EllSeg's ellipses, the same for every variant (decision 318)."""
    s = load_session(folder)
    images = Path(folder) / "processed" / (v.image_run or "images_undistort-on")
    if not image_stage_done(images) or not score_on:
        return float("nan")
    kept = _kept_ellipses(images)
    if v.frames_like is not None:
        keep = {round(t, 6) for t, _ in _kept_ellipses(Path(folder) / "processed" / v.frames_like)}
        kept = [(t, e) for t, e in kept if round(t, 6) in keep]
    ellipses = smooth(_noisy([e for _, e in kept], v), v.smooth)
    warm = next(g for g in s.segments if g.tag_id is None)
    first_board = min((g.distance_m for g in s.segments if g.distance_m is not None), default=1.0)
    fit_end = (np.inf if v.whole_run else max(g.end for g in s.segments if g.distance_m == first_board)
               if v.fit_first_board else warm.end)
    lens = s.eye_lens
    if v.focal_scale != 1.0:
        Ks = np.array(lens.K, float)
        Ks[0, 0] *= v.focal_scale
        Ks[1, 1] *= v.focal_scale
        lens = replace(lens, K=Ks)
    m = EyeModel(lens, refraction=v.refraction, lens_centre_correction=v.lens_centre, square_pixel_correction=v.square_px,
                 start_sphere_mm=None if v.start_z_mm is None else (0.0, 0.0, v.start_z_mm))
    for (t, _), e in zip(kept, ellipses):
        if t >= fit_end:
            break
        if v.max_fit_ratio is None or e.minor / e.major <= v.max_fit_ratio:
            m.update(e, t)
    m.fix_eyeball()
    misses = []
    for t, e in _kept_ellipses(Path(folder) / "processed" / "images_undistort-on"):
        if round(t, 6) in score_on:
            est = m.update(e, t)
            misses.append(miss_px(est.eyeball_centre_mm, est.gaze_direction, e, lens.K))
    return float(np.median(misses)) if misses else float("nan")


def distance_rows(root: Path, distances_mm: tuple[float, ...] = (30.0, 50.0, 75.0, 100.0, 150.0), seeds: int = 3,
                  noise: tuple[float, float, float] = (0.61, 0.47, 2.95)) -> list[dict[str, object]]:
    """Decision 326: S01's eye moved along its line from the eye camera to each distance, simulated with realistic
    ellipse noise (SIZES) and no cornea; pye3d unchanged (refraction off, no distance given): its eyeball error, the
    miss and its model confidence."""
    from et_sim.simulator import S01_EYE_MM, simulate_current_rig, simulate_session
    u = np.asarray(S01_EYE_MM, float) / np.linalg.norm(S01_EYE_MM)
    rows = []
    for d in distances_mm:
        eye = tuple(float(x) for x in u * d)
        for k in range(seeds):
            folder = Path(root) / f"d{d:g}_{k}" / f"2026-01-01_00000{k}_SIM1_full"
            try:
                f = simulate_current_rig(folder, eye_centre_mm=eye, seed=k, subject="SIM1")
            except FileNotFoundError:  # no calibration/ (tests)
                f = simulate_session(folder, order="solo_full", eye_centre_mm=eye, seed=k, subject="SIM1")  # type: ignore[arg-type]
            r = measure(f, Variant(f"distance {d:g} mm", refraction=False, noise=noise, seed=k))
            if r is not None:
                rows.append({"distance_mm": d, "seed": k, "true_distance_check_mm": float(np.linalg.norm(eye)), **r})
    return rows


def fixed_depth(folder: Path, depth_mm: float, score_on: set[float], refraction: bool = True) -> dict[str, float]:
    """Decision 323: fit pye3d on the warm-up, then move its eyeball along the line from the camera through where it
    is to `depth_mm` from the camera, freeze it, and score the miss and the 3D pupil diameter on `score_on`."""
    s = load_session(folder)
    warm = next(g for g in s.segments if g.tag_id is None)
    m = EyeModel(s.eye_lens, refraction=refraction)
    kept = _kept_ellipses(Path(folder) / "processed" / "images_undistort-on")
    for t, e in kept:
        if t >= warm.end:
            break
        m.update(e, t)
    det = m._detector
    c = np.asarray(det.long_term_model.sphere_center, float)
    new = c / np.linalg.norm(c) * depth_mm
    for model in (det.short_term_model, det.long_term_model, det.ultra_long_term_model):
        model.set_sphere_center(new)
    m.fix_eyeball()
    centre = np.asarray(det.long_term_model.corrected_sphere_center if refraction else det.long_term_model.sphere_center)
    misses, pupils = [], []
    for t, e in kept:
        if round(t, 6) in score_on:
            est = m.update(e, t)
            misses.append(miss_px(centre, est.gaze_direction, e, s.eye_lens.K))
            pupils.append(2 * est.pupil_radius_mm)
    return {"depth_mm": depth_mm, "miss_px": float(np.median(misses)) if misses else float("nan"),
            "pupil_mm": float(np.median(pupils)) if pupils else float("nan")}


def measure_session(folder: Path, variants: list[Variant] = VARIANTS) -> list[dict[str, object]]:
    common = common_warmup_times(folder)
    rows = []
    for v in variants:
        r = measure(folder, v)
        if r is not None:
            r["miss_fair_px"] = fair_miss(folder, v, common) if common else float("nan")
            rows.append(r)
    return rows


def pattern_rows(root: Path, patterns: tuple[str, ...] | None = None, seeds: int = 3,
                 noise: tuple[float, float, float] = (0.61, 0.47, 2.95)) -> list[dict[str, object]]:
    """Decision 319: S01's eye and rig simulated with each warm-up pattern and realistic ellipse noise (SIZES);
    pye3d (refraction off: the simulator has no cornea) fitted on the warm-up; the eyeball's error from the true one
    and the miss."""
    from et_sim.simulator import WARM_UP_PATTERNS, simulate_current_rig, simulate_session
    rows = []
    for p in patterns or WARM_UP_PATTERNS:
        for k in range(seeds):
            folder = Path(root) / f"{p.replace(' ', '').replace('+', '_')}{k}" / f"2026-01-01_00000{k}_SIM1_full"
            try:
                f = simulate_current_rig(folder, warm_up=p, seed=k, subject="SIM1")
            except FileNotFoundError:  # no calibration/ (tests): the fixed test rig
                f = simulate_session(folder, order="solo_full", warm_up=p, seed=k, subject="SIM1")
            r = measure(f, Variant(f"pattern {p}", refraction=False, noise=noise, seed=k))
            if r is not None:
                rows.append({"pattern": p, "seed": k, **r})
    return rows


def compare_shapes(folder: Path, other: str = "images_undistort-on_detector-hough") -> dict[str, object]:
    """EllSeg's and Hough's ellipses on the same kept frames (decision 313 c): medians of the centre distance (px),
    the axis-ratio difference (minor/major) and, where the pupil is clearly not round (ratio < 0.9), the angle
    difference (degrees, 0-90)."""
    base = {round(t, 6): e for t, e in _kept_ellipses(Path(folder) / "processed" / "images_undistort-on")}
    alt = {round(t, 6): e for t, e in _kept_ellipses(Path(folder) / "processed" / other)}
    both = [(base[t], alt[t]) for t in base if t in alt]
    if not both:
        return {"session": Path(folder).name, "frames": 0}
    centre = [float(np.hypot(a.center[0] - b.center[0], a.center[1] - b.center[1])) for a, b in both]
    ratio = [b.minor / b.major - a.minor / a.major for a, b in both]
    angles = [abs((a.angle - b.angle + 90.0) % 180.0 - 90.0) for a, b in both
              if a.minor / a.major < 0.9 and b.minor / b.major < 0.9]
    return {"session": Path(folder).name, "frames": len(both), "centre_px": float(np.median(centre)),
            "axis_ratio_diff": float(np.median(ratio)), "axis_ratio_iqr": float(np.subtract(*np.percentile(ratio, [75, 25]))),
            "angle_diff_deg": float(np.median(angles)) if angles else float("nan"),
            "ellseg_axis_ratio": float(np.median([a.minor / a.major for a, _ in both])),
            "hough_axis_ratio": float(np.median([b.minor / b.major for _, b in both]))}


def shape_variation(folder: Path, images: str = "images_undistort-on") -> dict[str, object]:
    """How much the pupil ellipse's shape changes during the first warm-up (decision 316 d): the axis ratio's 5th
    and 95th percentile and SD, and the SD of the long axis's angle (circular, degrees) where it is clearly not
    round. If the shape hardly changes, pye3d has little to triangulate the eyeball from."""
    s = load_session(folder)
    warm = next(g for g in s.segments if g.tag_id is None)
    es = [e for t, e in _kept_ellipses(Path(folder) / "processed" / images) if warm.start <= t < warm.end]
    if not es:
        return {"session": Path(folder).name, "frames": 0}
    ratio = np.array([e.minor / e.major for e in es])
    ang = np.radians(2 * np.array([e.angle for e in es if e.minor / e.major < 0.9]))
    circ_sd = float(np.degrees(np.sqrt(-2 * np.log(np.hypot(np.cos(ang).mean(), np.sin(ang).mean())))) / 2) if len(ang) else float("nan")
    return {"session": Path(folder).name, "frames": len(es), "axis_ratio_p5": float(np.percentile(ratio, 5)),
            "axis_ratio_p95": float(np.percentile(ratio, 95)), "axis_ratio_sd": float(ratio.std()),
            "angle_sd_deg": circ_sd}


def verdict(rows: list[dict[str, object]]) -> dict[str, bool]:
    """Decision 309: per variant, warm-up median below 10 px in ≥ 5 of 7 runs (scaled: ≥ 5/7 of the runs it has);
    scored on the fixed set of frames where there is one (decision 318)."""
    out = {}
    for name in dict.fromkeys(str(r["variant"]) for r in rows):
        key = lambda r: r["miss_fair_px"] if np.isfinite(float(r.get("miss_fair_px", np.nan))) else r["miss_warmup_px"]  # type: ignore[arg-type]  # noqa: E731
        ms = [float(key(r)) for r in rows if r["variant"] == name]  # type: ignore[arg-type]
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
        sim = measure_session(sim_folder, [v for v in VARIANTS if v.image_run is None and v.frames_like is None])
    v = verdict(real)
    shapes = [compare_shapes(s.folder) for s in sessions]
    variation = [shape_variation(s.folder) for s in sessions]
    with tempfile.TemporaryDirectory() as tmp:
        sim_var = shape_variation(simulate_session(Path(tmp) / "2026-01-01_000002_SIM2_full", order="solo_full",
                                                   subject="SIM2"))
    rows = ([{"level": "shape variation", "source": "real", **r} for r in variation]
            + [{"level": "shape variation", "source": "sim", **sim_var}] + [{"level": "shape", **r} for r in shapes] + [{"level": "run", "source": "real", **r} for r in real] + [{"level": "run", "source": "sim", **r} for r in sim]
            + [{"level": "verdict", "variant": k, "found": b} for k, b in v.items()])
    found = [k for k, b in v.items() if b]
    return ExperimentResult(rows, figure(real, sim), ABOUT + "\n\n**Verdict.** " +
                            (f"Found the cause: {', '.join(found)}." if found else "No variant explains it on its own."))


EXPERIMENTS["PYE3D"] = Experiment("PYE3D", "Why does pye3d's eyeball not match the pupil it sees?", run)
