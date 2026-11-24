"""The scene camera records at 1280×720, smaller than its 1920×1080 calibration (DECISIONS 141)."""

import numpy as np

from et_core.lens import LensCalibration
from et_real.record_session import RECORD_RESOLUTION, recording_lens

LENS_1080 = LensCalibration((1920, 1080), np.array([[1632.4, 0, 976.7], [0, 1633.4, 522.2], [0, 0, 1]]),
                            np.zeros(5), 0.35)
EYE_LENS = LensCalibration((640, 480), np.array([[600.0, 0, 320], [0, 600, 240], [0, 0, 1]]), np.zeros(5), 0.3)


def test_the_session_gets_the_scene_lens_for_the_recorded_size():
    assert RECORD_RESOLUTION["scene"] == (1280, 720)
    lens = recording_lens(LENS_1080, "scene")
    assert lens.resolution == (1280, 720)
    np.testing.assert_allclose(lens.K, LENS_1080.scaled_to((1280, 720)).K)


def test_the_eye_lens_is_kept_as_calibrated():
    assert recording_lens(EYE_LENS, "eye") is EYE_LENS


def test_a_run_is_1_2_3_m_by_default_and_1_m_only_on_request():  # DECISIONS 149
    from et_core.protocol import solo_1m_protocol, solo_protocol
    from et_real.record_session import run_protocol

    assert run_protocol(only_1m=False) == ("solo_full", "full", solo_protocol())
    assert run_protocol(only_1m=True) == ("solo_1m", "solo1m", solo_1m_protocol())
