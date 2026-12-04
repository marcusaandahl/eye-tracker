"""Issue #35 (E4, DECISIONS 291-293): non-ML pupil detectors next to EllSeg. Seams: a drawn eye (the pupil found
as an ellipse, a black image corner ignored); the labelled frames with the fixed settings (within 3 px on the good
frames, the bad ones give no pupil or fail the darker check); the pupil-following crop."""

import json
from pathlib import Path

import cv2
import numpy as np
import pytest
from et_core.ellipse import Ellipse
from et_core.pupil_checks import failed_check
from et_real.pupil_checks import pupil_measures
from et_real.simple_detectors import DETECTORS, following_crop

LABELLED = Path(__file__).resolve().parents[3] / "data" / "labelled" / "2026-11-20_102839_S01_solo1m"
H, W = 480, 640


def drawn_eye(cx=330, cy=210, axes=(11, 8), angle=30.0):
    img = np.full((H, W), 175, np.uint8)
    img[:120, :90] = 0  # a black corner, darker than any pupil
    cv2.circle(img, (cx, cy), 45, 105, -1)
    cv2.ellipse(img, (cx, cy), axes, angle, 0, 360, 20, -1)
    cv2.circle(img, (cx - 3, cy + 14), 2, 255, -1)  # a glint
    return cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), (3, 3), 0)


@pytest.mark.parametrize("name", list(DETECTORS))
def test_the_drawn_pupil_is_found_as_an_ellipse_and_the_black_corner_ignored(name):
    r = DETECTORS[name](drawn_eye())
    assert r.pupil is not None and r.pupil_confidence == 1.0 and r.iris is None
    e = Ellipse.from_opencv(r.pupil)
    assert e.center == pytest.approx((330, 210), abs=1.0)
    assert e.major == pytest.approx(22, abs=3) and e.minor == pytest.approx(16, abs=3)


@pytest.mark.parametrize("name", list(DETECTORS))
def test_nothing_found_on_an_image_without_a_pupil(name):
    img = np.full((H, W, 3), 170, np.uint8)
    r = DETECTORS[name](img)
    assert r.pupil is None and r.pupil_confidence == 0.0


@pytest.mark.parametrize("name", list(DETECTORS))
def test_the_crop_follows_the_pupil(name):
    crop = following_crop(DETECTORS[name])
    crop(drawn_eye())
    assert crop.level == "whole image"
    r = crop(drawn_eye(cx=345, cy=220))
    assert crop.level == "last pupil"
    assert Ellipse.from_opencv(r.pupil).center == pytest.approx((345, 220), abs=1.0)


@pytest.mark.skipif(not LABELLED.exists(), reason="labelled eye frames are kept out of git (data/)")
@pytest.mark.parametrize("name", list(DETECTORS))
def test_on_the_labelled_frames_with_the_fixed_settings(name):
    """Decisions 292, 296: within 3 px on the 10 good frames; "eye closed" gives no pupil or fails the darker check;
    "not the eye" (EllSeg on a dark patch beside a visible eye) must not land on EllSeg's wrong spot."""
    labels = json.loads((LABELLED / "labels.json").read_text())["frames"]
    for frame, lab in labels.items():
        img = cv2.imread(str(LABELLED / f"frame_{int(frame):05d}.png"))
        r = DETECTORS[name](img)
        if lab["label"] == "good":
            assert r.pupil is not None, frame
            (x, y), _, _ = lab["pupil"]
            assert np.hypot(r.pupil[0][0] - x, r.pupil[0][1] - y) <= 3.0, (frame, r.pupil[0], (x, y))
        elif r.pupil is not None and lab["what"] == "eye closed":
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            assert failed_check(r.pupil_confidence, *pupil_measures(gray, r.pupil, None)) is not None, frame
        elif r.pupil is not None:
            (x, y), _, _ = lab["pupil"]
            assert np.hypot(r.pupil[0][0] - x, r.pupil[0][1] - y) > 20.0, frame
