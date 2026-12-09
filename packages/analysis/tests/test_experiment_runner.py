"""Issue #20 (PRD 06, DECISIONS 154, 156, 157, 183-188): the experiment runner.

Seams: which sessions are used by default, participants and the dark-iris mark,
recording faults (whole session vs one target), the pooled statistics (each person
weighs the same), and the runner's output folder. The simulated test people give a
known answer: ≈ 0° at known depth."""

import csv
import json
import shutil

import numpy as np
import plotly.graph_objects as go
import pytest

from et_analysis import experiments as ex
from et_sim.people import simulate_people
from et_sim.simulator import simulate_session


@pytest.fixture(scope="module")
def people(tmp_path_factory):
    root = tmp_path_factory.mktemp("people")
    return root, simulate_people(root, n=3)


# ---- which sessions ----

def test_default_sessions_are_the_full_runs_in_data_sessions(tmp_path):
    data = tmp_path / "data"
    full = simulate_session(data / "sessions" / "2026-11-20_140529_S01_full", order="solo_full")
    simulate_session(data / "sessions" / "2026-11-20_102839_S01_solo1m", order="solo_1m")
    simulate_session(data / "sessions" / "archive" / "2026-11-20_133541_S01_full", order="solo_full")
    simulate_session(data / "sim" / "2026-11-20_120000_SIM1_full", order="solo_full")
    assert ex.default_sessions(data) == [full]


def test_participants_file_marks_the_dark_iris(tmp_path):
    p = tmp_path / "participants.json"
    p.write_text(json.dumps({"S04": {"dark_iris": True}, "S02": {}}))
    assert ex.load_participants(p).dark_iris == {"S04"}
    assert ex.load_participants(tmp_path / "missing.json").dark_iris == set()


# ---- recording faults (DECISIONS 156, 185) ----

def test_a_complete_session_has_no_fault(people):
    _, folders = people
    assert ex.session_fault(folders[0]) is None


def test_an_incomplete_session_is_excluded(people, tmp_path):
    _, folders = people
    broken = shutil.copytree(folders[0], tmp_path / folders[0].name)
    lines = (broken / "segments.csv").read_text().splitlines()
    (broken / "segments.csv").write_text("\n".join(lines[:-5]) + "\n")  # the last 3 m targets missing
    fault = ex.session_fault(broken)
    assert fault is not None and "incomplete" in fault and "35" in fault


def test_a_target_whose_tag_is_never_seen_is_left_out_not_the_session(people, tmp_path):
    _, folders = people
    s = shutil.copytree(folders[0], tmp_path / folders[0].name)
    tags = s / "processed" / "images_undistort-on" / "tags.csv"
    rows = list(csv.reader(open(tags)))
    with open(tags, "w", newline="") as f:
        csv.writer(f).writerows([r for r in rows if r[2] != "17"])
    assert ex.session_fault(s) is None
    data = ex.SessionData.load(s, ex.Participants({}))
    boards = ex.board_medians(data)
    assert data.target_faults == {17: "tag never found"}
    assert len(boards) == 3  # the 1 m board still counts, from its other targets


# ---- statistics (DECISIONS 159, 187) ----

def test_pooled_gives_each_person_the_same_weight():
    rows = [ex.BoardMedian("S01", f"s{i}", 1.0, v) for i, v in enumerate([1.0, 1.0, 1.0, 1.0])] + \
           [ex.BoardMedian("S02", "t0", 1.0, 5.0), ex.BoardMedian("S03", "u0", 1.0, 3.0)]
    people = ex.per_person(rows)
    assert people[("S01", 1.0)] == 1.0
    assert ex.pooled(rows)[1.0] == 3.0  # median of 1, 5, 3 — not of the six sessions
    assert ex.pooled(rows, leave_out={"S03"})[1.0] == 3.0  # median of 1 and 5


