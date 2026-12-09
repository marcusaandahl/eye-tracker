"""Issue #20 (DECISIONS 184, 186, 189): `uv run process-all` runs the image stages a
session is missing, for every full session, and times each one."""

from et_real import process_all
from et_sim.simulator import simulate_session


def test_runs_only_the_missing_image_stages_and_times_them(tmp_path, monkeypatch):
    data = tmp_path / "data"
    done = simulate_session(data / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")  # has crop-on
    missing = simulate_session(data / "sessions" / "2026-11-25_114924_S01_full", order="solo_full")
    simulate_session(data / "sessions" / "archive" / "2026-11-20_133541_S01_full", order="solo_full")
    calls = []

    def fake(folder, undistort=True, eye_crop=True):
        calls.append((folder, undistort, eye_crop))
        return folder

    monkeypatch.setattr(process_all, "run_image_stages", fake)
    timed = process_all.process_all(data, settings=[(True, True), (True, False)])
    assert calls == [(done, True, False), (missing, True, False)]  # crop-on already exists for both
    assert [t.folder for t in timed] == [done, missing] and all(t.seconds >= 0 for t in timed)


def test_a_stage_with_only_its_ellipses_is_still_running_so_it_is_redone(tmp_path, monkeypatch):
    data = tmp_path / "data"
    folder = simulate_session(data / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")
    (folder / "processed" / "images_undistort-on" / "tags.csv").unlink()  # ellipses written, tags not yet
    calls = []
    monkeypatch.setattr(process_all, "run_image_stages", lambda f, u=True, c=True: calls.append(f) or f)
    process_all.process_all(data)
    assert calls == [folder]


def test_the_glint_crop_is_its_own_image_run(tmp_path, monkeypatch):
    """Issue #33 (decision 279): `--also-crop-glint` runs images_undistort-on_crop-glint, named by its setting."""
    from et_core.gaze import GazeSettings
    from et_real.image_stages import image_run_dir
    data = tmp_path / "data"
    folder = simulate_session(data / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")
    calls = []

    def fake(folder, undistort=True, eye_crop=True, glint_crop=False):
        calls.append((folder, undistort, eye_crop, glint_crop))
        return folder

    monkeypatch.setattr(process_all, "run_image_stages", fake)
    process_all.process_all(data, settings=[(True, True, True)])
    assert calls == [(folder, True, True, True)]
    assert image_run_dir(folder, True, True, glint_crop=True).name == "images_undistort-on_crop-glint"
    assert GazeSettings(glint_crop=True).image_run == "images_undistort-on_crop-glint"
    assert "_crop-glint" in GazeSettings(glint_crop=True).run_name


def test_a_simple_detector_is_its_own_image_run(tmp_path, monkeypatch):
    """Issue #35 (decision 294): `--also-detector-hough` runs images_undistort-on_detector-hough."""
    from et_core.gaze import GazeSettings
    from et_real.image_stages import image_run_dir
    data = tmp_path / "data"
    folder = simulate_session(data / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")
    calls = []

    def fake(folder, undistort=True, eye_crop=True, glint_crop=False, detector="ellseg"):
        calls.append((folder, detector))
        return folder

    monkeypatch.setattr(process_all, "run_image_stages", fake)
    process_all.process_all(data, settings=[(True, True, False, "hough"), (True, True, False, "blob")])
    assert calls == [(folder, "hough"), (folder, "blob")]
    assert image_run_dir(folder, True, detector="hough").name == "images_undistort-on_detector-hough"
    assert GazeSettings(detector="blob").image_run == "images_undistort-on_detector-blob"
    assert "_detector-hough" in GazeSettings(detector="hough").run_name


def test_a_run_killed_while_finding_tags_does_not_look_finished(tmp_path, monkeypatch):
    """#39 overnight run: tags.csv appears only once complete, so a run stopped half-way
    (killed, power lost) is redone, not taken as done with half its tags."""
    import pytest
    from et_core.session import image_stage_done
    from et_real import image_stages
    folder = simulate_session(tmp_path / "data" / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")
    import numpy as np
    run = image_stages.image_run_dir(folder, False, True, detector="blob")
    monkeypatch.setattr(image_stages, "frames", lambda s, cam: (np.zeros((120, 160, 3), np.uint8) for _ in range(20)))
    calls = []

    def dies_on_the_third_frame(gray):
        calls.append(1)
        if len(calls) == 3:
            raise KeyboardInterrupt
        return {}

    monkeypatch.setattr(image_stages, "detect_tags", dies_on_the_third_frame)
    with pytest.raises(KeyboardInterrupt):
        image_stages.run_image_stages(folder, False, True, detector="blob")
    assert (run / "ellipses.csv").is_file() and not image_stage_done(run)
