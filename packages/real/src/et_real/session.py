"""A recorded session's video (DECISIONS 87, 90): eye.mkv and scene.mkv, lossless
FFV1, next to the files every session has (et_core.session).

Nothing is processed here, so everything can be reprocessed later (PRD 02).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np
from et_core.named_types import Camera, Image, Seconds, SessionInfo
from et_core.session import CAMERAS, Session, SessionFilesWriter

FOURCC = "FFV1"  # lossless; checked to read back bit for bit with this OpenCV build
NOMINAL_FPS = 12.5  # only written into the video header; real times are in the CSVs
GAP_FACTOR = 3.0  # a gap longer than 3 × the usual frame interval is reported


class SessionWriter(SessionFilesWriter):
    """A recording: the session files plus one lossless video per camera."""

    def __init__(self, folder: Path, info: SessionInfo) -> None:
        super().__init__(folder, info)
        self._video: dict[Camera, cv2.VideoWriter] = {}

    def add_frame(self, camera: Camera, frame: Image, t: Seconds) -> None:
        """Called from that camera's own capture thread; cameras never share a writer."""
        if camera not in self._video:
            h, w = frame.shape[:2]
            vw = cv2.VideoWriter(str(self.folder / f"{camera}.mkv"), cv2.VideoWriter.fourcc(*FOURCC), NOMINAL_FPS, (w, h))
            if not vw.isOpened():
                raise RuntimeError(f"Could not open a lossless {FOURCC} video writer for {camera}")
            self._video[camera] = vw
        self._video[camera].write(frame)
        self.add_time(camera, t)

    def close(self) -> None:
        for vw in self._video.values():
            vw.release()
        super().close()


def frames(session: Session, camera: Camera) -> Iterator[Image]:
    """The camera's frames, in order, exactly as recorded."""
    cap = cv2.VideoCapture(str(Path(session.folder) / f"{camera}.mkv"))
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            yield frame
    finally:
        cap.release()


@dataclass
class SessionReport:
    frames: dict[Camera, int] = field(default_factory=dict)  # frames in each video
    fps: dict[Camera, float] = field(default_factory=dict)  # from the usual (median) frame interval
    largest_gap_s: dict[Camera, float] = field(default_factory=dict)
    frames_per_segment: dict[Camera, list[int]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def check_session(session: Session) -> SessionReport:
    """Frame counts, frame rate, gaps, and how many frames fall inside each segment."""
    r = SessionReport()
    for cam in CAMERAS:
        t = session.timestamps[cam]
        n_video = sum(1 for _ in frames(session, cam))
        r.frames[cam] = n_video
        if n_video != len(t):
            r.warnings.append(f"{cam}: {n_video} video frames but {len(t)} timestamps")
        dt = np.diff(t)
        usual = float(np.median(dt)) if len(dt) else float("nan")
        r.fps[cam] = 1 / usual if len(dt) else 0.0
        r.largest_gap_s[cam] = float(dt.max()) if len(dt) else 0.0
        if len(dt) and dt.max() > GAP_FACTOR * usual:
            i = int(dt.argmax())
            r.warnings.append(f"{cam}: gap of {dt[i]:.2f} s after frame {i} (usual {usual:.3f} s)")
        r.frames_per_segment[cam] = [int(((t >= s.start) & (t < s.end)).sum()) for s in session.segments]
        for s, n in zip(session.segments, r.frames_per_segment[cam]):
            if n == 0:
                r.warnings.append(f"{cam}: no frames during step {s.step} (tag {s.tag_id})")
    return r
