"""Seam 3: lens-calibration and rig files, save -> load (DECISIONS 65)."""

import numpy as np
import pytest

from et_core.lens import LensCalibration


def test_lens_calibration_survives_save_and_load(tmp_path):
    lens = LensCalibration(
        resolution=(640, 480),
        K=np.array([[601.5, 0, 331.2], [0, 600.8, 236.9], [0, 0, 1]]),
        distortion=np.array([-0.31, 0.12, 0.001, -0.002, -0.02]),
        reprojection_error_px=0.27,
    )
    path = tmp_path / "eye_camera_lens.json"
    lens.save(path)
    back = LensCalibration.load(path)
    assert back.resolution == (640, 480)
    np.testing.assert_allclose(back.K, lens.K)
    np.testing.assert_allclose(back.distortion, lens.distortion)
    assert back.reprojection_error_px == pytest.approx(0.27)


def test_rig_measurements_survive_save_and_load(tmp_path):
    from et_core.rig import Rig

    rig = Rig(
        scene_camera_position_mm=(2.0, -48.5, 31.0),
        eye_camera_tilt_deg=40.0,
        scene_camera_tilt_deg=-6.0,
    )
    path = tmp_path / "rig.json"
    rig.save(path)
    assert Rig.load(path) == rig
