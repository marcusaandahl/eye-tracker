"""Rig measurements for each session (PRD 02 story 3, DECISIONS 93), saved as JSON.

Measured between the cameras' TILT AXES (the pivots they rotate about), which
don't move when a camera is tilted, plus each camera's known offset from its
tilt axis to its lens tip (from the mount design). Axes and signs: ADR 0002.
b (eye -> scene camera) is not stored: it follows from pye3d's eyeball centre.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

CONVENTIONS: dict[str, str] = {
    "scene_pivot_from_eye_pivot_mm": "scene camera's tilt axis, measured from the eye camera's tilt axis (middle of "
    "each axis), in the LEVEL rig frame: x = subject's right, y = down, z = forward towards the targets",
    "eye_camera_tilt_deg": "phone inclinometer, viewing direction above horizontal, UP = POSITIVE",
    "scene_camera_tilt_deg": "phone inclinometer, viewing direction above horizontal, UP = POSITIVE",
    "eye_pivot_to_lens_tip_mm": "known from the mount design: eye camera's tilt axis -> its lens tip, in the eye "
    "camera's own axes (x right, y down, z out of the lens, as in its image)",
    "scene_pivot_to_lens_tip_mm": "known from the mount design: scene camera's tilt axis -> its lens tip, in the "
    "scene camera's own axes (x right, y down, z out of the lens, as in its image)",
}

Vec3 = tuple[float, float, float]  # x, y, z in mm


class OldRigFormat(ValueError):
    """A rig file from before DECISIONS 93 (lens tip to lens tip)."""


@dataclass(frozen=True)
class Rig:
    # tilt axis -> tilt axis, level rig frame (x subject's right, y down, z forward), mm
    scene_pivot_from_eye_pivot_mm: Vec3
    # inclinometer: viewing direction above horizontal, UP = POSITIVE (rig v1: ~+40°)
    eye_camera_tilt_deg: float
    # inclinometer: viewing direction above horizontal, UP = POSITIVE (rig v1: 0 to -10°)
    scene_camera_tilt_deg: float
    # known from the mount design, in each camera's own axes, mm
    eye_pivot_to_lens_tip_mm: Vec3
    scene_pivot_to_lens_tip_mm: Vec3
    notes: str = ""  # anything provisional about these values, in words

    def save(self, path: Path) -> None:
        """The JSON includes a `_conventions` block so the file explains itself."""
        Path(path).write_text(json.dumps({"_conventions": CONVENTIONS, **asdict(self)}, indent=2))

    @classmethod
    def load(cls, path: Path) -> Rig:
        d = json.loads(Path(path).read_text())
        d.pop("_conventions", None)
        if "scene_camera_position_mm" in d:
            raise OldRigFormat(
                f"{path} uses the old lens-tip-to-lens-tip measurement. Since DECISIONS 93 the rig is measured from "
                "tilt axis to tilt axis (see ADR 0002); fill in the new fields."
            )
        for key in ("scene_pivot_from_eye_pivot_mm", "eye_pivot_to_lens_tip_mm", "scene_pivot_to_lens_tip_mm"):
            d[key] = tuple(d[key])
        return cls(**d)
