"""The side-by-side video's time matching (DECISIONS 94, Q36): for each output
frame, show each camera's latest frame at that moment on the shared clock."""

import numpy as np

from et_real.export_session import time_matched_frames


def test_each_output_frame_shows_each_cameras_latest_frame_at_that_time():
    eye = np.array([0.00, 0.03, 0.06, 0.09, 0.12])  # ~33 fps
    scene = np.array([0.01, 0.06, 0.11])  # 20 fps, starts 10 ms later
    out_t, eye_idx, scene_idx = time_matched_frames(eye, scene, fps=20.0)
    # starts when both have a frame (0.01) and stops at the earlier last frame (0.11)
    np.testing.assert_allclose(out_t, [0.01, 0.06, 0.11])
    assert list(eye_idx) == [0, 2, 3]  # latest eye frame at or before 0.01, 0.06, 0.11
    assert list(scene_idx) == [0, 1, 2]
