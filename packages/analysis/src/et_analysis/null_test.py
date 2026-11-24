"""The visual null test (issue #8, PRD 01 story 6, DECISIONS 116).

    uv run null-test [--order solo_1m]

Simulates a perfect session (et_sim, rig and lenses from calibration/), processes it
with the shared gaze stage (refraction off: the simulated eye has no cornea), and
saves one figure per step into figures/<session>/, so a failure can be seen, not
just read:

  1_eye_camera.png       the exact pupil ellipses the eye camera sees, per target
  2_eyeball_fit.png      pye3d's eyeball centre vs the truth, frame by frame
  3_gaze_rays.png        eye, cameras, targets and gaze rays, side and top view
  4_gaze_vs_target.png   each target and its gaze points (known depth, assume 1 m)
                         in the scene camera's image
and the interactive 3D view, 3d_view.html (et_analysis.view_3d, issue #11).
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # files only, no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402
from matplotlib.patches import Ellipse as EllipsePatch  # noqa: E402

from et_core.gaze import GazeSettings, process_gaze  # noqa: E402
from et_core.lens import LensCalibration  # noqa: E402
from et_core.named_types import PointMM, Vector3Like  # noqa: E402
from et_core.rig import Rig  # noqa: E402
from et_core.rig_geometry import RigGeometry  # noqa: E402
from et_core.session import Session, load_session  # noqa: E402
from et_analysis.view_3d import build_3d_view, save_3d_view  # noqa: E402
from et_sim import simulator  # noqa: E402

STEP_FIGURES = ["1_eye_camera.png", "2_eyeball_fit.png", "3_gaze_rays.png", "4_gaze_vs_target.png"]
SETTINGS = GazeSettings(refraction=False)  # v1 simulator: no cornea (findings F2)
EYE_RADIUS_MM = 12.0  # only for the sketch of the eyeball in figure 1
CsvRow = dict[str, str]  # one row of a CSV file, as text
BOARD_COLOURS: dict[float, str] = {0.5: "tab:purple", 1.0: "tab:blue", 2.0: "tab:green", 3.0: "tab:orange"}
DPI = 120


@dataclass
class NullTestResult:
    session: Path
    figures: list[Path]
    worst_error_known_depth_deg: float
    worst_error_at_eye_deg: float
    worst_eyeball_centre_mm: float
    view_3d: Path | None = None


def _rows(path: Path) -> list[CsvRow]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _vec(r: CsvRow, prefix: str) -> np.ndarray:
    """The three columns <prefix>_x, _y, _z as numbers."""
    return np.array([float(r[f"{prefix}_{a}"]) for a in "xyz"])


def _by_tag(rows: list[CsvRow]) -> dict[int, list[CsvRow]]:
    out: dict[int, list[CsvRow]] = {}
    for r in rows:
        out.setdefault(int(r["tag_id"]), []).append(r)
    return out


def _boards(s: Session) -> list[float]:
    return sorted({g.distance_m for g in s.segments if g.distance_m is not None})


def _colour(d: float | None) -> str:
    return "k" if d is None else BOARD_COLOURS.get(d, "k")


def _board_axes(n: int, title: str) -> tuple[Figure, list[Axes]]:
    cols = min(n, 2)
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(6.4 * cols, 4.8 * rows + 0.6), squeeze=False)
    fig.suptitle(title)
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    return fig, list(axes.ravel()[:n])


def _image_axes(ax: Axes, size: tuple[int, int], title: str) -> None:
    w, h = size
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)  # image rows go down
    ax.set_aspect("equal")
    ax.set_title(title)
    ax.set_xlabel("x (px)")
    ax.set_ylabel("y (px)")


def fig_eye_camera(s: Session, ellipses: list[CsvRow], path: Path) -> None:
    """Step 1: the pupil ellipse of each target (middle frame of its hold), over a
    sketch of the eyeball as the eye camera sees it."""
    K = s.eye_lens.K
    centre = np.asarray(s.info["eye_in_eye_camera_mm"], float)
    c_px = (K @ (centre / centre[2]))[:2]
    r_px = K[0, 0] * EYE_RADIUS_MM / centre[2]
    by_frame = {int(r["frame"]): r for r in ellipses}
    t_eye = s.timestamps["eye"]
    boards = _boards(s)
    fig, axes = _board_axes(len(boards), "Step 1: pupil ellipses in the eye camera (exact, no cornea)")
    for ax, d in zip(axes, boards):
        ax.add_patch(Circle(c_px, r_px, fill=False, ls="--", color="grey", label="eyeball (sketch)"))
        for g in s.segments:
            if g.distance_m != d or g.is_calibration:
                continue
            i = int(np.searchsorted(t_eye, (g.start + g.end) / 2))
            e = by_frame[i]
            if e["found"] != "True":
                continue
            ax.add_patch(EllipsePatch((float(e["cx"]), float(e["cy"])), float(e["major"]), float(e["minor"]),
                                      angle=float(e["angle"]), fill=False, color=_colour(d)))
            ax.annotate(str(g.tag_id), (float(e["cx"]), float(e["cy"])), fontsize=7, ha="center", va="center")
        ax.plot(*K[:2, 2], "k+", ms=10, label="lens centre")
        _image_axes(ax, s.eye_lens.resolution, f"{d:g} m board")
        ax.legend(loc="lower right", fontsize=7)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def fig_eyeball_fit(s: Session, eyeball: list[CsvRow], truth: list[CsvRow], path: Path) -> float:
    """Step 2: how far pye3d's eyeball centre is from the true one, every kept frame."""
    true_eye = {int(r["frame"]): _vec(r, "eye") for r in truth}
    t0 = s.timestamps["eye"][0]
    t = np.array([float(r["t"]) - t0 for r in eyeball])
    err = np.array([np.linalg.norm(_vec(r, "eye") - true_eye[int(r["frame"])]) for r in eyeball])
    warm = np.array([r["warmed_up"] == "True" for r in eyeball])
    fig, ax = plt.subplots(figsize=(10, 4.5))
    floor = 1e-9  # exact zeros can't go on a log scale: drawn at the floor
    ax.semilogy(t[~warm], np.maximum(err[~warm], floor), ".", ms=2, color="tab:grey", label="model not ready yet")
    ax.semilogy(t[warm], np.maximum(err[warm], floor), ".", ms=2, color="tab:blue", label="model ready")
    warm_up = next(g for g in s.segments if g.tag_id is None)
    ax.axvspan(warm_up.start - t0, warm_up.end - t0, color="tab:orange", alpha=0.15, label="warm-up (look around)")
    ax.axhline(0.5, color="tab:red", ls="--", lw=1, label="pass limit 0.5 mm")
    ax.set_xlabel("time (s)")
    ax.set_ylabel(f"eyeball centre error (mm, log; 0 drawn at {floor:g})")
    worst = float(err[warm].max()) if warm.any() else float("nan")
    ax.set_title(f"Step 2: pye3d's eyeball centre vs the truth (worst once ready: {worst:.2g} mm)")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return worst


