"""The gaze stage of processing (issue #4, PRD 03, DECISIONS 98-105): shared by real
and simulated sessions (PRD 04).

  in:  processed/images_undistort-<on|off>/ellipses.csv and tags.csv
       (real: et_real.image_stages from the video; simulated: written by et_sim)
  out: processed/<run>/: gaze.csv (per frame on a target), results.csv (per target), kappa.json,
       settings.json, eyeball.csv (pye3d's eyeball centre on every kept frame, warm-up included)

  ellipses + tags -> pye3d -> kappa -> rig -> both depths -> errors

Split in two (DECISIONS 123): track_eye (pye3d and target positions, slow, once)
and evaluate (kappa onwards, fast, in memory, writes nothing), so the knobs, errors
put in on purpose after pye3d, can be moved live in the explorer (ADR 0007).

Frames: the eye frame is the clock; each gets the target of the step it falls in.
Coordinates: rig frame for kappa, scene-camera frame for the gaze points and the
main error (ADR 0002, 0003).
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from et_core.ellipse import Ellipse
from et_core.error import (
    error_at_eye,
    error_at_scene_camera,
    gaze_point_at_depth,
    per_window_median,
)
from et_core.eye_model import EyeModel
from et_core.kappa import Kappa
from et_core.pupil_checks import failed_check
from et_core.rig_geometry import RigGeometry
from et_core.session import Session, load_session
from et_core.tag_geometry import tag_position

SETTLE_S = 0.5  # the eye is still settling right after Space (PRD 03)
ASSUMED_DEPTH_MM = 1000.0  # the calibration target's distance (DECISIONS 51)


@dataclass(frozen=True)
class Knobs:
    """Errors put in on purpose, after pye3d (DECISIONS 123, issue #10). All off by default."""

    eyeball_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)  # added to pye3d's eyeball, level rig frame
    eyeball_offset_before_kappa: bool = True  # True: the kappa fit sees it (real); False: the raw error
    kappa_error_deg: tuple[float, float] = (0.0, 0.0)  # added to the fitted kappa (horizontal, vertical)
    scene_camera_offset_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)  # added to the rig's scene pivot
    scene_camera_tilt_error_deg: float = 0.0  # added to the rig's scene camera tilt

    @property
    def is_off(self) -> bool:
        return self == Knobs(eyeball_offset_before_kappa=self.eyeball_offset_before_kappa)

    @property
    def name(self) -> str:
        """Run-folder suffix, e.g. "_knob-eyeball2,0,0-afterkappa_knob-kappa0.5,0"; "" when off."""
        def v(xs):
            return ",".join(f"{x:g}" for x in xs)
        parts = []
        if self.eyeball_offset_mm != (0.0, 0.0, 0.0):
            parts.append(f"eyeball{v(self.eyeball_offset_mm)}" + ("" if self.eyeball_offset_before_kappa
                                                                   else "-afterkappa"))
        if self.kappa_error_deg != (0.0, 0.0):
            parts.append(f"kappa{v(self.kappa_error_deg)}")
        if self.scene_camera_offset_mm != (0.0, 0.0, 0.0):
            parts.append(f"scenecam{v(self.scene_camera_offset_mm)}")
        if self.scene_camera_tilt_error_deg:
            parts.append(f"scenetilt{self.scene_camera_tilt_error_deg:g}")
        return "".join(f"_knob-{p}" for p in parts)


KNOB_HELP = ("an error put in on purpose, after pye3d (issue #10); repeatable: eyeball=X,Y,Z (mm, level rig "
             "frame: right, down, forward), kappa=H,V (deg), scenecam=X,Y,Z (mm), scenetilt=DEG")


def parse_knobs(specs: list[str], eyeball_after_kappa: bool = False) -> Knobs:
    """`--knob` values, e.g. ["eyeball=2,0,0", "kappa=0.5,0"], as Knobs."""
    fields = {"eyeball": ("eyeball_offset_mm", 3), "kappa": ("kappa_error_deg", 2),
              "scenecam": ("scene_camera_offset_mm", 3), "scenetilt": ("scene_camera_tilt_error_deg", 1)}
    values: dict = {"eyeball_offset_before_kappa": not eyeball_after_kappa}
    for spec in specs:
        name, _, raw = spec.partition("=")
        if name not in fields:
            raise ValueError(f"unknown knob {name!r}: use one of {', '.join(fields)}")
        field, n = fields[name]
        nums = tuple(float(x) for x in raw.split(","))
        if len(nums) != n:
            raise ValueError(f"knob {name} takes {n} number(s), got {raw!r}")
        values[field] = nums[0] if n == 1 else nums
    return Knobs(**values)


