"""Processing a session into an error per target (issue #4, PRD 03, DECISIONS 98-105).

Stages (each saves its output in <session>/processed/):
  1. images: undistort -> EllSeg (eye) -> ellipses.csv; undistort -> tags (scene) -> tags.csv
     in processed/images_undistort-<on|off>/            (et_real.image_stages)
  2. gaze:   ellipses + tags -> pye3d -> kappa -> rig -> both depths -> errors
     in processed/<run>/: gaze.csv (per frame), results.csv (per target), kappa.json, settings.json

Frames: the eye frame is the clock; each gets the target of the step it falls in.
Coordinates: rig frame for kappa, scene-camera frame for the gaze points and the
main error (ADR 0002, 0003).
"""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from et_core.ellipse import Ellipse
from et_core.error import error_at_eye, error_at_scene_camera, gaze_point_at_depth, per_window_median
from et_core.eye_model import EyeModel
from et_core.kappa import Kappa
from et_core.rig_geometry import RigGeometry
from et_real.session import load_session
from et_real.tags import tag_position

SETTLE_S = 0.5  # the eye is still settling right after Space (PRD 03)
ASSUMED_DEPTH_MM = 1000.0  # the calibration target's distance (DECISIONS 51)


@dataclass(frozen=True)
class GazeSettings:
    refraction: bool = True  # DECISIONS 102
    lens_centre_correction: bool = True
    square_pixel_correction: bool = True  # DECISIONS 106
    undistort: bool = True  # DECISIONS 105
    min_confidence: float = 0.8  # DECISIONS 99

    @property
    def run_name(self) -> str:
        return (f"{'pye3d' if self.refraction else 'swirski'}_lenscentre-{'on' if self.lens_centre_correction else 'off'}"
                f"_undistort-{'on' if self.undistort else 'off'}"
                + ("" if self.square_pixel_correction else "_squarepx-off"))

    @property
    def image_run(self) -> str:
        return f"images_undistort-{'on' if self.undistort else 'off'}"


@dataclass
class GazeResult:
    folder: Path
    kappa: Kappa
    results: list[dict]


def _read_ellipses(path: Path):
    with open(path, newline="") as f:
        return [r for r in csv.DictReader(f)]


def _read_tags(path: Path) -> list[tuple[float, int, np.ndarray]]:
    with open(path, newline="") as f:
        return [(float(r["t"]), int(r["tag_id"]),
                 np.array([float(r[f"{a}{i}"]) for i in range(4) for a in "xy"]).reshape(4, 2))
                for r in csv.DictReader(f)]