def test_simulated_people_come_out_at_0_deg_at_known_depth(people):
    root, folders = people
    parts = ex.load_participants(root / "participants.json")
    rows = [m for f in folders for m in ex.board_medians(ex.SessionData.load(f, parts))]
    assert {r.subject for r in rows} == {"SIM1", "SIM2", "SIM3"}
    assert sorted({r.distance_m for r in rows}) == [1.0, 2.0, 3.0]
    assert max(r.value for r in rows) < 0.1
    assert parts.dark_iris == {"SIM3"}


# ---- the runner ----

def _dummy(sessions: list, participants) -> ex.ExperimentResult:
    return ex.ExperimentResult(rows=[{"session": s.folder.name, "subject": s.subject} for s in sessions],
                               figure=go.Figure(go.Scatter(x=[1, 2], y=[1, 2])),
                               about="A dummy experiment for the runner's test.")


def test_runner_writes_csv_png_and_about_into_a_new_folder_each_time(people, tmp_path, monkeypatch):
    root, folders = people
    monkeypatch.setitem(ex.EXPERIMENTS, "E0", ex.Experiment("E0", "Does the runner work?", _dummy))
    parts = ex.load_participants(root / "participants.json")
    first = ex.run_experiment("E0", folders, parts, tmp_path / "figures")
    second = ex.run_experiment("E0", folders, parts, tmp_path / "figures")
    assert first != second and first.parent == second.parent == tmp_path / "figures" / "experiments" / "E0"
    for out in (first, second):
        rows = list(csv.DictReader(open(out / "results.csv")))
        assert [r["subject"] for r in rows] == ["SIM1", "SIM2", "SIM3"]
        assert (out / "figure.png").stat().st_size > 0
        about = (out / "about.md").read_text()
        assert "Does the runner work?" in about and folders[0].name in about and "SIM3" in about


def test_runner_lists_excluded_sessions_and_leaves_them_out(people, tmp_path, monkeypatch):
    root, folders = people
    broken = shutil.copytree(folders[1], tmp_path / "broken" / folders[1].name)
    lines = (broken / "segments.csv").read_text().splitlines()
    (broken / "segments.csv").write_text("\n".join(lines[:-1]) + "\n")
    monkeypatch.setitem(ex.EXPERIMENTS, "E0", ex.Experiment("E0", "Does the runner work?", _dummy))
    out = ex.run_experiment("E0", [folders[0], broken], ex.Participants({}), tmp_path / "figures")
    assert [r["session"] for r in csv.DictReader(open(out / "results.csv"))] == [folders[0].name]
    assert "excluded" in (out / "about.md").read_text() and broken.name in (out / "about.md").read_text()


def test_tracks_are_cached_per_session_and_settings(people):
    _, folders = people
    a = ex.track(folders[0])
    assert ex.track(folders[0]) is a
    assert np.isfinite(a.frames[-1].t)


def test_a_figure_keeps_its_own_size_in_the_png(tmp_path):
    from PIL import Image

    from et_analysis.explorer import _write_png
    _write_png(go.Figure(layout=dict(width=900, height=1300)), tmp_path / "a.png")
    _write_png(go.Figure(), tmp_path / "b.png")
    assert Image.open(tmp_path / "a.png").size == (1800, 2600)  # scale 2
    assert Image.open(tmp_path / "b.png").size == (2400, 1600)  # the explorer's default


# ---- the pipeline: final (decisions 399, 407) or original (#39/#43, Q350) ----

def _as_real(folder, tmp_path):
    real = shutil.copytree(folder, tmp_path / folder.name)
    info = json.loads((real / "session.json").read_text())
    info.pop("simulated", None)
    (real / "session.json").write_text(json.dumps(info))
    return real


def test_real_sessions_run_on_the_final_pipeline_by_default_and_the_original_on_request(people, tmp_path):
    from et_core.gaze import GazeSettings, final_settings
    _, folders = people
    real = _as_real(folders[0], tmp_path)
    assert ex.default_settings(real) == final_settings()
    assert ex.default_settings(real, "original") == GazeSettings(refraction=True)


