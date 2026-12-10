"""Simulator v1 (PRD 04, issue #9, DECISIONS 112): a virtual copy of the rig and the
recording, written as a session that the real processing reads.

    uv run simulate-session                       # full recording, rig + lenses from calibration/
    uv run process-session data/sim/<session> --no-refraction

It never draws images (DECISIONS 9). It writes what the image stages would have
written for a perfect eye and perfect cameras, in processed/images_undistort-on/:
  ellipses.csv  the exact pupil ellipse the eye camera sees, every eye frame
  tags.csv      the exact corners of the board's tags, every scene frame
and next to the session files:
  truth.csv     per eye frame: the true eyeball centre, optical axis, line of sight
                and the target being looked at, all in scene-camera mm
With --video it also draws eye.mkv and scene.mkv, for watching only (DECISIONS 118).

v1 has no cornea, so it is processed with refraction off (findings F2).
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np

from et_core.kappa import direction, fick_angles
from et_core.lens import LensCalibration
from et_core.named_types import Camera, PointMM, Times
from et_core.protocol import (GRID_HALF_ANGLE_DEG, HOLD_S, WARM_UP_S, Target, recording_order, solo_1m_protocol,
                              solo_protocol)
from et_core.rig import Rig
from et_core.rig_geometry import RigGeometry
from et_core.session import Segment, SessionFilesWriter
from et_core.synthetic import SyntheticEye
from et_core.tag_geometry import TagPrint, TagSizes
from et_sim.drawing import VideoFile, eye_image, scene_image

EYE_FPS, SCENE_FPS = 30.0, 20.0
GAP_S = 1.0  # between steps: reading the next instruction (already looking at the next target)
WARM_UP_RANGE_DEG = 20.0  # look-around: random gaze within ± this of straight ahead
IRIS_RADIUS_MM = 11.7 / 2  # Rüfer 2005 (issue #47)
PUPIL_CYCLE_S = 60.0  # issue #47: one slow swing of the pupil's size
FIXATION_S = 0.8  # warm-up patterns: how long each point is looked at (issue #45)
CORNERS_DEG = ((-15.0, -10.0), (15.0, -10.0), (15.0, 10.0), (-15.0, 10.0))  # a board's corners, (h, v) Fick degrees
WARM_UP_PATTERNS = ("random", "corners", "corners + centre", "corners + eye camera", "wide sweep")


def warm_up_angles(pattern: str, times: np.ndarray, rng: np.random.Generator,
                   camera_deg: tuple[float, float] = (0.0, 0.0)) -> np.ndarray:
    """(h, v) Fick angles of the line of sight for each warm-up frame (issue #45, decision 319): "random" is a new
    random gaze within ±20° every frame (today's simulation); the others fixate points in turn for FIXATION_S each,
    with 0.5° of jitter: a board's corners, the corners and the centre, the corners and the eye camera, or random
    points within ±30°."""
    if pattern == "random":
        return rng.uniform(-WARM_UP_RANGE_DEG, WARM_UP_RANGE_DEG, size=(len(times), 2))
    points = {"corners": list(CORNERS_DEG), "corners + centre": [*CORNERS_DEG, (0.0, 0.0)],
              "corners + eye camera": [*CORNERS_DEG, camera_deg]}.get(pattern)
    n_fix = int(np.ceil((times[-1] - times[0] + 1e-9) / FIXATION_S)) + 1 if len(times) else 0
    if points is None:  # wide sweep
        if pattern != "wide sweep":
            raise ValueError(f"unknown warm-up pattern {pattern!r}: use one of {WARM_UP_PATTERNS}")
        fix = rng.uniform(-30.0, 30.0, size=(n_fix, 2))
    else:
        fix = np.array([points[i % len(points)] for i in range(n_fix)], float)
    idx = ((times - (times[0] if len(times) else 0.0)) // FIXATION_S).astype(int)
    return fix[idx] + rng.normal(0.0, 0.5, size=(len(times), 2))
# where pye3d put the eyeball in the 13 Nov session, eye-camera mm (DECISIONS 112); re-measure after moving the eye
EYE_IN_EYE_CAMERA_MM: tuple[float, float, float] = (3.1, 1.2, 40.8)
TAG_MM_PER_M = 80.0  # simulated tags scale with distance: 80 mm on the 1 m board
IMAGE_RUN = "images_undistort-on"
# S01's eye as measured on the final pipeline (decision 399): median of the iris-based eyeball and of kappa over S01's
# five sessions (#43, decision 428). Before: pye3d's fixed eyeball on the 7 pilot runs, (5.3, -0.7, 31.4) mm and
# (-2.26, -1.96)° (DECISIONS 213), which pye3d had misplaced (F37-F38).
S01_EYE_MM: tuple[float, float, float] = (4.2, -3.8, 83.1)
S01_KAPPA_DEG: tuple[float, float] = (-3.61, -0.50)
SCENE_RECORD_RESOLUTION = (1280, 720)  # the scene camera records at 720p, its lens scaled from 1080p (DECISIONS 141)
Order = Literal["full", "solo_1m", "solo_full"]  # which recording to simulate
ORDERS: tuple[Order, ...] = ("full", "solo_1m", "solo_full")  # full: the old 0.5-1-2-3 m order; solo_full: the real 1-2-3 m run

# fixed values for tests: rig v1 as measured on 13 Nov, the real lens K's without distortion
RIG_V1 = Rig(scene_pivot_from_eye_pivot_mm=(29.5, -250.0, 1.684), eye_camera_tilt_deg=40.0, scene_camera_tilt_deg=0.0,
             eye_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75), scene_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75))
EYE_LENS = LensCalibration((640, 480), np.array([[773.8, 0, 286.9], [0, 775.8, 283.3], [0, 0, 1]]), np.zeros(5), 0.0)
SCENE_LENS = LensCalibration((640, 480), np.array([[680.9, 0, 309.6], [0, 680.2, 247.1], [0, 0, 1]]), np.zeros(5), 0.0)


def target_in_scene_frame(target: Target) -> PointMM:
    """A flat board facing the scene camera, centred on its view (DECISIONS 112):
    neighbouring targets d × tan(±15°) apart (±10° at 3 m)."""
    d = target.distance_m * 1000.0
    s = d * np.tan(np.radians(GRID_HALF_ANGLE_DEG[target.distance_m]))
    return np.array([(target.grid_pos % 3 - 1) * s, (target.grid_pos // 3 - 1) * s, d])


def rig_with_scene_offset(rig: Rig, eye_centre_mm: tuple[float, float, float],
                          offset_mm: tuple[float, float, float]) -> Rig:
    """The rig with the scene camera moved so that it sits at `offset_mm` from the eyeball centre, in the scene
    camera's frame (x right, y down, z forward): (0, −195, 0) = straight above the eyeball (#32, DECISIONS 270)."""
    geo = RigGeometry.from_rig(rig)
    want = geo.eye_to_rig(np.asarray(eye_centre_mm, float)) + geo.scene_R @ np.asarray(offset_mm, float)
    pivot = want - geo.scene_R @ np.asarray(rig.scene_pivot_to_lens_tip_mm, float)
    return replace(rig, scene_pivot_from_eye_pivot_mm=(float(pivot[0]), float(pivot[1]), float(pivot[2])))


def _steps(order: str) -> list[tuple[Target | None, bool, float]]:
    """(target or None for a warm-up, is it the calibration target, seconds) per step."""
    if order == "solo_1m":
        return [(st.target, st.is_calibration, st.duration_s) for st in solo_1m_protocol()]
    if order == "solo_full":  # board changes are not saved in a recording, so not simulated either
        return [(st.target, st.is_calibration, st.duration_s) for st in solo_protocol() if st.board_change_m is None]
    if order == "full":
        warm_up: list[tuple[Target | None, bool, float]] = [(None, False, WARM_UP_S)]
        return warm_up + [(t, cal, HOLD_S) for t, cal in recording_order()]
    raise ValueError(f"order must be one of {ORDERS}")


def simulate_session(folder: Path, order: str = "full", rig: Rig = RIG_V1, eye_lens: LensCalibration = EYE_LENS,
                     scene_lens: LensCalibration = SCENE_LENS,
                     eye_centre_mm: tuple[float, float, float] = EYE_IN_EYE_CAMERA_MM,
                     kappa_deg: tuple[float, float] = (5.0, 1.5), seed: int = 0, video: bool = False,
                     subject: str = "SIM", warm_up: str = "random", head_drift_mm_per_s: float = 0.0,
                     pupil_radius_range_mm: tuple[float, float] | None = None) -> Path:
    """video: also write drawn eye.mkv and scene.mkv, for watching only (DECISIONS 118).
    head_drift_mm_per_s: small head movements on the chin rest (issue #46, decision 349): the eyeball wanders as a
    random walk (this many mm per √s, eye-camera frame); truth.csv gives its position on every frame.
    pupil_radius_range_mm: the pupil changes size (issue #47, decision 358): a slow swing between the two radii (one
    cycle per PUPIL_CYCLE_S); default a fixed 2 mm. The iris (IRIS_RADIUS_MM, same plane) is written on every frame
    in EllSeg's iris columns."""
    folder = Path(folder)
    geo = RigGeometry.from_rig(rig)
    eye = SyntheticEye(centre_mm=(float(eye_centre_mm[0]), float(eye_centre_mm[1]), float(eye_centre_mm[2])))
    eye_rig = geo.eye_to_rig(np.asarray(eye_centre_mm, float))
    rng = np.random.default_rng(seed)

    # timeline: each step = gap + hold, like a recording
    steps, segments, t = _steps(order), [], 0.0
    for i, (target, cal, dur) in enumerate(steps):
        t += GAP_S
        segments.append(Segment(i, target.tag_id if target else None, target.grid_pos if target else None,
                                target.distance_m if target else None, cal, t, t + dur))
        t += dur
    end = t + GAP_S

    def looking_at(time: float) -> Target | None:
        """The current step's target, or in a gap the next one's. None = warm-up."""
        for (target, _, _), seg in zip(steps, segments):
            if time < seg.end:
                return target
        return None

    eye_t = np.arange(0, end, 1 / EYE_FPS)
    scene_t = np.arange(0, end, 1 / SCENE_FPS) + 0.007  # the cameras aren't in step
    to_camera = geo.eye_origin - eye_rig  # the eye camera's lens, seen from the eyeball (rig frame)
    warm_angles = warm_up_angles(warm_up, eye_t, rng, tuple(float(a) for a in fick_angles(to_camera)))  # type: ignore[arg-type]
    kh, kv = kappa_deg
    eye_scene = geo.rig_to_scene(eye_rig)
    drift = np.zeros((len(eye_t), 3))
    if head_drift_mm_per_s:  # its own random stream, so the default simulation is unchanged
        steps_mm = np.random.default_rng(seed + 7919).normal(
            0.0, head_drift_mm_per_s * np.sqrt(np.diff(eye_t, prepend=eye_t[0])[:, None]), (len(eye_t), 3))
        drift = np.cumsum(steps_mm, axis=0)

    distances = sorted({t.distance_m for t, _, _ in steps if t is not None})
    tag_sizes = TagSizes([TagPrint([Target(d, p).tag_id for p in range(9)], TAG_MM_PER_M * d, TAG_MM_PER_M * d,
                                   "simulated") for d in distances])
    with SessionFilesWriter(folder, info={"subject": subject, "eye": "right", "protocol": order, "simulated": True,
                                          "kappa_deg": list(kappa_deg), "eye_in_eye_camera_mm": list(eye_centre_mm),
                                          "clock": "simulated seconds"}) as w:
        w.save_setup(rig, eye_lens, scene_lens, tag_sizes)
        w.save_segments(segments)
        cam_times: tuple[tuple[Camera, Times], ...] = (("eye", eye_t), ("scene", scene_t))
        for cam, times in cam_times:
            for x in times:
                w.add_time(cam, float(x))

    image_dir = folder / "processed" / IMAGE_RUN
    image_dir.mkdir(parents=True)
    (image_dir / "info.json").write_text(json.dumps({"undistort": True, "simulated": True}))
    with (open(image_dir / "ellipses.csv", "w", newline="") as fe, open(folder / "truth.csv", "w", newline="") as ft):
        ell, truth = csv.writer(fe), csv.writer(ft)
        ell.writerow(["frame", "t", "found", "cx", "cy", "major", "minor", "angle", "confidence",
                      "iris_cx", "iris_cy", "iris_major", "iris_minor", "iris_angle"])
        truth.writerow(["frame", "t", "looking_at_tag", "eye_x", "eye_y", "eye_z", "optical_x", "optical_y",
                        "optical_z", "sight_x", "sight_y", "sight_z", "target_x", "target_y", "target_z"])
        eye_video = VideoFile(folder / "eye.mkv", eye_lens.resolution) if video else None
        for i, ti in enumerate(eye_t):
            target = looking_at(ti)
            if head_drift_mm_per_s:  # the eyeball moved by the head (issue #46)
                centre_i = np.asarray(eye_centre_mm, float) + drift[i]
                eye = SyntheticEye(centre_mm=(float(centre_i[0]), float(centre_i[1]), float(centre_i[2])))
                eye_rig = geo.eye_to_rig(centre_i)
                eye_scene = geo.rig_to_scene(eye_rig)
            if target is None:  # warm-up: varied gaze around straight ahead
                sight_rig, target_s = direction(*warm_angles[i]), None
            else:
                target_s = target_in_scene_frame(target)
                sight_rig = geo.scene_origin + geo.scene_R @ target_s - eye_rig
            h, v = fick_angles(sight_rig)
            optical_rig = direction(h - kh, v - kv)  # the eyeball points kappa away from the line of sight
            optical_cam = geo.eye_R.T @ optical_rig
            pupil = np.asarray(eye.centre_mm) + eye.pupil_distance_mm * optical_cam
            if optical_cam @ -pupil <= 0:  # pupil turned away from the eye camera
                e = None
                ell.writerow([i, repr(float(ti)), False, "", "", "", "", "", 0.0, "", "", "", "", ""])
            else:
                if pupil_radius_range_mm is not None:  # the pupil changes size (issue #47)
                    lo, hi = pupil_radius_range_mm
                    r_i = lo + (hi - lo) * (0.5 - 0.5 * np.cos(2 * np.pi * (ti - eye_t[0]) / PUPIL_CYCLE_S))
                    eye = SyntheticEye(centre_mm=eye.centre_mm, pupil_radius_mm=float(r_i))
                e = eye.ellipse(optical_cam, eye_lens)
                iris = SyntheticEye(centre_mm=eye.centre_mm, pupil_radius_mm=IRIS_RADIUS_MM).ellipse(optical_cam, eye_lens)
                ell.writerow([i, repr(float(ti)), True, *e.center, e.major, e.minor, e.angle, 1.0,
                              *iris.center, iris.major, iris.minor, iris.angle])
            if eye_video:
                eye_video.write(eye_image(eye.centre_mm, optical_cam, e, eye_lens))
            sight_s = geo.rig_dir_to_scene(sight_rig / np.linalg.norm(sight_rig))
            truth.writerow([i, repr(float(ti)), "" if target is None else target.tag_id, *eye_scene,
                            *geo.rig_dir_to_scene(optical_rig), *sight_s,
                            *(["", "", ""] if target_s is None else target_s)])
        if eye_video:
            eye_video.close()

    with open(image_dir / "tags.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["frame", "t", "tag_id", "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3"])
        scene_video = VideoFile(folder / "scene.mkv", scene_lens.resolution) if video else None
        for i, ti in enumerate(scene_t):
            target = looking_at(ti)
            board = target.distance_m if target else 1.0  # the board in place
            h = TAG_MM_PER_M * board / 2
            seen = {}
            for pos in range(9):
                c = target_in_scene_frame(Target(board, pos))
                corners = c + np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]])
                px = (scene_lens.K @ (corners / corners[:, 2:]).T).T[:, :2]
                seen[Target(board, pos).tag_id] = px
                out.writerow([i, repr(float(ti)), Target(board, pos).tag_id, *px.ravel()])
            if scene_video:
                scene_video.write(scene_image(seen, scene_lens))
        if scene_video:
            scene_video.close()
    return folder