def process_gaze(folder: Path, settings: GazeSettings = GazeSettings()) -> GazeResult:
    folder = Path(folder)
    s = load_session(folder)
    if s.rig is None:
        raise SystemExit(f"Rig file not usable: {s.rig_problem}")
    if s.tag_sizes is None:
        raise SystemExit(f"No tags.json in {folder}: copy calibration/tags.json in with the measured sizes.")
    images = folder / "processed" / settings.image_run
    geo = RigGeometry.from_rig(s.rig)
    out_dir = folder / "processed" / settings.run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # where each target is: median tag position over its step, scene frame (DECISIONS 101)
    scene_dist = None if settings.undistort else s.scene_lens.distortion
    tags = _read_tags(images / "tags.csv")
    targets, tag_seen = {}, {}
    for seg in s.segments:
        if seg.tag_id is None:
            continue
        hits = [tag_position(c, s.scene_lens.K, scene_dist, s.tag_sizes.measured_mm(tid))
                for t, tid, c in tags if seg.start <= t < seg.end and tid == seg.tag_id]
        frames = sum(1 for t in s.timestamps["scene"] if seg.start <= t < seg.end)
        tag_seen[seg.step] = (len(hits), frames)
        targets[seg.step] = np.median(hits, axis=0) if hits else None

    # pye3d on every kept frame, in time order (warm-up first); confidence gate is ours (DECISIONS 99)
    model = EyeModel(s.eye_lens, refraction=settings.refraction, lens_centre_correction=settings.lens_centre_correction,
                     square_pixel_correction=settings.square_pixel_correction)
    frames = []
    for r in _read_ellipses(images / "ellipses.csv"):
        t = float(r["t"])
        kept = r["found"] == "True" and float(r["confidence"]) >= settings.min_confidence
        row = {"frame": int(r["frame"]), "t": t, "kept": kept}
        if kept:
            e = Ellipse((float(r["cx"]), float(r["cy"])), float(r["major"]), float(r["minor"]), float(r["angle"]))
            est = model.update(e, t, confidence=1.0)
            row |= {"warmed_up": est.warmed_up, "eye_rig": geo.eye_to_rig(est.eyeball_centre_mm),
                    "optical_rig": geo.eye_dir_to_rig(est.gaze_direction)}
        frames.append(row)

    def step_of(t: float):
        return next((g for g in s.segments if g.start <= t < g.end), None)

    for row in frames:
        row["seg"] = step_of(row["t"])

    # kappa from the calibration target, after settling (DECISIONS 100)
    cal = next(g for g in s.segments if g.is_calibration)
    if targets.get(cal.step) is None:
        raise SystemExit("The calibration target's tag was never seen: kappa can't be measured.")
    cal_target_rig = geo.scene_origin + geo.scene_R @ targets[cal.step]
    cal_rows = [r for r in frames if r["kept"] and r.get("warmed_up") and r["seg"] is cal
                and r["t"] >= cal.start + SETTLE_S]
    kappa = Kappa.fit([r["optical_rig"] for r in cal_rows], [cal_target_rig - r["eye_rig"] for r in cal_rows])

    # every frame on a target: line of sight, gaze points at both depths, errors
    gaze_rows = []
    for row in frames:
        seg = row["seg"]
        if not row["kept"] or not row.get("warmed_up") or seg is None or seg.tag_id is None or targets.get(seg.step) is None:
            continue
        target = targets[seg.step]
        eye_s = geo.rig_to_scene(row["eye_rig"])
        sight_s = geo.rig_dir_to_scene(kappa.apply(row["optical_rig"]))
        p_known = gaze_point_at_depth(eye_s, sight_s, target[2])
        p_1m = gaze_point_at_depth(eye_s, sight_s, ASSUMED_DEPTH_MM)
        gaze_rows.append({
            "frame": row["frame"], "t": row["t"], "step": seg.step, "tag_id": seg.tag_id,
            "eye_x": eye_s[0], "eye_y": eye_s[1], "eye_z": eye_s[2],
            "sight_x": sight_s[0], "sight_y": sight_s[1], "sight_z": sight_s[2],
            "target_x": target[0], "target_y": target[1], "target_z": target[2],
            "known_x": p_known[0], "known_y": p_known[1], "known_z": p_known[2],
            "assume1m_x": p_1m[0], "assume1m_y": p_1m[1], "assume1m_z": p_1m[2],
            "error_known_depth_deg": error_at_scene_camera(eye_s, sight_s, target, depth=target[2]),
            "error_assume_1m_deg": error_at_scene_camera(eye_s, sight_s, target, depth=ASSUMED_DEPTH_MM),
            "error_at_eye_deg": error_at_eye(eye_s, sight_s, target),
        })

    # per target: median after settling (DECISIONS 71), with every count reported
    results = []
    windows = {g.step: (g.start, g.end) for g in s.segments}
    t_g = np.array([g["t"] for g in gaze_rows])
    for seg in s.segments:
        in_seg = [r for r in frames if r["seg"] is seg]
        row = {"step": seg.step, "tag_id": seg.tag_id, "grid_pos": seg.grid_pos, "distance_m": seg.distance_m,
               "is_calibration": seg.is_calibration, "eye_frames": len(in_seg),
               "dropped_low_confidence": sum(not r["kept"] for r in in_seg)}
        if seg.tag_id is not None:
            seen, total = tag_seen[seg.step]
            row |= {"tag_seen_frames": seen, "scene_frames": total}
            tgt = targets[seg.step]
            row |= {"target_x": None if tgt is None else tgt[0], "target_y": None if tgt is None else tgt[1],
                    "target_z": None if tgt is None else tgt[2]}
            for key in ("error_known_depth_deg", "error_assume_1m_deg", "error_at_eye_deg"):
                vals = np.array([g[key] if g["step"] == seg.step else np.nan for g in gaze_rows])
                med, n = per_window_median(t_g, vals, {seg.step: windows[seg.step]}, SETTLE_S)[seg.step]
                row[key] = med
            row["frames_used"] = n
        results.append(row)

    _write_csv(out_dir / "gaze.csv", gaze_rows)
    _write_csv(out_dir / "results.csv", results)
    (out_dir / "kappa.json").write_text(json.dumps({**kappa.as_dict(), "fitted_on_frames": len(cal_rows),
                                                    "frame": "Fick angles in the level rig frame (DECISIONS 100)"},
                                                   indent=2))
    (out_dir / "settings.json").write_text(json.dumps({**asdict(settings), "settle_s": SETTLE_S,
                                                       "assumed_depth_mm": ASSUMED_DEPTH_MM}, indent=2))
    return GazeResult(out_dir, kappa, results)


