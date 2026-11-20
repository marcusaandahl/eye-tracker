"""The image stages of processing (DECISIONS 98, 105): the only stages that read video.

    eye:   undistort -> EllSeg on a crop around the eye (DECISIONS 143; whole image with
           eye_crop=False, folder suffix _crop-off) -> processed/images_undistort-<on|off>/ellipses.csv
    scene: undistort -> tag detection -> processed/images_undistort-<on|off>/tags.csv

Slow (EllSeg on every eye frame), so it runs once per session and setting; the gaze
stage (et_real.process) reads these files. Ellipses are in our format (centre, full
major/minor axes, major-axis angle; et_core.ellipse) in the pixels of the image EllSeg
saw: undistorted if undistortion is on.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import cv2
from et_core.ellipse import Ellipse
from et_core.gaze import GazeSettings
from et_core.session import load_session

from et_real.pupil_checks import pupil_measures
from et_real.session import frames
from et_real.tags import detect_tags
from et_real.undistort import Undistorter

ELLSEG_WEIGHTS = "all"


def image_run_dir(folder: Path, undistort: bool, eye_crop: bool = True) -> Path:
    return Path(folder) / "processed" / GazeSettings(undistort=undistort, eye_crop=eye_crop).image_run


def run_image_stages(folder: Path, undistort: bool = True, eye_crop: bool = True) -> Path:
    from et_real.ellseg import EllSeg  # torch is slow to import
    from et_real.eye_crop import CroppedEllSeg

    s = load_session(folder)
    out = image_run_dir(folder, undistort, eye_crop)
    out.mkdir(parents=True, exist_ok=True)
    eye_u, scene_u = (Undistorter(s.eye_lens), Undistorter(s.scene_lens)) if undistort else (None, None)
    started = time.perf_counter()

    ellseg = EllSeg(ELLSEG_WEIGHTS)
    detector = CroppedEllSeg(ellseg) if eye_crop else ellseg
    n_eye = len(s.timestamps["eye"])
    with open(out / "ellipses.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t", "found", "cx", "cy", "major", "minor", "angle", "confidence",
                    "iris_cx", "iris_cy", "iris_major", "iris_minor", "iris_angle", "contrast", "size_ratio"])
        for i, (frame, t) in enumerate(zip(frames(s, "eye"), s.timestamps["eye"])):
            img = eye_u.image(frame) if eye_u else frame
            r = detector(img)
            iris = ["", "", "", "", ""]
            if r.iris is not None:
                ie = Ellipse.from_opencv(r.iris)
                iris = [*ie.center, ie.major, ie.minor, ie.angle]
            if r.pupil is None:
                w.writerow([i, repr(float(t)), False, "", "", "", "", "", 0.0, *iris, "", ""])
            else:
                e = Ellipse.from_opencv(r.pupil)
                contrast, size_ratio = pupil_measures(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), r.pupil, r.iris)
                w.writerow([i, repr(float(t)), True, *e.center, e.major, e.minor, e.angle, r.pupil_confidence, *iris,
                            contrast, "" if size_ratio is None else size_ratio])
            if i % 500 == 0:
                print(f"  eye: EllSeg {i}/{n_eye} frames")

    with open(out / "tags.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t", "tag_id", "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3"])
        for i, (frame, t) in enumerate(zip(frames(s, "scene"), s.timestamps["scene"])):
            img = scene_u.image(frame) if scene_u else frame
            for tag_id, corners in detect_tags(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)).items():
                w.writerow([i, repr(float(t)), tag_id, *corners.ravel()])

    (out / "info.json").write_text(json.dumps({
        "undistort": undistort, "eye_crop": eye_crop, "ellseg_weights": ELLSEG_WEIGHTS,
        "ellseg_device": str(ellseg.device), "ellseg_passes": dict(getattr(detector, "passes", {"whole": n_eye})),
        "eye_frames": n_eye, "scene_frames": len(s.timestamps["scene"]),
        "seconds": round(time.perf_counter() - started, 1)}, indent=2))
    return out