def simulate_current_rig(folder: Path, calibration: Path = Path("calibration"), **kwargs) -> Path:
    """Today's rig: calibration/rig.json and both lenses (the scene lens scaled to 720p, as recorded),
    the real solo 1-2-3 m protocol, and S01's measured eye and kappa unless given (DECISIONS 213)."""
    cal = Path(calibration)
    scene = LensCalibration.load(cal / "scene_camera.json")
    if tuple(scene.resolution) != SCENE_RECORD_RESOLUTION:
        scene = scene.scaled_to(SCENE_RECORD_RESOLUTION)
    kwargs.setdefault("order", "solo_full")
    kwargs.setdefault("eye_centre_mm", S01_EYE_MM)
    kwargs.setdefault("kappa_deg", S01_KAPPA_DEG)
    return simulate_session(folder, rig=Rig.load(cal / "rig.json"), eye_lens=LensCalibration.load(cal / "eye_camera.json"),
                            scene_lens=scene, **kwargs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--order", choices=ORDERS, default="solo_full",
                        help="solo_full: the real 1-2-3 m run (default); full: the old 0.5-1-2-3 m order")
    parser.add_argument("--calibration", type=Path, default=Path("calibration"),
                        help="folder with rig.json, eye_camera.json, scene_camera.json (today's rig)")
    parser.add_argument("--eye-mm", type=float, nargs=3, default=S01_EYE_MM,
                        help="eyeball centre in eye-camera mm (x right, y down, z out of the lens); default: S01's")
    parser.add_argument("--kappa", type=float, nargs=2, default=S01_KAPPA_DEG,
                        help="horizontal, vertical (deg); default: S01's")
    parser.add_argument("--out", type=Path, default=Path("data/sim"))
    parser.add_argument("--video", action="store_true",
                        help="also draw eye.mkv and scene.mkv (for watching; gives a gaze.mp4 when processed)")
    a = parser.parse_args()
    suffix = {"solo_full": "full", "full": "oldfull", "solo_1m": "solo1m"}[a.order]  # as a recording's folder
    name = f"{datetime.now():%Y-%m-%d_%H%M%S}_SIM_{suffix}"
    folder = simulate_current_rig(a.out / name, a.calibration, order=a.order, eye_centre_mm=tuple(a.eye_mm),
                                  kappa_deg=tuple(a.kappa), video=a.video)
    print(f"wrote {folder}\nnext: uv run process-session {folder} --no-refraction")


if __name__ == "__main__":
    main()
