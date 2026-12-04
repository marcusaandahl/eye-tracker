"""Issue #33 (DECISIONS 276-281): the LEDs' glint cluster and the glint crop. Seams: drawn frames (a 2×2 cluster
among single, scattered and wrong-size decoys; a pair); the labelled frames (the glint crop contains the labelled
pupil wherever glints are visible); the fallback order with the glints painted over. A stand-in detector (darkest
disc = pupil) checks the cropping, not EllSeg."""

import json
from pathlib import Path

import cv2
import numpy as np
import pytest
from et_real.ellseg import EllSegResult
from et_real.eye_crop import CROP_WH
from et_real.glints import GlintCroppedEllSeg, find_glints

IRIS = ((320.0, 200.0), (90.0, 90.0), 0.0)  # the drawn iris, OpenCV ellipse (full axes)

H, W = 480, 640
LABELLED = Path(__file__).resolve().parents[3] / "data" / "labelled" / "2026-11-20_102839_S01_solo1m"


def dot(img, x, y, r=2):
    cv2.circle(img, (int(x), int(y)), r, 255, -1)


def eye(cx=320, cy=200, glints=((-4, 18), (4, 18), (-4, 27), (4, 27)), decoys=()):
    img = np.full((H, W), 180, np.uint8)
    cv2.circle(img, (cx, cy), 45, 110, -1)
    cv2.circle(img, (cx, cy), 9, 15, -1)
    for dx, dy in list(glints) + list(decoys):
        dot(img, cx + dx, cy + dy)
    return img


def test_a_2x2_cluster_is_found_among_decoys():
    decoys = [(-30, -20), (35, 10),  # single spots
              (-20, 30), (5, -35), (25, -30),  # a scattered set
              (-12, -12), (8, -12), (-12, 8), (8, 8)]  # a 2×2 of the wrong size (20 px sides), on the iris
    g = find_glints(eye(decoys=decoys), iris=IRIS)
    assert g.kind == "full"
    assert g.centre == pytest.approx((320, 222.5), abs=1.0)
    assert len(g.dots) == 4


def test_a_pair_is_found_as_a_pair_and_single_or_scattered_spots_are_not():
    g = find_glints(eye(glints=((-4, 18), (4, 18))), iris=IRIS)
    assert g.kind == "pair" and g.centre == pytest.approx((320, 218), abs=1.0)
    assert find_glints(eye(glints=((0, 18),)), iris=IRIS).kind is None
    assert find_glints(eye(glints=((-25, 18), (4, 30), (30, -5))), iris=IRIS).kind is None


def test_only_glints_inside_the_last_iris_count():
    """Decision 283: a cluster on the skin or lid is not the LEDs' reflection on the cornea."""
    img = eye(glints=())
    for dx, dy in ((-4, 0), (4, 0), (-4, 9), (4, 9)):  # a perfect square on the skin, 100 px below the iris
        dot(img, 320 + dx, 300 + dy)
    assert find_glints(img, iris=IRIS).kind is None
    assert find_glints(eye(), iris=None).kind is None  # no last iris: no search
    assert find_glints(eye(glints=((-4, 46), (4, 46))), iris=IRIS).kind == "pair"  # inside the 10% margin (r 49.5)
    assert find_glints(eye(glints=((-4, 52), (4, 52))), iris=IRIS).kind is None  # beyond it


class FakeDetector:
    """The darkest disc is the pupil, the grey ring the iris; records the size of what it was given."""

    def __init__(self):
        self.seen: list[tuple[int, int]] = []

    def __call__(self, img):
        gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        self.seen.append((gray.shape[1], gray.shape[0]))

        def fit(mask):
            pts = cv2.findNonZero(mask.astype(np.uint8))
            return None if pts is None or len(pts) < 5 else cv2.fitEllipse(pts)
        pupil = fit(gray < 60)
        return EllSegResult(pupil=pupil, iris=fit(gray < 150), pupil_confidence=1.0 if pupil else 0.0,
                            seg=np.zeros((240, 320), np.uint8), to_canvas=np.eye(3), ms=0.0)


def _crop_box(centre):
    w, h = CROP_WH
    return centre[0] - w / 2, centre[1] - h / 2, centre[0] + w / 2, centre[1] + h / 2


def test_fallback_order_whole_image_then_glints_then_last_pupil():
    fake = FakeDetector()
    crop = GlintCroppedEllSeg(fake, check=lambda gray, r: True)
    crop(eye())  # first frame: no last iris, so no glint search: the whole image
    assert crop.level == "whole image" and fake.seen[-1] == (W, H)
    r = crop(eye())  # the iris is known now: glints found inside it, crop on them
    assert crop.level == "glint" and fake.seen[-1] == CROP_WH and crop.glints.kind == "full"
    assert r.pupil[0] == pytest.approx((320, 200), abs=1.0)  # back in whole-image pixels
    crop(eye(cx=330, glints=()))  # glints gone: crop around the last good pupil
    assert crop.level == "last pupil" and fake.seen[-1] == CROP_WH
    assert crop.passes == {"whole image": 1, "glint": 1, "last pupil": 1}


def test_a_failed_pupil_is_not_followed():
    crop = GlintCroppedEllSeg(FakeDetector(), check=lambda gray, r: False)
    crop(eye())
    assert crop.last_pupil is None


def _iris(lab):
    (x, y), (w, h), a = lab["iris"]
    return (x, y), (w, h), a


def _labels():
    return json.loads((LABELLED / "labels.json").read_text())["frames"]


@pytest.mark.skipif(not LABELLED.exists(), reason="labelled eye frames are kept out of git (data/)")
def test_on_the_labelled_frames_the_glint_crop_contains_the_pupil_wherever_glints_are_visible():
    found = 0
    for name, lab in _labels().items():
        if lab["label"] != "good":
            continue
        gray = cv2.imread(str(LABELLED / f"frame_{int(name):05d}.png"), cv2.IMREAD_GRAYSCALE)
        (px, py), _, _ = lab["pupil"]
        g = find_glints(gray, iris=_iris(lab))
        if g.kind is None:
            continue
        found += 1
        x0, y0, x1, y1 = _crop_box(g.centre)
        assert x0 + 30 < px < x1 - 30 and y0 + 30 < py < y1 - 30, (name, g)
    assert found == 7  # 3 full, 4 pairs; the other 3 good frames show no glints


@pytest.mark.skipif(not LABELLED.exists(), reason="labelled eye frames are kept out of git (data/)")
def test_on_a_labelled_frame_with_the_glints_painted_over_the_crop_falls_back_to_the_last_pupil():
    lab = _labels()["2164"]  # a full square
    gray = cv2.imread(str(LABELLED / "frame_02164.png"), cv2.IMREAD_GRAYSCALE)
    (px, py), _, _ = lab["pupil"]
    assert find_glints(gray, iris=_iris(lab)).kind == "full"
    painted = gray.copy()
    win = painted[int(py) - 40:int(py) + 40, int(px) - 40:int(px) + 40]
    win[win >= 250] = 110  # the glints painted iris-grey
    crop = GlintCroppedEllSeg(FakeDetector(), check=lambda g, r: True)
    crop.last_pupil, crop.last_iris = (px, py), _iris(lab)
    crop(cv2.cvtColor(painted, cv2.COLOR_GRAY2BGR))
    assert crop.level == "last pupil"
