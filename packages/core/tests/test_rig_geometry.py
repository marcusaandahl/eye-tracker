"""Issue #4 seam 1: from rig.json to where each lens is and how the cameras' views relate
(ADR 0002: lens tip = pivot + R(tilt) · offset). Expected values worked out by hand."""

import numpy as np
import pytest

from et_core.rig import Rig
from et_core.rig_geometry import RigGeometry

S40, C40 = np.sin(np.radians(40)), np.cos(np.radians(40))  # 0.6428, 0.7660
RIG = Rig(scene_pivot_from_eye_pivot_mm=(0.0, -250.0, 0.0), eye_camera_tilt_deg=40.0, scene_camera_tilt_deg=0.0,
          eye_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75), scene_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75))


def test_lens_positions_in_the_rig_frame():
    g = RigGeometry.from_rig(RIG)
    # scene camera looks straight ahead (+z), 250 mm above the eye pivot
    np.testing.assert_allclose(g.scene_origin, (0, -250, 45.75), atol=1e-9)
    # eye camera faces back towards the subject (-z) and 40° up (-y): 45.75 mm along (0, -sin40, -cos40)
    np.testing.assert_allclose(g.eye_origin, (0, -45.75 * S40, -45.75 * C40), atol=1e-9)  # (0, -29.41, -35.05)


def test_viewing_directions_and_image_axes_in_the_rig_frame():
    g = RigGeometry.from_rig(RIG)
    np.testing.assert_allclose(g.eye_dir_to_rig((0, 0, 1)), (0, -S40, -C40), atol=1e-12)  # out of the eye lens
    np.testing.assert_allclose(g.eye_dir_to_rig((1, 0, 0)), (-1, 0, 0), atol=1e-12)  # eye image right = subject's left
    np.testing.assert_allclose(g.scene_dir_to_rig((0, 0, 1)), (0, 0, 1), atol=1e-12)
    np.testing.assert_allclose(g.scene_dir_to_rig((0, 1, 0)), (0, 1, 0), atol=1e-12)  # scene image down = down


def test_a_point_1m_ahead_of_the_scene_camera_is_1m_ahead_in_its_own_coordinates():
    g = RigGeometry.from_rig(RIG)
    np.testing.assert_allclose(g.rig_to_scene((0, -250, 1045.75)), (0, 0, 1000), atol=1e-9)


def test_a_point_in_front_of_the_eye_camera_seen_from_the_scene_camera():
    g = RigGeometry.from_rig(RIG)
    # 50 mm out of the eye lens: rig (0, -29.41 - 32.14, -35.05 - 38.30) = (0, -61.55, -73.35)
    p_rig = g.eye_to_rig((0, 0, 50))
    np.testing.assert_allclose(p_rig, (0, -95.75 * S40, -95.75 * C40), atol=1e-9)
    # from the scene camera (origin (0, -250, 45.75), axes = rig axes): subtract its origin
    np.testing.assert_allclose(g.eye_to_scene((0, 0, 50)), (0, -95.75 * S40 + 250, -95.75 * C40 - 45.75), atol=1e-9)


def test_tilting_the_scene_camera_down_turns_its_view_down():
    g = RigGeometry.from_rig(Rig((0.0, -250.0, 0.0), 40.0, -10.0, (0.0, 0.0, 45.75), (0.0, 0.0, 45.75)))
    d = g.scene_dir_to_rig((0, 0, 1))
    assert d[1] == pytest.approx(np.sin(np.radians(10)))  # +y is down
    np.testing.assert_allclose(g.scene_origin, (0, -250 + 45.75 * np.sin(np.radians(10)), 45.75 * np.cos(np.radians(10))))
