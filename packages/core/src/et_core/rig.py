"""Rig measurements written down each session (PRD 02 story 3), saved as JSON.

How each value is measured: ADR 0002. b (eye -> scene camera) is not stored:
it follows from pye3d's eyeball centre and scene_camera_position_mm.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

CONVENTIONS = {
    "scene_camera_position_mm": "tip of the scene camera's lens, measured from the tip of the eye "
    "camera's lens, in eye-camera axes: x right, y down, z out of the lens (ADR 0002)",
    "eye_camera_tilt_deg": "phone inclinometer, viewing direction above horizontal, UP = POSITIVE",
    "scene_camera_tilt_deg": "phone inclinometer, viewing direction above horizontal, UP = POSITIVE",
}


@dataclass(frozen=True)
class Rig:
    # lens tip -> lens tip, eye-camera axes (x right, y down, z out of the lens), mm
    scene_camera_position_mm: tuple[float, float, float]
    # inclinometer: viewing direction above horizontal, UP = POSITIVE (rig v1: ~+40°)
    eye_camera_tilt_deg: float
    # inclinometer: viewing direction above horizontal, UP = POSITIVE (rig v1: 0 to -10°)
    scene_camera_tilt_deg: float

    def save(self, path: Path) -> None:
        """The JSON includes a `_conventions` block so the file explains itself."""
        Path(path).write_text(json.dumps({"_conventions": CONVENTIONS, **asdict(self)}, indent=2))

    @classmethod
    def load(cls, path: Path) -> Rig:
        d = json.loads(Path(path).read_text())
        d.pop("_conventions", None)
        d["scene_camera_position_mm"] = tuple(d["scene_camera_position_mm"])
        return cls(**d)
