"""DECISIONS 143–144: EllSeg on a 320×240 crop around the eye, following it from frame
to frame. These tests use a stand-in detector (darkest disc = pupil, a ring around it
= iris), so they check the cropping and following, not EllSeg itself."""

import cv2
import numpy as np
from et_real.ellseg import EllSegResult
from et_real.eye_crop import CROP_WH, CroppedEllSeg

H, W = 480, 640


def eye_image(cx, cy, pupil_r=7, iris_r=35):
    img = np.full((H, W, 3), 200, np.uint8)
    cv2.circle(img, (cx, cy), iris_r, (110, 110, 110), -1, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), pupil_r, (15, 15, 15), -1, cv2.LINE_AA)
    return img


class FakeDetector:
    """Finds the dark disc and the grey ring in whatever image it is given; records sizes."""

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


def test_the_pupil_comes_back_in_whole_image_pixels_even_near_the_edge():
    fake = FakeDetector()
    tracker = CroppedEllSeg(fake)
    r = tracker(eye_image(600, 440))  # the eye is inside the image, its crop runs off it

    assert r.pupil is not None
    assert np.allclose(r.pupil[0], (600, 440), atol=0.5)
    assert np.allclose(r.iris[0], (600, 440), atol=1.0)


def test_the_first_frame_finds_the_eye_on_the_whole_image_then_only_crops():
    fake = FakeDetector()
    tracker = CroppedEllSeg(fake)
    for x in (300, 304, 309, 315):  # the eye moves a little each frame
        r = tracker(eye_image(x, 240))
        assert np.allclose(r.pupil[0], (x, 240), atol=0.5)

    assert fake.seen == [(W, H)] + [CROP_WH] * 4  # whole once, then one crop per frame
    assert [tracker.passes[k] for k in ("whole", "crop")] == [1, 4]


def test_after_a_frame_without_a_pupil_the_next_frame_looks_at_the_whole_image_again():
    fake = FakeDetector()
    tracker = CroppedEllSeg(fake)
    tracker(eye_image(300, 240))
    blink = np.full((H, W, 3), 200, np.uint8)
    assert tracker(blink).pupil is None
    fake.seen.clear()

    r = tracker(eye_image(500, 120))  # the eye is somewhere else now

    assert fake.seen[0] == (W, H)
    assert np.allclose(r.pupil[0], (500, 120), atol=0.5)


def test_after_a_pupil_that_fails_a_check_the_next_frame_looks_at_the_whole_image_again():
    """The crop once followed a dark patch beside the eye for ~30 frames (20 Nov, frames
    181-214): a pupil that fails the checks must not be followed (DECISIONS 145)."""
    fake = FakeDetector()
    tracker = CroppedEllSeg(fake)
    tracker(eye_image(300, 240))
    r = tracker(eye_image(300, 240, pupil_r=31))  # "pupil" nearly as big as the iris
    assert r.pupil is not None
    fake.seen.clear()

    tracker(eye_image(300, 240))

    assert fake.seen[0] == (W, H)
