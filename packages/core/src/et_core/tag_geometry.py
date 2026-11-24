"""Tag geometry with no images: where a tag's centre appears, how big the printed
tags are, and where a tag is in 3D from its 4 corners (DECISIONS 85, 96, 101).
Finding tags in images is et_real.tags."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

from et_core.named_types import CameraMatrix, Distortion, PointMM, TagCorners


def tag_centre(corners: TagCorners) -> np.ndarray:
    """Pixel (x, y), shape (2,): where the tag's centre (its fixation dot) appears: the crossing of its two
    diagonals. Under perspective that is exact; the average of the corners is not."""
    p0, p1, p2, p3 = np.asarray(corners, float)
    d1, d2 = p2 - p0, p3 - p1
    # solve p0 + s*d1 = p1 + u*d2
    s, _ = np.linalg.solve(np.column_stack([d1, -d2]), p1 - p0)
    return p0 + s * d1


@dataclass(frozen=True)
class TagPrint:
    """One printed batch of tags: which IDs, the size asked for and the size measured
    on the paper (black edge to black edge). Printers shrink pages by a few %, and
    tag distance scales with size, so the measured size is the one used (DECISIONS 96)."""

    ids: list[int]
    nominal_mm: float
    measured_mm: float
    file: str = ""
    note: str = ""  # how measured_mm was found, if not with calipers


@dataclass(frozen=True)
class TagSizes:
    prints: list[TagPrint]

    def measured_mm(self, tag_id: int) -> float:
        for p in self.prints:
            if tag_id in p.ids:
                return p.measured_mm
        raise KeyError(f"tag {tag_id} is not in any printed batch in the tag sizes file")

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps({
            "_conventions": "measured_mm = size measured on the print, black edge to black edge; nominal_mm = size "
                            "asked for in tools/make_targets.py",
            "prints": [asdict(p) for p in self.prints],
        }, indent=2))

    @classmethod
    def load(cls, path: Path) -> TagSizes:
        d = json.loads(Path(path).read_text())
        return cls([TagPrint(**p) for p in d["prints"]])


def tag_position(corners: TagCorners, K: CameraMatrix, distortion: Distortion | None, size_mm: float) -> PointMM:
    """The tag's centre (its fixation dot) in camera mm, from its 4 corners in OpenCV
    order. `size_mm` must be the MEASURED size (tags.json): distance scales with it.
    Pass the lens distortion for raw-image corners, None for undistorted-image corners."""
    h = size_mm / 2
    tag_plane = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], np.float64)  # x right, y down
    ok, _, tvec = cv2.solvePnP(tag_plane, np.asarray(corners, np.float64).reshape(4, 1, 2), K, distortion,
                               flags=cv2.SOLVEPNP_IPPE)
    if not ok:
        raise ValueError("tag pose could not be solved")
    return tvec.ravel()
