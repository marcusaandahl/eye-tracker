"""Which EllSeg pupils to drop before pye3d (DECISIONS 99, 145). The measures come
from the image stage (et_real.pupil_checks); thresholds were set on the 20 Nov +30°
session (findings F16): on its 1114 target frames contrast is ≥ 71.9 and size ratio ≤ 0.22;
the frames that fail are a closed eye or the crop on a dark patch beside the eye.

    low_confidence  EllSeg's own confidence below the gate
    not_darker      inside the ellipse is not clearly darker than the ring around it
                    (eye closed, a glint, a dark patch outside the eye)
    too_big         the "pupil" is more than half as wide as the iris (iris or shadow taken as pupil)

Inside-the-iris was tried too and caught nothing the confidence gate did not (Q102).
"""

from __future__ import annotations

from typing import Literal, TypeAlias

DropReason: TypeAlias = Literal["low_confidence", "not_darker", "too_big"]
"""Why a pupil was dropped before pye3d (see the list above)."""

MIN_CONFIDENCE = 0.8  # DECISIONS 99
MIN_CONTRAST = 20.0  # grey levels: ring around the ellipse minus inside it
MAX_SIZE_RATIO = 0.5  # pupil major axis / iris major axis


def failed_check(confidence: float, contrast: float | None, size_ratio: float | None,
                 min_confidence: float = MIN_CONFIDENCE, check_darker: bool = True,
                 check_size: bool = True) -> DropReason | None:
    """The first check this pupil fails, or None. Missing measures pass."""
    if confidence < min_confidence:
        return "low_confidence"
    if check_darker and contrast is not None and contrast < MIN_CONTRAST:
        return "not_darker"
    if check_size and size_ratio is not None and size_ratio > MAX_SIZE_RATIO:
        return "too_big"
    return None
