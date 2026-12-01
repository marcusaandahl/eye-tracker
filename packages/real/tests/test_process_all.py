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