def test_simulated_sessions_keep_their_own_settings_on_either_pipeline(people):
    from et_core.gaze import GazeSettings
    _, folders = people
    assert ex.default_settings(folders[0]) == ex.default_settings(folders[0], "original") == GazeSettings(refraction=False)


def test_each_run_names_its_pipeline_in_its_folder_and_about(people, tmp_path, monkeypatch):
    root, folders = people
    seen = []

    def spy(sessions, participants):
        seen.append(ex.default_settings(_as_real(folders[0], tmp_path / str(len(seen)))))
        return _dummy(sessions, participants)

    monkeypatch.setitem(ex.EXPERIMENTS, "E0", ex.Experiment("E0", "Does the runner work?", spy))
    parts = ex.load_participants(root / "participants.json")
    final = ex.run_experiment("E0", folders, parts, tmp_path / "figures")
    original = ex.run_experiment("E0", folders, parts, tmp_path / "figures", pipeline="original")
    assert final.name.endswith("_final") and original.name.endswith("_original")
    assert "Pipeline: final" in (final / "about.md").read_text()
    assert "Pipeline: original" in (original / "about.md").read_text()
    from et_core.gaze import GazeSettings, final_settings
    assert seen == [final_settings(), GazeSettings(refraction=True)]  # the experiment's own calls follow the run
    assert ex.default_settings(_as_real(folders[0], tmp_path / "after")) == final_settings()  # restored afterwards


def _settings_in_a_worker(folder):
    return ex.default_settings(folder)


def test_worker_processes_follow_the_runs_pipeline(people, tmp_path, monkeypatch):
    """E6, E7, E7b and REMAIN compute in a process pool: its workers must use the run's pipeline too."""
    from concurrent.futures import ProcessPoolExecutor
    from et_core.gaze import GazeSettings
    root, folders = people
    real = _as_real(folders[0], tmp_path)
    seen = []

    def pooled_spy(sessions, participants):
        with ProcessPoolExecutor(max_workers=1) as pool:
            seen.extend(pool.map(_settings_in_a_worker, [real]))
        return _dummy(sessions, participants)

    monkeypatch.setitem(ex.EXPERIMENTS, "E0", ex.Experiment("E0", "Does the runner work?", pooled_spy))
    ex.run_experiment("E0", folders, ex.Participants({}), tmp_path / "figures", pipeline="original")
    assert seen == [GazeSettings(refraction=True)]


# ---- tracks kept on disk, shared by every experiment and worker (#39 overnight run) ----

def test_a_track_is_kept_on_disk_and_reused_by_a_fresh_process(people, tmp_path, monkeypatch):
    _, folders = people
    folder = shutil.copytree(folders[0], tmp_path / folders[0].name)
    first = ex.track(folder)
    assert list((folder / "processed" / "tracks").glob("*.pkl"))
    ex._track.cache_clear()  # as a new process would start

    def no_recompute(*a, **k):
        raise AssertionError("track_eye called although the track is on disk")

    monkeypatch.setattr(ex, "track_eye", no_recompute)
    again = ex.track(folder)
    assert again.settings == first.settings and len(again.frames) == len(first.frames)


def test_a_changed_image_run_or_setting_is_not_served_from_disk(people, tmp_path, monkeypatch):
    from dataclasses import replace
    _, folders = people
    folder = shutil.copytree(folders[0], tmp_path / folders[0].name)
    ex.track(folder)
    ex._track.cache_clear()
    calls = []
    real = ex.track_eye
    monkeypatch.setattr(ex, "track_eye", lambda f, s: calls.append(s) or real(f, s))
    ex.track(folder, replace(ex.default_settings(folder), min_confidence=0.5))  # another setting
    ellipses = folder / "processed" / ex.default_settings(folder).image_run / "ellipses.csv"
    ellipses.write_text(ellipses.read_text() + "\n")  # the image run redone
    ex.track(folder)
    assert len(calls) == 2
