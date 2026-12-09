"""The image stages of processing (DECISIONS 98, 105): the only stages that read video.

    eye:   undistort -> EllSeg on a crop around the eye (DECISIONS 143; whole image with
           eye_crop=False, folder suffix _crop-off; centred on the glints with glint_crop=True, suffix
           _crop-glint, plus glints.csv, issue #33) -> processed/images_undistort-<on|off>/ellipses.csv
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


def image_run_dir(folder: Path, undistort: bool, eye_crop: bool = True, glint_crop: bool = False,
                  detector: str = "ellseg") -> Path:
    return Path(folder) / "processed" / GazeSettings(undistort=undistort, eye_crop=eye_crop, glint_crop=glint_crop,
                                                     detector=detector).image_run


def run_image_stages(folder: Path, undistort: bool = True, eye_crop: bool = True, glint_crop: bool = False,
                     detector: str = "ellseg") -> Path:
    """glint_crop: EllSeg on the crop centred on the LEDs' glints (issue #33), with glints.csv per frame.
    detector: "hough" or "blob" instead of EllSeg, on their own pupil-following crop (issue #35)."""
    from et_real.ellseg import EllSeg  # torch is slow to import
    from et_real.eye_crop import CroppedEllSeg
    from et_real.glints import GlintCroppedEllSeg

    s = load_session(folder)
    out = image_run_dir(folder, undistort, eye_crop, glint_crop, detector)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tags.csv").unlink(missing_ok=True)  # until this run's tags are complete, the stage is not done
    eye_u, scene_u = (Undistorter(s.eye_lens), Undistorter(s.scene_lens)) if undistort else (None, None)
    started = time.perf_counter()

    detector_name = detector
    ellseg = None
    if detector_name != "ellseg":
        from et_real.simple_detectors import DETECTORS, following_crop
        find = following_crop(DETECTORS[detector_name])
    else:
        ellseg = EllSeg(ELLSEG_WEIGHTS)
        find = GlintCroppedEllSeg(ellseg) if glint_crop else CroppedEllSeg(ellseg) if eye_crop else ellseg
    n_eye = len(s.timestamps["eye"])
    glint_file = open(out / "glints.csv", "w", newline="") if glint_crop and detector_name == "ellseg" else None
    gw = csv.writer(glint_file) if glint_file else None
    if gw:  # per frame: where the crop came from, and the cluster (decision 279)
        gw.writerow(["frame", "t", "level", "kind", "cx", "cy"] + [f"{a}{i}" for i in range(4) for a in "xy"])
    with open(out / "ellipses.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t", "found", "cx", "cy", "major", "minor", "angle", "confidence",
                    "iris_cx", "iris_cy", "iris_major", "iris_minor", "iris_angle", "contrast", "size_ratio"])
        for i, (frame, t) in enumerate(zip(frames(s, "eye"), s.timestamps["eye"])):
            img = eye_u.image(frame) if eye_u else frame
            r = find(img)
            if gw and isinstance(find, GlintCroppedEllSeg):
                g = find.glints
                dots = [v for p in g.dots for v in p] + [""] * (8 - 2 * len(g.dots))
                gw.writerow([i, repr(float(t)), find.level, g.kind or "",
                             *(g.centre if g.centre else ("", "")), *dots])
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
    if glint_file:
        glint_file.close()

    # tags.csv marks the stage as finished (image_stage_done), so it appears only once complete:
    # a run killed half-way is redone, not taken as done (#39 overnight run)
    partial = out / "tags.csv.partial"
    with open(partial, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "t", "tag_id", "x0", "y0", "x1", "y1", "x2", "y2", "x3", "y3"])
        for i, (frame, t) in enumerate(zip(frames(s, "scene"), s.timestamps["scene"])):
            img = scene_u.image(frame) if scene_u else frame
            for tag_id, corners in detect_tags(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)).items():
                w.writerow([i, repr(float(t)), tag_id, *corners.ravel()])
    partial.replace(out / "tags.csv")

    (out / "info.json").write_text(json.dumps({
        "undistort": undistort, "eye_crop": eye_crop, "glint_crop": glint_crop, "detector": detector_name,
        "ellseg_weights": ELLSEG_WEIGHTS if ellseg else None, "ellseg_device": str(ellseg.device) if ellseg else None, "ellseg_passes": dict(getattr(find, "passes", {"whole": n_eye})),
        "eye_frames": n_eye, "scene_frames": len(s.timestamps["scene"]),
        "seconds": round(time.perf_counter() - started, 1)}, indent=2))
    return out
