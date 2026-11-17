"""A synthetic session in the recording format, for testing the pipeline end to end
(PRD 03 testing, DECISIONS 98, 104). Also a start for the simulator (PRD 04).

It has no videos: like the simulator, it never draws eye images (DECISIONS 9). It
writes what the image stages would have written: `ellipses.csv` (pupil ellipses of
a perfect eye with a known kappa) and `tags.csv` (the corners of each target's tag
as a perfect scene camera sees them), in processed/images_undistort-on/.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from et_core.kappa import direction, fick_angles
from et_core.lens import LensCalibration
from et_core.rig import Rig
from et_core.rig_geometry import RigGeometry
from et_core.synthetic import SyntheticEye
from et_real.guide import Segment
from et_real.protocol import solo_1m_protocol
from et_real.session import SessionWriter
from et_real.tags import TagPrint, TagSizes

EYE_FPS, SCENE_FPS = 30.0, 20.0
GAP_S = 1.0  # between steps: reading the next instruction (already looking at the next target)
GRID_SPACING_MM = 230.0  # 1 m board, ~23 cm centre to centre (DECISIONS 92)
EYE_IN_EYE_CAMERA_MM = (0.0, 0.0, 50.0)  # rig v1: ~5 cm in front of the eye camera
RIG_V1 = Rig(scene_pivot_from_eye_pivot_mm=(29.5, -250.0, 1.684), eye_camera_tilt_deg=40.0, scene_camera_tilt_deg=0.0,
             eye_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75), scene_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75))
EYE_LENS = LensCalibration((640, 480), np.array([[773.8, 0, 286.9], [0, 775.8, 283.3], [0, 0, 1]]), np.zeros(5), 0.0)
SCENE_LENS = LensCalibration((640, 480), np.array([[680.9, 0, 309.6], [0, 680.2, 247.1], [0, 0, 1]]), np.zeros(5), 0.0)
TAG_MM = 76.8
IMAGE_RUN = "images_undistort-on"


def target_in_scene_frame(grid_pos: int) -> np.ndarray:
    """The 1 m board facing the scene camera, centred on its lens axis."""
    return np.array([(grid_pos % 3 - 1) * GRID_SPACING_MM, (grid_pos // 3 - 1) * GRID_SPACING_MM, 1000.0])


def write_synthetic_session(folder: Path, kappa_deg=(5.0, 1.5), rig: Rig = RIG_V1, seed: int = 0) -> Path:
    folder = Path(folder)
    geo = RigGeometry.from_rig(rig)
    eye = SyntheticEye(centre_mm=EYE_IN_EYE_CAMERA_MM)
    eye_rig = geo.eye_to_rig(EYE_IN_EYE_CAMERA_MM)
    rng = np.random.default_rng(seed)

    # timeline: warm-up, then each step = gap + 2 s hold, like a recording
    steps, segments, t = solo_1m_protocol(), [], 0.0
    for i, step in enumerate(steps):
        t += GAP_S
        segments.append(Segment(i, step.target.tag_id if step.target else None,
                                step.target.grid_pos if step.target else None,
                                step.target.distance_m if step.target else None,
                                step.is_calibration, t, t + step.duration_s))
        t += step.duration_s
    end = t + GAP_S

    def looking_at(time: float) -> np.ndarray | None:
        """The target (rig frame) being looked at: the current step's, or the next one's in a gap."""
        for seg in segments:
            if time < seg.end:
                return None if seg.tag_id is None else geo.scene_origin + geo.scene_R @ target_in_scene_frame(
                    seg.grid_pos)
        return None

    eye_t = np.arange(0, end, 1 / EYE_FPS)
    scene_t = np.arange(0, end, 1 / SCENE_FPS) + 0.007  # the cameras aren't in step
    warm_angles = rng.uniform(-20, 20, size=(len(eye_t), 2))
    kh, kv = kappa_deg

    image_dir = folder / "processed" / IMAGE_RUN
    with SessionWriter(folder, info={"subject": "SYN", "eye": "right", "protocol": "solo_1m", "synthetic": True,
                                     "kappa_deg": list(kappa_deg), "clock": "synthetic seconds"}) as w:
        w.save_setup(rig, EYE_LENS, SCENE_LENS, TagSizes([TagPrint(list(range(9, 18)), 80.0, TAG_MM)]))
        w.save_segments(segments)
    for cam, times in (("eye", eye_t), ("scene", scene_t)):
        (folder / f"{cam}_frames.csv").write_text("frame,t\n" + "".join(f"{i},{float(x)!r}\n" for i, x in enumerate(times)))

    image_dir.mkdir(parents=True)
    (image_dir / "info.json").write_text(json.dumps({"undistort": True, "synthetic": True}))
    with open(image_dir / "ellipses.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["frame", "t", "found", "cx", "cy", "major", "minor", "angle", "confidence"])
        for i, ti in enumerate(eye_t):
            target = looking_at(ti)
            if target is None:  # warm-up: varied gaze around straight ahead
                visual = direction(*warm_angles[i])
            else:
                visual = target - eye_rig
            h, v = fick_angles(visual)
            optical_rig = direction(h - kh, v - kv)  # the eyeball points kappa away from the line of sight
            e = eye.ellipse(geo.eye_R.T @ optical_rig, EYE_LENS)
            out.writerow([i, repr(float(ti)), True, *e.center, e.major, e.minor, e.angle, 1.0])
    with open(image_dir / "tags.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["frame", "t", "tag_id", "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3"])
        h = TAG_MM / 2
        for i, ti in enumerate(scene_t):
            for pos in range(9):  # the whole board is always in view
                c = target_in_scene_frame(pos)
                corners = c + np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]])
                px = (SCENE_LENS.K @ (corners / corners[:, 2:]).T).T[:, :2]
                out.writerow([i, repr(float(ti)), 9 + pos, *px.ravel()])
    return folder
