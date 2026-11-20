"""Issue #3 seam 4: a session folder, save -> load -> check (DECISIONS 87, 90)."""

import numpy as np
import pytest
from et_core.lens import LensCalibration
from et_core.rig import Rig
from et_core.session import Segment, load_session
from et_core.tag_geometry import TagPrint, TagSizes
from et_real.session import SessionWriter, check_session
from et_real.session import frames as video_frames

RIG = Rig(scene_pivot_from_eye_pivot_mm=(1.0, -40.0, 20.0), eye_camera_tilt_deg=40.0, scene_camera_tilt_deg=-5.0,
          eye_pivot_to_lens_tip_mm=(0.0, 0.0, 15.0), scene_pivot_to_lens_tip_mm=(0.0, 0.0, 15.0))
LENS = LensCalibration((64, 48), np.array([[70.0, 0, 32], [0, 70.0, 24], [0, 0, 1]]), np.zeros(5), 0.4)
SEGMENTS = [
    Segment(0, None, None, None, False, start=0.0, end=0.8),
    Segment(1, 13, 4, 1.0, True, start=1.0, end=1.4),
]
FPS = 12.5
TAGS = TagSizes([TagPrint(ids=list(range(9, 18)), nominal_mm=80.0, measured_mm=76.8)])


def write_fake_session(folder, times_eye, times_scene, seed=0):
    rng = np.random.default_rng(seed)
    frames = {"eye": [], "scene": []}
    with SessionWriter(folder, info={"subject": "S00", "eye": "right", "protocol": "solo_1m"}) as w:
        w.save_setup(RIG, eye_lens=LENS, scene_lens=LENS, tag_sizes=TAGS)
        for cam, times in (("eye", times_eye), ("scene", times_scene)):
            for t in times:
                f = rng.integers(0, 256, (48, 64, 3), dtype=np.uint8)  # noise: any lossy step would show
                frames[cam].append(f)
                w.add_frame(cam, f, t)
        w.save_segments(SEGMENTS)
    return frames


def test_session_survives_save_and_load_bit_for_bit(tmp_path):
    times = np.arange(20) / FPS
    frames = write_fake_session(tmp_path / "s", times, times + 0.01)

    s = load_session(tmp_path / "s")

    for cam in ("eye", "scene"):
        loaded = list(video_frames(s, cam))
        assert len(loaded) == 20
        assert all(np.array_equal(a, b) for a, b in zip(loaded, frames[cam])), f"{cam} video is not lossless"
    np.testing.assert_allclose(s.timestamps["eye"], times)
    np.testing.assert_allclose(s.timestamps["scene"], times + 0.01)
    assert s.segments == SEGMENTS
    assert s.rig == RIG
    np.testing.assert_allclose(s.eye_lens.K, LENS.K)
    assert s.info["subject"] == "S00"
    assert s.tag_sizes.measured_mm(13) == 76.8


def test_check_reports_frame_counts_gaps_and_frames_per_segment(tmp_path):
    times = np.arange(20) / FPS  # 0 .. 1.52 s at 12.5 fps
    gappy = np.concatenate([times[:5], times[5:] + 1.0])  # a 1 s hole after frame 5
    write_fake_session(tmp_path / "s", times, gappy)

    report = check_session(load_session(tmp_path / "s"))

    assert report.frames == {"eye": 20, "scene": 20}
    assert report.fps["eye"] == pytest.approx(12.5, rel=0.01)
    assert report.largest_gap_s["eye"] == pytest.approx(0.08)
    assert report.largest_gap_s["scene"] == pytest.approx(1.08)
    assert any("scene" in w and "gap" in w for w in report.warnings)
    # warm-up 0-0.8 s: eye frames at 0, .08, ... .72 -> 10; calibration 1.0-1.4 s: 1.04 .. 1.36 -> 5
    assert report.frames_per_segment["eye"] == [10, 5]


def test_a_session_with_an_old_format_rig_file_still_loads_without_a_rig(tmp_path):
    """Sessions recorded before DECISIONS 93 keep their video; the rig must be re-entered for processing."""
    import json

    times = np.arange(5) / FPS
    write_fake_session(tmp_path / "s", times, times)
    (tmp_path / "s" / "rig.json").write_text(json.dumps(
        {"scene_camera_position_mm": [11, -233.5, 50.5], "eye_camera_tilt_deg": 3, "scene_camera_tilt_deg": 52}))

    s = load_session(tmp_path / "s")

    assert s.rig is None
    assert "tilt axis" in s.rig_problem
    assert len(list(video_frames(s, "eye"))) == 5


def test_play_runs_through_a_recorded_session(tmp_path, monkeypatch):
    """play-session runs after every recording; a renamed helper once broke it unnoticed."""
    import cv2

    from et_real.record_session import play

    times = 100.0 + np.arange(10) / 30
    write_fake_session(tmp_path / "s", times, times + 0.01)
    shown = []
    monkeypatch.setattr(cv2, "imshow", lambda name, img: shown.append(img.shape))
    monkeypatch.setattr(cv2, "waitKey", lambda ms: -1)
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)

    play(tmp_path / "s")

    assert shown
