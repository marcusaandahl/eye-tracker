"""One recording session on disk (DECISIONS 87, 90).

    <folder>/
      eye.mkv, eye_frames.csv        lossless FFV1 video + arrival time of each frame
      scene.mkv, scene_frames.csv
      segments.csv                   which target, from when to when (computer clock, s)
      rig.json, eye_camera.json, scene_camera.json, tags.json, session.json

Nothing is processed here, so everything can be reprocessed later (PRD 02).
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

from et_core.lens import LensCalibration
from et_core.rig import OldRigFormat, Rig
from et_real.guide import Segment
from et_real.tags import TagSizes

CAMERAS = ("eye", "scene")
FOURCC = "FFV1"  # lossless; checked to read back bit for bit with this OpenCV build
NOMINAL_FPS = 12.5  # only written into the video header; real times are in the CSVs
GAP_FACTOR = 3.0  # a gap longer than 3 × the usual frame interval is reported


class SessionWriter:
    def __init__(self, folder: Path, info: dict):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=False)  # never overwrite a session
        (self.folder / "session.json").write_text(json.dumps(info, indent=2))
        self._video: dict[str, cv2.VideoWriter] = {}
        self._csv = {}
        for cam in CAMERAS:
            f = open(self.folder / f"{cam}_frames.csv", "w", newline="")
            f.write("frame,t\n")
            self._csv[cam] = f
        self._count = {cam: 0 for cam in CAMERAS}

    def save_setup(self, rig: Rig, eye_lens: LensCalibration, scene_lens: LensCalibration,
                   tag_sizes: TagSizes) -> None:
        rig.save(self.folder / "rig.json")
        eye_lens.save(self.folder / "eye_camera.json")
        scene_lens.save(self.folder / "scene_camera.json")
        tag_sizes.save(self.folder / "tags.json")

    def add_frame(self, camera: str, frame: np.ndarray, t: float) -> None:
        """Called from that camera's own capture thread; cameras never share a writer."""
        if camera not in self._video:
            h, w = frame.shape[:2]
            vw = cv2.VideoWriter(str(self.folder / f"{camera}.mkv"), cv2.VideoWriter_fourcc(*FOURCC), NOMINAL_FPS, (w, h))
            if not vw.isOpened():
                raise RuntimeError(f"Could not open a lossless {FOURCC} video writer for {camera}")
            self._video[camera] = vw
        self._video[camera].write(frame)
        self._csv[camera].write(f"{self._count[camera]},{float(t)!r}\n")  # full precision
        self._count[camera] += 1

    def save_segments(self, segments: list[Segment]) -> None:
        with open(self.folder / "segments.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(Segment.__dataclass_fields__))
            w.writeheader()
            for s in segments:
                w.writerow({k: ("" if v is None else v) for k, v in asdict(s).items()})

    def close(self) -> None:
        for vw in self._video.values():
            vw.release()
        for f in self._csv.values():
            f.close()

    def __enter__(self) -> SessionWriter:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _read_segments(path: Path) -> list[Segment]:
    def opt(v, kind):
        return None if v == "" else kind(v)

    with open(path, newline="") as f:
        return [
            Segment(
                step=int(r["step"]),
                tag_id=opt(r["tag_id"], int),
                grid_pos=opt(r["grid_pos"], int),
                distance_m=opt(r["distance_m"], float),
                is_calibration=r["is_calibration"] == "True",
                start=float(r["start"]),
                end=float(r["end"]),
            )
            for r in csv.DictReader(f)
        ]


@dataclass
class Session:
    folder: Path
    info: dict
    rig: Rig | None  # None if the rig file can't be used for processing (see rig_problem)
    eye_lens: LensCalibration
    scene_lens: LensCalibration
    segments: list[Segment]
    timestamps: dict[str, np.ndarray]
    tag_sizes: TagSizes | None = None
    rig_problem: str = ""

    def frames(self, camera: str):
        """The camera's frames, in order, exactly as recorded."""
        cap = cv2.VideoCapture(str(self.folder / f"{camera}.mkv"))
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    return
                yield frame
        finally:
            cap.release()


def load_session(folder: Path) -> Session:
    folder = Path(folder)
    stamps = {}
    for cam in CAMERAS:
        with open(folder / f"{cam}_frames.csv", newline="") as f:
            stamps[cam] = np.array([float(r["t"]) for r in csv.DictReader(f)])
    try:
        rig, rig_problem = Rig.load(folder / "rig.json"), ""
    except OldRigFormat as e:  # video stays usable; the rig must be re-entered before processing
        rig, rig_problem = None, str(e)
    return Session(
        folder=folder,
        info=json.loads((folder / "session.json").read_text()),
        rig=rig,
        rig_problem=rig_problem,
        eye_lens=LensCalibration.load(folder / "eye_camera.json"),
        scene_lens=LensCalibration.load(folder / "scene_camera.json"),
        segments=_read_segments(folder / "segments.csv"),
        timestamps=stamps,
        tag_sizes=TagSizes.load(folder / "tags.json") if (folder / "tags.json").exists() else None,
    )


@dataclass
class SessionReport:
    frames: dict[str, int] = field(default_factory=dict)
    fps: dict[str, float] = field(default_factory=dict)
    largest_gap_s: dict[str, float] = field(default_factory=dict)
    frames_per_segment: dict[str, list[int]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def check_session(session: Session) -> SessionReport:
    """Frame counts, frame rate, gaps, and how many frames fall inside each segment."""
    r = SessionReport()
    for cam in CAMERAS:
        t = session.timestamps[cam]
        n_video = sum(1 for _ in session.frames(cam))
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
