"""Issue #34 (DECISIONS 284-286): pye3d's eyeball drawn on the eye video. Seams: a known eyeball through the real eye
lens lands on its pixel; straight ahead its outline is a circle of radius f·R/√(D² − R²); closer draws larger; the
scene-frame eyeball (eyeball.csv) converts back to the eye camera's frame."""

import numpy as np
import pytest
from et_core.rig_geometry import RigGeometry
from et_real.gaze_video import PYE3D_SPHERE_MM, draw_eyeball, eyeball_outline
from et_sim.simulator import EYE_LENS, RIG_V1

K = EYE_LENS.K


def test_the_centre_lands_on_its_pixel():
    p = np.array([3.1, 1.2, 40.8])
    centre, _ = eyeball_outline(p, K)
    q = K @ p
    assert centre == pytest.approx((q[0] / q[2], q[1] / q[2]), abs=1e-9)


@pytest.mark.parametrize("depth", [17.0, 31.0])
def test_straight_ahead_the_outline_is_the_predicted_circle(depth):
    p = np.array([0.0, 0.0, depth])
    centre, outline = eyeball_outline(p, K)
    R = PYE3D_SPHERE_MM
    expected = K[0, 0] * R / np.sqrt(depth ** 2 - R ** 2)
    r = np.hypot(outline[:, 0] - centre[0], (outline[:, 1] - centre[1]) * K[0, 0] / K[1, 1])
    assert r == pytest.approx(np.full(len(r), expected), rel=1e-6)


def test_closer_draws_larger():
    def size(depth):
        _, o = eyeball_outline(np.array([0.0, 0.0, depth]), K)
        return o[:, 0].max() - o[:, 0].min()
    assert size(17.0) > 1.5 * size(31.0)
    assert PYE3D_SPHERE_MM == pytest.approx(10.392, abs=1e-3)  # pye3d's own sphere (decision 285)


def test_scene_frame_eyeball_converts_back_to_the_eye_camera():
    geo = RigGeometry.from_rig(RIG_V1)
    p = np.array([3.1, 1.2, 40.8])
    assert geo.scene_to_eye(geo.eye_to_scene(p)) == pytest.approx(p, abs=1e-9)


def test_drawing_changes_the_image_and_colours_by_warm_up():
    img = np.zeros((480, 640, 3), np.uint8)
    draw_eyeball(img, np.array([3.1, 1.2, 40.8]), K, warmed_up=True)
    blue = img.copy()
    img[:] = 0
    draw_eyeball(img, np.array([3.1, 1.2, 40.8]), K, warmed_up=False)
    assert blue.any() and img.any()
    assert blue[..., 0].max() > blue[..., 2].max()  # blue after warm-up (BGR)
    assert (img[..., 0] == img[..., 2]).all()  # grey before


def test_the_label_sits_on_a_dark_band_in_large_text():
    """Decision 305: readable but small: a thin dark band across the top, one line each, white text."""
    from et_real.gaze_video import banner
    img = np.full((480, 640, 3), 200, np.uint8)
    banner(img, ["pupil confidence 0.99", "eyeball 52 mm from the camera"])
    band = img[:40]
    assert (band < 60).mean() > 0.8  # mostly dark
    assert (band > 220).any()  # with bright text on it
    assert (img[45:] == 200).all()  # a thin band: nothing below 45 px


def test_pye3d_pupil_outline_facing_the_camera_is_a_circle_of_the_right_size():
    """Decision 311: pye3d's own pupil circle drawn as the camera sees it."""
    from et_real.gaze_video import circle_outline
    centre, radius, depth = np.array([0.0, 0.0, 30.0]), 2.0, 30.0
    pts = circle_outline(centre, np.array([0.0, 0.0, -1.0]), radius, K)
    c = K @ centre
    r = np.hypot(pts[:, 0] - c[0] / c[2], (pts[:, 1] - c[1] / c[2]) * K[0, 0] / K[1, 1])
    assert r == pytest.approx(np.full(len(r), K[0, 0] * radius / depth), rel=1e-9)


def test_scene_directions_convert_back_to_the_eye_camera():
    geo = RigGeometry.from_rig(RIG_V1)
    d = np.array([0.2, -0.3, 0.93])
    d = d / np.linalg.norm(d)
    assert geo.scene_dir_to_eye(geo.eye_dir_to_scene(d)) == pytest.approx(d, abs=1e-12)
