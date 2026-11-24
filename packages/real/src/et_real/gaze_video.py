"""gaze.mp4 for a processed run (DECISIONS 61, 103): side by side, time-matched.

  left:  the eye frame EllSeg saw, with its pupil ellipse
         (green = used; dropped (DECISIONS 145): orange = low confidence, magenta = not
         darker than around it, cyan = too big for the iris; none = no pupil found)
  right: the scene frame, with the expected target outlined in yellow and the gaze
         points: green = known depth, red = assume 1 m (an arrow at the edge when
         the point is off the image)

The default run's video is also written as the session's side_by_side.mp4, so the
watching copy shows the gaze once a session is processed.
"""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np
from et_core.pupil_checks import failed_check
from et_core.named_types import BGR, Image, Vector3Like
from et_core.session import load_session
from et_core.tag_geometry import tag_centre

from et_real.display import side_by_side
from et_real.export_session import OUT_FPS, label, open_writer, time_matched_frames
from et_real.session import frames
from et_real.undistort import Undistorter

GREEN, RED, YELLOW, ORANGE = (0, 220, 0), (0, 0, 255), (0, 255, 255), (0, 140, 255)
DROP_COLOURS = {None: GREEN, "low_confidence": ORANGE, "not_darker": (255, 0, 255), "too_big": (255, 255, 0)}


def _rows_by(path: Path, key: str) -> dict:
    out: dict = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            out.setdefault(int(r[key]), []).append(r)
    return out


def draw_gaze_point(img: Image, px: tuple[int, int] | None, colour: BGR) -> None:
    """A dot, or, if the point is off the image, an arrow at the edge pointing to it
    (big errors would otherwise just vanish). None = behind the camera: not drawn."""
    if px is None:
        return
    h, w = img.shape[:2]
    m = 12
    if m <= px[0] < w - m and m <= px[1] < h - m:
        cv2.circle(img, px, 7, colour, -1)
        cv2.circle(img, px, 7, (0, 0, 0), 1)
        return
    centre = np.array([w / 2, h / 2])
    d = np.array(px, float) - centre
    scale = min((w / 2 - m) / abs(d[0]) if d[0] else np.inf, (h / 2 - m) / abs(d[1]) if d[1] else np.inf)
    tip = centre + d * scale
    tail = tip - d / np.linalg.norm(d) * 30
    cv2.arrowedLine(img, tuple(np.round(tail).astype(int)), tuple(np.round(tip).astype(int)), (0, 0, 0), 5, tipLength=0.4)
    cv2.arrowedLine(img, tuple(np.round(tail).astype(int)), tuple(np.round(tip).astype(int)), colour, 2, tipLength=0.4)


def write_gaze_video(session_folder: Path, run_dir: Path, image_dir: Path, undistort: bool,
                     min_confidence: float, out: Path | None = None, check_darker: bool = True,
                     check_size: bool = True) -> Path:
    s = load_session(session_folder)
    ellipses = {k: v[0] for k, v in _rows_by(image_dir / "ellipses.csv", "frame").items()}
    tags = _rows_by(image_dir / "tags.csv", "frame")
    gaze = {k: v[0] for k, v in _rows_by(run_dir / "gaze.csv", "frame").items()}
    drawn = bool(s.info.get("simulated"))  # simulated videos are drawn already undistorted (DECISIONS 118)
    eye_u, scene_u = (Undistorter(s.eye_lens), Undistorter(s.scene_lens)) if undistort and not drawn else (None, None)
    K, dist = s.scene_lens.K, (np.zeros(5) if undistort or drawn else s.scene_lens.distortion)

    def to_px(p: Vector3Like) -> tuple[int, int]:
        px, _ = cv2.projectPoints(np.asarray(p, float).reshape(1, 3), np.zeros(3), np.zeros(3), K, dist)
        x, y = np.round(px.ravel()).astype(int)
        return int(x), int(y)

    out_t, eye_idx, scene_idx = time_matched_frames(s.timestamps["eye"], s.timestamps["scene"], OUT_FPS)
    streams = {"eye": frames(s, "eye"), "scene": frames(s, "scene")}
    pos, cur = {"eye": -1, "scene": -1}, {}
    path, writer = (out or run_dir / "gaze.mp4"), None
    for t, ie, isc in zip(out_t, eye_idx, scene_idx):
        for cam, want in (("eye", ie), ("scene", isc)):
            while pos[cam] < want:
                cur[cam] = next(streams[cam])
                pos[cam] += 1
        eye = eye_u.image(cur["eye"]) if eye_u else cur["eye"].copy()
        scene = scene_u.image(cur["scene"]) if scene_u else cur["scene"].copy()

        e = ellipses.get(int(ie))
        if e and e["found"] == "True":
            conf = float(e["confidence"])
            contrast, size_ratio = (None if e.get(k, "") == "" else float(e[k]) for k in ("contrast", "size_ratio"))
            drop = failed_check(conf, contrast, size_ratio, min_confidence, check_darker, check_size)
            box = ((float(e["cx"]), float(e["cy"])), (float(e["major"]), float(e["minor"])), float(e["angle"]))
            cv2.ellipse(eye, box, DROP_COLOURS[drop], 2)  # pyright: ignore[reportCallIssue, reportArgumentType]  # OpenCV's type stubs miss this (rotated-box) form
            label(eye, f"pupil confidence {conf:.2f}" + ("" if drop is None else f" - dropped: {drop.replace('_', ' ')}"))
        else:
            label(eye, "no pupil found")

        seg = next((g for g in s.segments if g.start <= t < g.end), None)
        step = "between steps" if seg is None else ("warm-up" if seg.tag_id is None else
                                                    f"tag {seg.tag_id}{' (calibration)' if seg.is_calibration else ''}")
        if seg is not None and seg.tag_id is not None:
            for r in tags.get(int(isc), []):
                if int(r["tag_id"]) == seg.tag_id:
                    c = np.array([float(r[f"{a}{i}"]) for i in range(4) for a in "xy"]).reshape(4, 2)
                    cv2.polylines(scene, [np.round(c).astype(np.int32)], True, YELLOW, 2)
                    cv2.drawMarker(scene, tuple(np.round(tag_centre(c)).astype(int)), YELLOW, cv2.MARKER_CROSS, 14, 2)
        g = gaze.get(int(ie))
        if g:
            for prefix, colour in (("assume1m", RED), ("known", GREEN)):
                p = [float(g[f"{prefix}_{a}"]) for a in "xyz"]
                draw_gaze_point(scene, to_px(p) if p[2] > 0 else None, colour)
            step += f"   error: known {float(g["error_known_depth_deg"]):.1f} deg, 1 m {float(g["error_assume_1m_deg"]):.1f} deg"
        frame = side_by_side(eye, scene)
        cv2.putText(frame, f"t = {t - out_t[0]:6.2f} s   {step}", (650, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 0), 4)
        cv2.putText(frame, f"t = {t - out_t[0]:6.2f} s   {step}", (650, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    YELLOW, 1)
        if writer is None:
            writer, _ = open_writer(path, OUT_FPS, (frame.shape[1], frame.shape[0]))
        writer.write(frame)
    if writer is not None:
        writer.release()
    return path