@dataclass(frozen=True)
class GazeSettings:
    refraction: bool = True  # DECISIONS 102
    lens_centre_correction: bool = True
    square_pixel_correction: bool = True  # DECISIONS 106
    undistort: bool = True  # DECISIONS 105
    eye_crop: bool = True  # EllSeg on a crop around the eye (DECISIONS 143)
    min_confidence: float = 0.8  # DECISIONS 99
    check_darker: bool = True  # drop pupils not darker than around them (DECISIONS 145)
    check_size: bool = True  # drop pupils more than half the iris's width (DECISIONS 145)
    fixed_eyeball: bool = True  # eyeball fixed after the first warm-up, gaze from ellipse shape (DECISIONS 150)
    knobs: Knobs = Knobs()  # errors put in on purpose (issue #10)

    @property
    def run_name(self) -> str:
        return (f"{'pye3d' if self.refraction else 'swirski'}_lenscentre-{'on' if self.lens_centre_correction else 'off'}"
                f"_undistort-{'on' if self.undistort else 'off'}"
                + ("" if self.square_pixel_correction else "_squarepx-off") + ("" if self.eye_crop else "_crop-off")
                + ("" if self.check_darker else "_darker-off") + ("" if self.check_size else "_size-off")
                + ("" if self.fixed_eyeball else "_fixed-off")
                + self.knobs.name)

    @property
    def image_run(self) -> str:
        return f"images_undistort-{'on' if self.undistort else 'off'}" + ("" if self.eye_crop else "_crop-off")


@dataclass
class GazeResult:
    folder: Path
    kappa: Kappa
    results: list[dict]


@dataclass
class EyeTrack:
    """The slow part of the gaze stage, done once: pye3d on every frame (eye-camera
    frame, as pye3d gives it) and each target's position (scene-camera frame, from
    its tag). Everything the knobs act on comes after this (DECISIONS 123)."""

    session: Session
    settings: GazeSettings
    frames: list[dict]  # frame, t, kept, and if kept: warmed_up, eye_cam, optical_cam, ellipse
    targets: dict[int, np.ndarray | None]  # step -> median tag position, scene mm
    tag_seen: dict[int, tuple[int, int]]  # step -> (frames the tag was seen, scene frames)


@dataclass
class Evaluation:
    """The fast part, in memory: kappa, gaze points and errors for one set of knobs."""

    kappa: Kappa
    gaze_rows: list[dict]
    results: list[dict]
    eyeball_rows: list[dict]
    cal_frames: int


def _read_ellipses(path: Path):
    with open(path, newline="") as f:
        return [r for r in csv.DictReader(f)]


def _read_tags(path: Path) -> list[tuple[float, int, np.ndarray]]:
    with open(path, newline="") as f:
        return [(float(r["t"]), int(r["tag_id"]),
                 np.array([float(r[f"{a}{i}"]) for i in range(4) for a in "xy"]).reshape(4, 2))
                for r in csv.DictReader(f)]


def track_eye(folder: Path, settings: GazeSettings = GazeSettings()) -> EyeTrack:
    folder = Path(folder)
    s = load_session(folder)
    if s.rig is None:
        raise SystemExit(f"Rig file not usable: {s.rig_problem}")
    if s.tag_sizes is None:
        raise SystemExit(f"No tags.json in {folder}: copy calibration/tags.json in with the measured sizes.")
    images = folder / "processed" / settings.image_run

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
    # chin rest: the eyeball is fixed once the first warm-up is over (DECISIONS 150)
    fix_at = next((g.end for g in s.segments if g.tag_id is None), None) if settings.fixed_eyeball else None
    frames = []
    for r in _read_ellipses(images / "ellipses.csv"):
        t = float(r["t"])
        if fix_at is not None and t >= fix_at and not model.eyeball_fixed:
            model.fix_eyeball()
        def measure(key):
            v = r.get(key, "")
            return None if v in ("", None) else float(v)

        drop = "low_confidence" if r["found"] != "True" else failed_check(
            float(r["confidence"]), measure("contrast"), measure("size_ratio"), settings.min_confidence,
            settings.check_darker, settings.check_size)
        kept = drop is None
        row = {"frame": int(r["frame"]), "t": t, "kept": kept, "drop": drop}
        if kept:
            e = Ellipse((float(r["cx"]), float(r["cy"])), float(r["major"]), float(r["minor"]), float(r["angle"]))
            est = model.update(e, t, confidence=1.0)
            row |= {"warmed_up": est.warmed_up, "eye_cam": np.asarray(est.eyeball_centre_mm, float),
                    "optical_cam": np.asarray(est.gaze_direction, float), "ellipse": e}
        frames.append(row)
    return EyeTrack(s, settings, frames, targets, tag_seen)