def fig_gaze_rays(s: Session, gaze: list[CsvRow], truth: list[CsvRow], path: Path) -> None:
    """Step 3: the set-up from the side and from above, level rig frame (ADR 0002):
    eye, both lenses, targets, and the median gaze ray to each target."""
    geo = RigGeometry.from_rig(s.require_rig())

    def to_rig(p: Vector3Like) -> PointMM:
        return geo.scene_origin + geo.scene_R @ p

    eye = to_rig(_vec(truth[0], "eye"))
    fig, (side, top) = plt.subplots(2, 1, figsize=(11, 9))
    fig.suptitle("Step 3: gaze rays (median per target), level rig frame")
    for ax, (i, label) in ((side, (1, "height (mm, up)")), (top, (0, "sideways (mm, subject's right)"))):
        sign = -1 if i == 1 else 1  # rig y points down: plot up as up
        for tag, rows in _by_tag(gaze).items():
            d = next(g.distance_m for g in s.segments if g.tag_id == tag)
            target = to_rig(np.median([_vec(r, "target") for r in rows], axis=0))
            hit = to_rig(np.median([_vec(r, "known") for r in rows], axis=0))
            start = to_rig(np.median([_vec(r, "eye") for r in rows], axis=0))
            c = _colour(d)
            ax.plot([start[2], hit[2]], [sign * start[i], sign * hit[i]], color=c, lw=0.6, alpha=0.7)
            ax.plot(target[2], sign * target[i], "s", mfc="none", color=c, ms=6)
        ax.plot(eye[2], sign * eye[i], "o", color="k", ms=6, label="eyeball centre")
        ax.plot(geo.eye_origin[2], sign * geo.eye_origin[i], "^", color="tab:red", ms=8, label="eye camera lens")
        ax.plot(geo.scene_origin[2], sign * geo.scene_origin[i], "v", color="tab:brown", ms=8,
                label="scene camera lens")
        for d, c in BOARD_COLOURS.items():
            if d in _boards(s):
                ax.plot([], [], "s", mfc="none", color=c, label=f"targets {d:g} m")
        ax.set_xlabel("forward (mm)")
        ax.set_ylabel(label)
        ax.set_title("side view" if i == 1 else "top view")
        ax.legend(loc="upper left", fontsize=7, ncol=2)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def fig_gaze_vs_target(s: Session, gaze: list[CsvRow], path: Path) -> None:
    """Step 4: each target and its median gaze points, in the scene camera's image
    (undistorted pixels): known depth on the target, assume 1 m off it by the parallax."""
    K = s.scene_lens.K

    def px(p: PointMM) -> tuple[float, float]:  # scene-frame point -> pixel (x, y)
        x, y, _ = K @ (p / p[2])
        return float(x), float(y)

    by_tag = _by_tag(gaze)
    boards = _boards(s)
    fig, axes = _board_axes(len(boards), "Step 4: gaze point vs target in the scene camera")
    fig.subplots_adjust(hspace=0.45)
    for ax, d in zip(axes, boards):
        tags = [g.tag_id for g in s.segments if g.distance_m == d and not g.is_calibration and g.tag_id is not None]
        for tag in tags:
            rows = by_tag.get(tag, [])
            if not rows:
                continue
            tgt, known, one_m = (px(np.median([_vec(r, k) for r in rows], axis=0))
                                 for k in ("target", "known", "assume1m"))
            err_k = np.median([float(r["error_known_depth_deg"]) for r in rows])
            err_1 = np.median([float(r["error_assume_1m_deg"]) for r in rows])
            ax.plot(*tgt, "s", ms=12, mfc="none", color="goldenrod")
            ax.plot(*known, "o", ms=5, color="tab:green")
            ax.plot(*one_m, "o", ms=5, color="tab:red")
            ax.annotate("", one_m, tgt, arrowprops={"arrowstyle": "-", "color": "tab:red", "lw": 0.6})
            ax.annotate(f"{tag}\n{err_k:.2f}° / {err_1:.1f}°", tgt, xytext=(0, 10), textcoords="offset points",
                        fontsize=6, ha="center", va="bottom", linespacing=1.0)
        ax.plot([], [], "s", mfc="none", color="goldenrod", label="target")
        ax.plot([], [], "o", color="tab:green", label="gaze, known depth")
        ax.plot([], [], "o", color="tab:red", label="gaze, assume 1 m")
        w, h = s.scene_lens.resolution
        ax.add_patch(Rectangle((0, 0), w, h, fill=False, color="grey", ls="--", label="image edge"))
        _image_axes(ax, s.scene_lens.resolution, f"{d:g} m board   (label: tag, then error known depth / assume 1 m)")
        ax.relim()
        ax.autoscale_view()
        x0, x1 = ax.get_xlim()
        y1, y0 = ax.get_ylim()
        ax.set_xlim(min(x0, 0) - 30, max(x1, w) + 30)
        ax.set_ylim(max(y1, h) + 30, min(y0, 0) - 40)  # image rows go down
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=4, fontsize=7)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def run_null_test(sim_root: Path, figures_root: Path, order: str = "full", rig: Rig = simulator.RIG_V1,
                  eye_lens: LensCalibration = simulator.EYE_LENS,
                  scene_lens: LensCalibration = simulator.SCENE_LENS) -> NullTestResult:
    name = f"{datetime.now():%Y-%m-%d_%H%M%S}_SIM_{order.replace('_', '')}"
    folder = simulator.simulate_session(Path(sim_root) / name, order=order, rig=rig, eye_lens=eye_lens,
                                        scene_lens=scene_lens)
    result = process_gaze(folder, SETTINGS)
    s = load_session(folder)
    run = result.folder
    gaze, truth = _rows(run / "gaze.csv"), _rows(folder / "truth.csv")
    out = Path(figures_root) / folder.name
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f for f in STEP_FIGURES]
    fig_eye_camera(s, _rows(folder / "processed" / SETTINGS.image_run / "ellipses.csv"), paths[0])
    worst_mm = fig_eyeball_fit(s, _rows(run / "eyeball.csv"), truth, paths[1])
    fig_gaze_rays(s, gaze, truth, paths[2])
    fig_gaze_vs_target(s, gaze, paths[3])
    view = save_3d_view(build_3d_view(folder, run), out)
    targets = [r for r in result.results if r["tag_id"] is not None]
    known = [r["error_known_depth_deg"] for r in targets]
    at_eye = [r["error_at_eye_deg"] for r in targets]
    return NullTestResult(folder, paths, max(e for e in known if e is not None),
                          max(e for e in at_eye if e is not None), worst_mm, view)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--order", choices=simulator.ORDERS, default="full")
    parser.add_argument("--calibration", type=Path, default=Path("calibration"),
                        help="folder with rig.json, eye_camera.json, scene_camera.json")
    a = parser.parse_args()
    cal = a.calibration
    r = run_null_test(Path("data/sim"), Path("figures"), a.order, rig=Rig.load(cal / "rig.json"),
                      eye_lens=LensCalibration.load(cal / "eye_camera.json"),
                      scene_lens=LensCalibration.load(cal / "scene_camera.json"))
    ok = r.worst_error_known_depth_deg <= 0.1 and r.worst_error_at_eye_deg <= 0.1 and r.worst_eyeball_centre_mm <= 0.5
    print(f"session {r.session}\nworst error: known depth {r.worst_error_known_depth_deg:.4f}°, "
          f"at the eye {r.worst_error_at_eye_deg:.4f}°, eyeball centre {r.worst_eyeball_centre_mm:.4f} mm"
          f"  -> {'PASS' if ok else 'FAIL'} (limits 0.1°, 0.5 mm)")
    for p in [*r.figures, r.view_3d]:
        print(f"  {p}")


if __name__ == "__main__":
    main()
