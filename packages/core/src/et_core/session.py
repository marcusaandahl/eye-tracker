"""One session on disk, without the video (DECISIONS 87, 90): what real and
simulated sessions share.

    <folder>/
      eye_frames.csv, scene_frames.csv   time of each frame (s, one clock for both cameras)
      segments.csv                       which target, from when to when (same clock)
      rig.json, eye_camera.json, scene_camera.json, tags.json, session.json

A real recording also has eye.mkv and scene.mkv (et_real.session); a simulated
one has none. Nothing is processed here, so everything can be reprocessed later.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Self, TextIO, TypeVar

import numpy as np

from et_core.lens import LensCalibration
from et_core.named_types import Camera, Seconds, SessionInfo, Times
from et_core.rig import OldRigFormat, Rig
from et_core.tag_geometry import TagSizes

T = TypeVar("T")

CAMERAS: tuple[Camera, Camera] = ("eye", "scene")


@dataclass(frozen=True)
class Segment:
    """One recorded step: which target was looked at, from when to when."""

    step: int
    tag_id: int | None  # None = warm-up
    grid_pos: int | None
    distance_m: float | None
    is_calibration: bool
    start: Seconds  # computer clock (same clock as the frame timestamps)
    end: Seconds


class SessionFilesWriter:
    """Writes a session's files: info, setup, frame times and segments."""

    def __init__(self, folder: Path, info: SessionInfo) -> None:
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=False)  # never overwrite a session
        (self.folder / "session.json").write_text(json.dumps(info, indent=2))
        self._csv: dict[Camera, TextIO] = {}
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

    def add_time(self, camera: Camera, t: Seconds) -> None:
        """The next frame of `camera` arrived at time t."""
        self._csv[camera].write(f"{self._count[camera]},{float(t)!r}\n")  # full precision
        self._count[camera] += 1

    def save_segments(self, segments: list[Segment]) -> None:
        with open(self.folder / "segments.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(Segment.__dataclass_fields__))
            w.writeheader()
            for s in segments:
                w.writerow({k: ("" if v is None else v) for k, v in asdict(s).items()})

    def close(self) -> None:
        for f in self._csv.values():
            f.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _read_segments(path: Path) -> list[Segment]:
    def opt(v: str, kind: Callable[[str], T]) -> T | None:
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
    """Everything in a session folder except the videos."""

    folder: Path
    info: SessionInfo
    rig: Rig | None  # None if the rig file can't be used for processing (see rig_problem)
    eye_lens: LensCalibration
    scene_lens: LensCalibration
    segments: list[Segment]
    timestamps: dict[Camera, Times]  # each camera's frame times
    tag_sizes: TagSizes | None = None
    rig_problem: str = ""

    def require_rig(self) -> Rig:
        """The rig, or stop with the reason it can't be used."""
        if self.rig is None:
            raise SystemExit(f"Rig file not usable: {self.rig_problem}")
        return self.rig


def load_session(folder: Path) -> Session:
    folder = Path(folder)
    stamps: dict[Camera, Times] = {}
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


def full_sessions(data: Path = Path("data")) -> list[Path]:
    """Every full 1-2-3 m session in data/sessions/, oldest first; not the archive, not the
    1 m-only runs, not simulated sessions (DECISIONS 186)."""
    root = Path(data) / "sessions"
    return sorted(p for p in root.iterdir() if p.is_dir() and p.name.endswith("_full")
                  and (p / "session.json").is_file()) if root.is_dir() else []


def image_stage_done(images: Path) -> bool:
    """An image stage folder (processed/images_…) is finished only when both its outputs exist:
    ellipses.csv is written first, tags.csv after, so a stage still running has only the first."""
    return (Path(images) / "ellipses.csv").is_file() and (Path(images) / "tags.csv").is_file()
