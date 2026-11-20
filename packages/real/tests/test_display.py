"""The eye and scene cameras can differ in size (C525 webcam: 1920×1080, eye: 640×480; DECISIONS 140)."""

import numpy as np

from et_real.display import side_by_side


def test_same_height_images_are_simply_put_next_to_each_other():
    eye = np.full((480, 640, 3), 10, np.uint8)
    scene = np.full((480, 640, 3), 200, np.uint8)
    np.testing.assert_array_equal(side_by_side(eye, scene), np.hstack([eye, scene]))


def test_a_taller_scene_image_is_scaled_to_the_eye_images_height_keeping_its_shape():
    eye = np.zeros((480, 640, 3), np.uint8)
    scene = np.full((1080, 1920, 3), 200, np.uint8)
    out = side_by_side(eye, scene)
    assert out.shape == (480, 640 + 853, 3)  # 1920 × 480/1080 = 853.3
    assert (out[:, 640:] == 200).all()
