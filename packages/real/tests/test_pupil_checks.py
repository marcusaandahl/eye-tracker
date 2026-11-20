"""Issue #14, DECISIONS 145–146: checks on each EllSeg pupil, after the crop. Thresholds
come from the 20 Nov +30° session; its labelled frames (data/labelled/, not in git:
they are eye images) are the real test cases."""

import json
from pathlib import Path

import cv2
import numpy as np
import pytest
from et_core.pupil_checks import failed_check
from et_real.pupil_checks import pupil_measures

LABELLED = Path(__file__).resolve().parents[3] / "data" / "labelled" / "2026-11-20_102839_S01_solo1m"


def grey_eye(pupil_r=7, iris_r=35):
    img = np.full((240, 320), 200, np.uint8)
    cv2.circle(img, (160, 120), iris_r, 110, -1)
    cv2.circle(img, (160, 120), pupil_r, 15, -1)
    return img


IRIS = ((160.0, 120.0), (70.0, 70.0), 0.0)


def test_a_dark_pupil_well_inside_its_iris_passes():
    contrast, size_ratio = pupil_measures(grey_eye(), ((160.0, 120.0), (14.0, 14.0), 0.0), IRIS)
    assert contrast > 80
    assert size_ratio == pytest.approx(0.2)
    assert failed_check(1.0, contrast, size_ratio) is None


def test_an_ellipse_on_something_no_darker_than_around_it_fails():
    contrast, size_ratio = pupil_measures(grey_eye(), ((260.0, 40.0), (14.0, 14.0), 0.0), IRIS)  # on the skin
    assert failed_check(1.0, contrast, size_ratio) == "not_darker"
    assert failed_check(1.0, contrast, size_ratio, check_darker=False) is None


def test_a_pupil_nearly_as_big_as_the_iris_fails():
    contrast, size_ratio = pupil_measures(grey_eye(pupil_r=30), ((160.0, 120.0), (60.0, 60.0), 0.0), IRIS)
    assert failed_check(1.0, contrast, size_ratio) == "too_big"
    assert failed_check(1.0, contrast, size_ratio, check_size=False) is None


def test_low_confidence_is_still_the_first_reason():
    assert failed_check(0.5, 0.0, 0.9) == "low_confidence"


def test_a_frame_without_measures_passes_the_checks():
    """Older image runs and simulated sessions have no measures."""
    assert failed_check(1.0, None, None) is None


@pytest.mark.skipif(not LABELLED.exists(), reason="labelled eye frames are kept out of git (data/)")
def test_the_labelled_frames_bad_ones_are_rejected_and_good_ones_kept():
    labels = json.loads((LABELLED / "labels.json").read_text())["frames"]
    assert sum(v["label"] == "good" for v in labels.values()) == 10
    assert sum(v["label"] == "bad" for v in labels.values()) == 8
    for frame, v in labels.items():
        gray = cv2.imread(str(LABELLED / f"frame_{int(frame):05d}.png"), cv2.IMREAD_GRAYSCALE)
        pupil, iris = (None if e is None else (tuple(e[0]), tuple(e[1]), e[2]) for e in (v["pupil"], v["iris"]))
        reason = "no_pupil" if pupil is None else failed_check(v["confidence"], *pupil_measures(gray, pupil, iris))
        if v["label"] == "good":
            assert reason is None, (frame, v["what"], reason)
        else:
            assert reason is not None, (frame, v["what"])