def _write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in keys})


def main() -> None:
    import argparse

    from et_real.gaze_video import write_gaze_video
    from et_real.image_stages import image_run_dir, run_image_stages

    parser = argparse.ArgumentParser(description="Process a recorded session into an error per target (issue #4).")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--no-refraction", action="store_true", help="Świrski model (default: pye3d with refraction)")
    parser.add_argument("--no-lens-centre", action="store_true", help="turn off the lens-centre correction")
    parser.add_argument("--no-square-pixels", action="store_true", help="turn off the square-pixel correction")
    parser.add_argument("--no-undistort", action="store_true", help="skip lens undistortion")
    parser.add_argument("--min-confidence", type=float, default=0.8, help="drop EllSeg frames below this")
    parser.add_argument("--redo-images", action="store_true", help="re-run EllSeg and tag detection")
    parser.add_argument("--no-video", action="store_true", help="skip gaze.mp4")
    a = parser.parse_args()
    settings = GazeSettings(refraction=not a.no_refraction, lens_centre_correction=not a.no_lens_centre,
                            square_pixel_correction=not a.no_square_pixels, undistort=not a.no_undistort,
                            min_confidence=a.min_confidence)
    images = image_run_dir(a.folder, settings.undistort)
    if a.redo_images or not (images / "ellipses.csv").exists():
        print(f"Image stages (undistort {'on' if settings.undistort else 'off'}): EllSeg + tags ...")
        run_image_stages(a.folder, settings.undistort)
    result = process_gaze(a.folder, settings)
    print(f"\nRun {settings.run_name}: kappa {result.kappa.horizontal_deg:+.2f}° horizontal, "
          f"{result.kappa.vertical_deg:+.2f}° vertical")
    print(f"{'step':>4} {'tag':>4} {'error known':>12} {'assume 1 m':>11} {'at eye':>8} {'frames':>7} {'dropped':>8} {'tag seen':>9}")
    for r in result.results:
        if r["tag_id"] is None:
            print(f"{r['step']:>4} {'warm':>4} {'':>12} {'':>11} {'':>8} {'':>7} {r['dropped_low_confidence']:>4}/{r['eye_frames']:<3}")
            continue
        def f(x):
            return "   -" if x is None or x != x else f"{x:6.2f}°"
        print(f"{r['step']:>4} {r['tag_id']:>3}{'*' if r['is_calibration'] else ' '} {f(r['error_known_depth_deg']):>12} "
              f"{f(r['error_assume_1m_deg']):>11} {f(r['error_at_eye_deg']):>8} {r['frames_used']:>7} "
              f"{r['dropped_low_confidence']:>4}/{r['eye_frames']:<3} {r['tag_seen_frames']:>4}/{r['scene_frames']:<3}")
    print("  * calibration target: kappa is fitted to its median direction, so what is left is frame-to-frame scatter")
    print(f"  saved {result.folder}")
    if not a.no_video:
        video = write_gaze_video(a.folder, result.folder, images, settings.undistort, settings.min_confidence)
        print(f"  wrote {video}")
        if settings == GazeSettings():  # the default run also updates the session's watching copy
            shutil.copyfile(video, a.folder / "side_by_side.mp4")
            print(f"  updated {a.folder / 'side_by_side.mp4'} with the gaze")