def evaluate(track: EyeTrack, knobs: Knobs = Knobs()) -> Evaluation:
    """Kappa, gaze points and errors with the knobs applied. Writes nothing."""
    s, targets = track.session, track.targets
    rig = s.rig
    if knobs.scene_camera_offset_mm != (0.0, 0.0, 0.0) or knobs.scene_camera_tilt_error_deg:
        rig = replace(rig, scene_pivot_from_eye_pivot_mm=tuple(
            np.add(rig.scene_pivot_from_eye_pivot_mm, knobs.scene_camera_offset_mm)),
            scene_camera_tilt_deg=rig.scene_camera_tilt_deg + knobs.scene_camera_tilt_error_deg)
    geo = RigGeometry.from_rig(rig)
    offset = np.asarray(knobs.eyeball_offset_mm, float)

    def step_of(t: float):
        return next((g for g in s.segments if g.start <= t < g.end), None)

    frames = []
    for f in track.frames:
        row = {"frame": f["frame"], "t": f["t"], "kept": f["kept"], "drop": f.get("drop"), "seg": step_of(f["t"])}
        if f["kept"]:
            eye_rig = geo.eye_to_rig(f["eye_cam"])
            row |= {"warmed_up": f["warmed_up"], "eye_true_rig": eye_rig, "eye_rig": eye_rig + offset,
                    "optical_rig": geo.eye_dir_to_rig(f["optical_cam"])}
        frames.append(row)

    # kappa from the calibration target, after settling (DECISIONS 100); the eyeball offset is
    # seen by the fit (what really happens) unless switched to after it (DECISIONS 123)
    cal = next(g for g in s.segments if g.is_calibration)
    if targets.get(cal.step) is None:
        raise SystemExit("The calibration target's tag was never seen: kappa can't be measured.")
    cal_target_rig = geo.scene_origin + geo.scene_R @ targets[cal.step]
    cal_rows = [r for r in frames if r["kept"] and r.get("warmed_up") and r["seg"] is cal
                and r["t"] >= cal.start + SETTLE_S]
    eye_for_fit = "eye_rig" if knobs.eyeball_offset_before_kappa else "eye_true_rig"
    fitted = Kappa.fit([r["optical_rig"] for r in cal_rows], [cal_target_rig - r[eye_for_fit] for r in cal_rows])
    kappa = Kappa(fitted.horizontal_deg + knobs.kappa_error_deg[0], fitted.vertical_deg + knobs.kappa_error_deg[1])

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
               "dropped_low_confidence": sum(r["drop"] == "low_confidence" for r in in_seg),
               "dropped_not_darker": sum(r["drop"] == "not_darker" for r in in_seg),
               "dropped_too_big": sum(r["drop"] == "too_big" for r in in_seg)}
        if seg.tag_id is not None:
            seen, total = track.tag_seen[seg.step]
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

    eyeball_rows = []
    for row in frames:
        if row["kept"]:
            e = geo.rig_to_scene(row["eye_rig"])
            eyeball_rows.append({"frame": row["frame"], "t": row["t"], "warmed_up": row["warmed_up"],
                                 "eye_x": e[0], "eye_y": e[1], "eye_z": e[2]})
    return Evaluation(kappa, gaze_rows, results, eyeball_rows, len(cal_rows))


def process_gaze(folder: Path, settings: GazeSettings = GazeSettings()) -> GazeResult:
    """track_eye + evaluate with the settings' knobs, saved in processed/<run>/."""
    folder = Path(folder)
    ev = evaluate(track_eye(folder, settings), settings.knobs)
    out_dir = folder / "processed" / settings.run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(out_dir / "eyeball.csv", ev.eyeball_rows)
    _write_csv(out_dir / "gaze.csv", ev.gaze_rows)
    _write_csv(out_dir / "results.csv", ev.results)
    (out_dir / "kappa.json").write_text(json.dumps({**ev.kappa.as_dict(), "fitted_on_frames": ev.cal_frames,
                                                    "frame": "Fick angles in the level rig frame (DECISIONS 100)"},
                                                   indent=2))
    (out_dir / "settings.json").write_text(json.dumps({**asdict(settings), "settle_s": SETTLE_S,
                                                       "assumed_depth_mm": ASSUMED_DEPTH_MM}, indent=2))
    return GazeResult(out_dir, ev.kappa, ev.results)


def _write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in keys})
