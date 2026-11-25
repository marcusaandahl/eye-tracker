"""Side-by-side video of a session, for watching (DECISIONS 94, Q36).

    uv run export-session data/sessions/<session>      (also run after record-session)

Writes side_by_side.mp4 into the session folder: eye | scene, time-matched on the
shared clock (each output frame shows each camera's latest frame at that moment),
with the time and the step being recorded. While a target is recorded, its tag
is outlined in yellow with its dot marked (the expected gaze point, DECISIONS 61).
Once the session is processed (uv run process-session), the default run's gaze is
drawn too: the pupil ellipse on the eye, and the measured gaze points on the scene
(green = known depth, red = assume 1 m); see et_real.gaze_video.
MP4 is lossy and for watching only: the .mkv files stay the originals.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from et_core.session import load_session
from et_core.named_types import Times
from et_core.tag_geometry import tag_centre

from et_real.display import side_by_side
from et_real.session import frames
from et_real.tags import detect_tags

OUT_FPS = 30.0
CODECS = ("avc1", "mp4v")  # H.264 if this OpenCV build can, else MPEG-4 part 2
YELLOW = (0, 255, 255)


def time_matched_frames(t_eye: Times, t_scene: Times, fps: float) -> tuple[Times, np.ndarray, np.ndarray]:
    """Output times (from when both cameras have a frame until the first one stops),
    and for each, the index of each camera's latest frame at or before it."""
    start, end = max(t_eye[0], t_scene[0]), min(t_eye[-1], t_scene[-1])
    out_t = start + np.arange(int(np.floor((end - start) * fps + 1e-9)) + 1) / fps
    eye_idx = np.searchsorted(t_eye, out_t + 1e-9, side="right") - 1
    scene_idx = np.searchsorted(t_scene, out_t + 1e-9, side="right") - 1
    return out_t, eye_idx, scene_idx


def open_writer(path: Path, fps: float, size: tuple[int, int]) -> tuple[cv2.VideoWriter, str]:
    for codec in CODECS:
        w = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*codec), fps, size)
        if w.isOpened():
            return w, codec
        w.release()
    raise RuntimeError(f"No MP4 codec available ({CODECS})")


def label(img: np.ndarray, text: str) -> None:
    cv2.putText(img, text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
    cv2.putText(img, text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 1)


def export_side_by_side(folder: Path) -> Path:
    from et_core.gaze import GazeSettings
    default = GazeSettings()
    run_dir = Path(folder) / "processed" / default.run_name
    if (run_dir / "gaze.csv").exists():  # processed: the version with the gaze
        from et_real.gaze_video import write_gaze_video
        return write_gaze_video(Path(folder), run_dir, Path(folder) / "processed" / default.image_run,
                                default.undistort, default.min_confidence, out=Path(folder) / "side_by_side.mp4")
    s = load_session(folder)
    out_t, eye_idx, scene_idx = time_matched_frames(s.timestamps["eye"], s.timestamps["scene"], OUT_FPS)
    streams = {"eye": frames(s, "eye"), "scene": frames(s, "scene")}
    pos = {"eye": -1, "scene": -1}
    current: dict[str, np.ndarray] = {}
    path = Path(folder) / "side_by_side.mp4"
    writer = None
    for t, ie, isc in zip(out_t, eye_idx, scene_idx):
        for cam, want in (("eye", ie), ("scene", isc)):
            while pos[cam] < want:  # frames are read in order, never re-read
                current[cam] = next(streams[cam])
                pos[cam] += 1
        scene = current["scene"].copy()
        seg = next((g for g in s.segments if g.start <= t < g.end), None)
        if seg is None:
            step = "between steps"
        elif seg.tag_id is None:
            step = "warm-up"
        else:
            step = f"tag {seg.tag_id}{' (calibration)' if seg.is_calibration else ''}, grid {seg.grid_pos}"
            corners = detect_tags(cv2.cvtColor(scene, cv2.COLOR_BGR2GRAY)).get(seg.tag_id)
            if corners is None:
                step += " - tag NOT seen in this frame"
            else:
                cv2.polylines(scene, [corners.astype(np.int32)], True, YELLOW, 2)
                centre = tag_centre(corners)  # the dot: where the diagonals cross
                cv2.drawMarker(scene, tuple(np.round(centre).astype(int)), YELLOW, cv2.MARKER_CROSS, 14, 2)
        frame = side_by_side(current["eye"], scene)
        lag_ms = (s.timestamps["eye"][ie] - s.timestamps["scene"][isc]) * 1000
        label(frame, f"t = {t - out_t[0]:6.2f} s   {step}   (eye - scene frame time {lag_ms:+.0f} ms)")
        if writer is None:
            writer, _ = open_writer(path, OUT_FPS, (frame.shape[1], frame.shape[0]))
        writer.write(frame)
    if writer is not None:
        writer.release()
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    path = export_side_by_side(args.folder)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
