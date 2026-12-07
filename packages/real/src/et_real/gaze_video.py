"""gaze.mp4 for a processed run (DECISIONS 61, 103): side by side, time-matched.

  left:  the eye frame EllSeg saw, with its pupil ellipse
         (green = used; dropped (DECISIONS 145): orange = low confidence, magenta = not
         darker than around it, cyan = too big for the iris; none = no pupil found),
         and pye3d's eyeball: its centre (cross) and its own 10.39 mm sphere's outline,
         grey before pye3d has warmed up, blue after (issue #34, DECISIONS 284-285), and pye3d's
         own pupil ellipse in magenta next to EllSeg's (issue #45, decision 311); with the eyeball
         moved or fitted to EllSeg's ellipses (issue #46) also the new eyeball in green and its pupil in cyan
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
from et_core.pupil_miss import PYE3D_SPHERE_MM as _SPHERE
from et_core.rig_geometry import RigGeometry
from et_core.named_types import BGR, Image, Vector3Like
from et_core.session import load_session
from et_core.tag_geometry import tag_centre

from et_real.display import side_by_side
from et_real.export_session import OUT_FPS, open_writer, time_matched_frames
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


PYE3D_SPHERE_MM = _SPHERE  # pye3d's _EYE_RADIUS_DEFAULT: the sphere the pupil moves on (decision 285)
PYE3D_PUPIL = (255, 0, 255)  # pye3d's own pupil ellipse, magenta (decision 311)
EYEBALL_BLUE, EYEBALL_GREY = (255, 120, 0), (160, 160, 160)


def eyeball_outline(centre_mm: Vector3Like, K: np.ndarray, radius_mm: float = PYE3D_SPHERE_MM,
                    n: int = 90) -> tuple[tuple[float, float], np.ndarray]:
    """The eyeball's centre pixel and the sphere's exact outline (n points) as a pinhole camera with K sees it
    (undistorted image). The outline is the circle where the camera's lines of sight touch the sphere."""
    c = np.asarray(centre_mm, float)
    D = float(np.linalg.norm(c))
    u = c / D
    a = np.cross(u, [0.0, 1.0, 0.0]) if abs(u[1]) < 0.9 else np.cross(u, [1.0, 0.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(u, a)
    touch_centre = c * (1 - radius_mm ** 2 / D ** 2)
    r = radius_mm * np.sqrt(D ** 2 - radius_mm ** 2) / D
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    pts = touch_centre + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    q = (np.asarray(K, float) @ pts.T).T
    cq = np.asarray(K, float) @ c
    return (float(cq[0] / cq[2]), float(cq[1] / cq[2])), q[:, :2] / q[:, 2:3]


def circle_outline(centre_mm: Vector3Like, normal: Vector3Like, radius_mm: float, K: np.ndarray, n: int = 60) -> np.ndarray:
    """A 3D circle (pye3d's pupil) as the camera sees it: n image points (issue #45, decision 311)."""
    c, nn = np.asarray(centre_mm, float), np.asarray(normal, float) / np.linalg.norm(normal)
    a = np.cross(nn, [0.0, 1.0, 0.0]) if abs(nn[1]) < 0.9 else np.cross(nn, [1.0, 0.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(nn, a)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    pts = c + radius_mm * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    q = (np.asarray(K, float) @ pts.T).T
    return q[:, :2] / q[:, 2:3]


MOVED_SPHERE, MOVED_PUPIL = (0, 200, 0), (255, 255, 0)  # #46: after the move, green sphere and cyan pupil (BGR)
PYE3D_RED = (0, 0, 255)  # #52 (decision 393): pye3d's own model, drawn thin over ours (BGR)
GAZE_LINE_MM = 15.0  # decision 393: the gaze used, a line this long out of the pupil
EYEBALL_MM = 12.0  # #47 (decision 360): the fitted eyeball drawn at its anatomical size


def draw_eyeball(img: Image, centre_mm: Vector3Like, K: np.ndarray, warmed_up: bool,
                 colour: tuple[int, int, int] | None = None, radius_mm: float = PYE3D_SPHERE_MM,
                 width: int | None = None) -> None:
    """pye3d's eyeball on the eye image: centre cross and outline; grey before warm-up, blue after (decision 284);
    `colour` overrides (the moved eyeball of #46)."""
    colour, w = (colour, 2) if colour is not None else (EYEBALL_BLUE, 2) if warmed_up else (EYEBALL_GREY, 1)
    width = w if width is None else width
    centre, outline = eyeball_outline(centre_mm, K, radius_mm)
    cv2.polylines(img, [np.round(outline).astype(np.int32)], True, colour, width)
    cv2.drawMarker(img, (int(round(centre[0])), int(round(centre[1]))), colour, cv2.MARKER_CROSS, 16, width)


BANNER_LINE_PX = 18


def banner(img: Image, lines: list[str]) -> None:
    """Small text on a thin dark band across the top, one line each (decision 305; kept small, researcher 5 Dec)."""
    cv2.rectangle(img, (0, 0), (img.shape[1], 6 + BANNER_LINE_PX * len(lines)), (20, 20, 20), -1)
    for i, text in enumerate(lines):
        cv2.putText(img, text, (8, 17 + BANNER_LINE_PX * i), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
                    cv2.LINE_AA)


def write_gaze_video(session_folder: Path, run_dir: Path, image_dir: Path, undistort: bool,
                     min_confidence: float, out: Path | None = None, check_darker: bool = True,
                     check_size: bool = True) -> Path:
    s = load_session(session_folder)
    ellipses = {k: v[0] for k, v in _rows_by(image_dir / "ellipses.csv", "frame").items()}
    tags = _rows_by(image_dir / "tags.csv", "frame")
    gaze = {k: v[0] for k, v in _rows_by(run_dir / "gaze.csv", "frame").items()}
    eyeballs = ({k: v[0] for k, v in _rows_by(run_dir / "eyeball.csv", "frame").items()}
                if (run_dir / "eyeball.csv").is_file() else {})
    geo = RigGeometry.from_rig(s.rig) if s.rig is not None else None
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

        eb = eyeballs.get(int(ie))
        eyeball_note = ""
        if eb and geo is not None:
            centre = geo.scene_to_eye([float(eb[f"eye_{a}"]) for a in "xyz"])
            before = (geo.scene_to_eye([float(eb[f"eye_before_{a}"]) for a in "xyz"])
                      if eb.get("eye_before_x", "") not in ("", "nan") else centre)
            red = "_pye3d-on-ours" in run_dir.name  # #52: pye3d computed on our eyeball, drawn thin red on top
            moved = red or not np.allclose(before, centre)  # issue #46: pye3d before and after the move
            if moved:  # decision 360: only the eyeball in use, at its anatomical size
                draw_eyeball(eye, centre, s.eye_lens.K, True, colour=MOVED_SPHERE, radius_mm=EYEBALL_MM)
                if red:
                    draw_eyeball(eye, before, s.eye_lens.K, True, colour=PYE3D_RED, radius_mm=EYEBALL_MM, width=1)
            else:
                draw_eyeball(eye, before, s.eye_lens.K, eb["warmed_up"] == "True")
            if eb.get("pupil_radius_mm", "") not in ("", "nan"):  # pye3d's own pupil ellipse (decision 311)
                pc = geo.scene_to_eye([float(eb[f"pupil_{a}"]) for a in "xyz"])
                n = geo.scene_dir_to_eye([float(eb[f"gaze_{a}"]) for a in "xyz"])
                r_mm = float(eb["pupil_radius_mm"])
                if eb.get("pupil_before_radius_mm", "") not in ("", "nan"):  # #46: pye3d's own, before the fit/move
                    pc0 = geo.scene_to_eye([float(eb[f"pupil_before_{a}"]) for a in "xyz"])
                    n0 = geo.scene_dir_to_eye([float(eb[f"gaze_before_{a}"]) for a in "xyz"])
                    r0 = float(eb["pupil_before_radius_mm"])
                    if not moved:
                        pc0, n0, r0 = pc, n, r_mm
                    elif np.allclose(pc0, pc) and np.allclose(n0, n):  # moved only (no fit): shift the pupil back
                        pc0 = pc - centre + before
                else:
                    pc0, n0, r0 = pc - centre + before, n, r_mm
                shown = (((pc, n, r_mm, MOVED_PUPIL, 2),) + (((pc0, n0, r0, PYE3D_RED, 1),) if red else ())
                         if moved else ((pc0, n0, r0, PYE3D_PUPIL, 1),))
                for c, nn, rr, col, w in shown:
                    if np.all(np.isfinite(c)) and np.isfinite(rr) and rr > 0:
                        pts = circle_outline(c, nn, rr, s.eye_lens.K)
                        cv2.polylines(eye, [np.round(pts).astype(np.int32)], True, col, w, cv2.LINE_AA)
                if moved and np.all(np.isfinite(pc)):  # decision 393: the gaze used, out of our pupil
                    a, b = (s.eye_lens.K @ np.asarray(q, float) for q in (pc, np.asarray(pc) + GAZE_LINE_MM * np.asarray(n)))
                    if a[2] > 0 and b[2] > 0:
                        cv2.line(eye, (int(a[0] / a[2]), int(a[1] / a[2])), (int(b[0] / b[2]), int(b[1] / b[2])),
                                 MOVED_PUPIL, 2, cv2.LINE_AA)
            eyeball_note = (f"eyeball {np.linalg.norm(centre):.0f} mm from the camera"
                            + ("" if eb["warmed_up"] == "True" else " (warming up)"))
        e = ellipses.get(int(ie))
        if e and e["found"] == "True":
            conf = float(e["confidence"])
            contrast, size_ratio = (None if e.get(k, "") == "" else float(e[k]) for k in ("contrast", "size_ratio"))
            drop = failed_check(conf, contrast, size_ratio, min_confidence, check_darker, check_size)
            box = ((float(e["cx"]), float(e["cy"])), (float(e["major"]), float(e["minor"])), float(e["angle"]))
            cv2.ellipse(eye, box, DROP_COLOURS[drop], 2)  # pyright: ignore[reportCallIssue, reportArgumentType]  # OpenCV's type stubs miss this (rotated-box) form
            banner(eye, [f"pupil confidence {conf:.2f}" + ("" if drop is None else f" - dropped: {drop.replace('_', ' ')}")]
                   + ([eyeball_note] if eyeball_note else []))
        else:
            banner(eye, ["no pupil found"] + ([eyeball_note] if eyeball_note else []))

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
